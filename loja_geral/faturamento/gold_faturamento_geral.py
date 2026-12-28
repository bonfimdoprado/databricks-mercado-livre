# Databricks notebook source
spark.conf.set("spark.sql.session.timeZone", "America/Sao_Paulo")
spark.sql("SELECT current_timezone() AS fuso").show()

# COMMAND ----------

# MAGIC %sql
# MAGIC -- SILVER GERAL: vendas por dia de todos os canais (a Shopee entra depois como mais um UNION ALL)
# MAGIC CREATE OR REPLACE TABLE loja_geral.silver.vendas_diarias AS
# MAGIC -- Mercado Livre: um resumo por dia
# MAGIC SELECT
# MAGIC   'mercado_livre' AS canal_vendas,
# MAGIC   CAST(criado_em AS DATE) AS data,
# MAGIC   COUNT(*) AS pedidos,
# MAGIC   COUNT_IF(status = 'paid') AS pedidos_pagos,
# MAGIC   COUNT_IF(status = 'cancelled') AS pedidos_cancelados,
# MAGIC   COUNT_IF(status NOT IN ('paid', 'cancelled')) AS pedidos_outros_status,
# MAGIC   CAST(SUM(IF(status = 'paid', valor_total, 0)) AS DECIMAL(14,2)) AS faturamento,
# MAGIC   CAST(SUM(IF(status = 'cancelled', valor_total, 0)) AS DECIMAL(14,2)) AS valor_cancelado,
# MAGIC   SUM(IF(status = 'paid', quantidade, 0)) AS unidades,
# MAGIC   CAST(SUM(tarifa_total) AS DECIMAL(14,2)) AS tarifas,
# MAGIC   CAST(SUM(frete_vendedor) AS DECIMAL(14,2)) AS frete,
# MAGIC   CAST(SUM(valor_liquido) AS DECIMAL(14,2)) AS valor_liquido,
# MAGIC   COUNT_IF(status = 'paid' AND NOT frete_disponivel) AS pagos_sem_frete
# MAGIC FROM loja_ml.gold.pedidos_liquido
# MAGIC GROUP BY CAST(criado_em AS DATE)
# MAGIC UNION ALL
# MAGIC -- Tray: já vem por dia; o relatório não traz unidades, tarifas, frete e líquido
# MAGIC SELECT
# MAGIC   'tray', data,
# MAGIC   CAST(pedidos AS BIGINT),
# MAGIC   CAST(vendas AS BIGINT),
# MAGIC   CAST(ped_cancelados AS BIGINT),
# MAGIC   CAST(pedidos - vendas - ped_cancelados AS BIGINT),
# MAGIC   CAST(vl_vendas AS DECIMAL(14,2)),
# MAGIC   CAST(vl_cancelados AS DECIMAL(14,2)),
# MAGIC   NULL, NULL, NULL, NULL, NULL
# MAGIC FROM loja_tray.silver.vendas

# COMMAND ----------

# MAGIC %sql
# MAGIC CREATE OR REPLACE TABLE loja_geral.gold.faturamento_mensal AS
# MAGIC SELECT
# MAGIC   canal_vendas,
# MAGIC   CAST(DATE_TRUNC('month', data) AS DATE)                  AS mes,
# MAGIC
# MAGIC   SUM(pedidos)                                             AS pedidos,
# MAGIC   SUM(pedidos_pagos)                                       AS pedidos_pagos,
# MAGIC   SUM(pedidos_cancelados)                                  AS pedidos_cancelados,
# MAGIC   SUM(pedidos_outros_status)                               AS pedidos_outros_status,
# MAGIC
# MAGIC   SUM(faturamento)                                         AS faturamento,
# MAGIC   SUM(valor_cancelado)                                     AS valor_cancelado,
# MAGIC   CAST(SUM(faturamento) / NULLIF(SUM(pedidos_pagos), 0) AS DECIMAL(14,2)) AS ticket_medio,
# MAGIC
# MAGIC   -- abaixo: só o ML tem; para a Tray continua nulo (a soma de nulos é nula)
# MAGIC   SUM(unidades)                                            AS unidades,
# MAGIC   SUM(tarifas)                                             AS tarifas,
# MAGIC   SUM(frete)                                               AS frete,
# MAGIC   SUM(valor_liquido)                                       AS valor_liquido,
# MAGIC   ROUND(SUM(valor_liquido) / NULLIF(SUM(faturamento), 0) * 100, 1) AS margem_pct,
# MAGIC   SUM(pagos_sem_frete)                                     AS pagos_sem_frete
# MAGIC FROM loja_geral.silver.vendas_diarias
# MAGIC GROUP BY canal_vendas, CAST(DATE_TRUNC('month', data) AS DATE)

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT g.mes,
# MAGIC        g.pedidos,       m.pedidos       AS pedidos_ml,
# MAGIC        g.faturamento,   m.faturamento   AS faturamento_ml,
# MAGIC        g.valor_liquido, m.valor_liquido AS liquido_ml
# MAGIC FROM loja_geral.gold.faturamento_mensal g
# MAGIC JOIN loja_ml.gold.faturamento_mensal   m ON m.mes = g.mes
# MAGIC WHERE g.canal_vendas = 'mercado_livre'
# MAGIC   AND (   g.pedidos <> m.pedidos
# MAGIC        OR ABS(g.faturamento   - m.faturamento)   > 0.01
# MAGIC        OR ABS(g.valor_liquido - m.valor_liquido) > 0.01)
