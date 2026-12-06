# Databricks notebook source
#EM CONTRUÇÃO

spark.conf.set("spark.sql.session.timeZone", "America/Sao_Paulo")

spark.sql("""
CREATE OR REPLACE TABLE loja_ml.gold.produtos_mais_vendidos
COMMENT 'Desempenho por anúncio do Mercado Livre (só pedidos pagos): pedidos, unidades, faturamento e tarifas.'
AS
SELECT
    i.anuncio_id,
    MAX_BY(i.produto, i.atualizado_em)              AS produto,
    MAX_BY(i.categoria_id, i.atualizado_em)         AS categoria_id,
    COUNT(*)                                        AS pedidos,
    SUM(i.quantidade)                               AS unidades,
    ROUND(SUM(i.valor_item), 2)                     AS faturamento,
    ROUND(SUM(i.valor_item) / SUM(i.quantidade), 2) AS preco_medio,
    ROUND(SUM(i.tarifa_total), 2)                   AS tarifas,
    MIN(p.criado_em)                                AS primeira_venda,
    MAX(p.criado_em)                                AS ultima_venda,
    RANK() OVER (ORDER BY SUM(i.valor_item) DESC)   AS ranking_faturamento
FROM loja_ml.silver.itens_pedido i
JOIN loja_ml.silver.pedidos p USING (pedido_id)
WHERE p.status = 'paid'
GROUP BY i.anuncio_id
""")

# COMMAND ----------

#EM CONTRUÇÃO

spark.conf.set("spark.sql.session.timeZone", "America/Sao_Paulo")

spark.sql("""
CREATE OR REPLACE TABLE loja_ml.gold.cartoes_preco_unitario
COMMENT 'Cartões do Mercado Livre (só pedidos pagos): preço pago por cartão, por mês, anúncio, título e tipo de anúncio. Unidades vêm do título.'
AS
WITH cartoes AS (
    SELECT
        CAST(DATE_TRUNC('MONTH', p.criado_em) AS DATE) AS mes,
        i.anuncio_id,
        i.produto,
        i.tipo_anuncio,
        i.quantidade,
        i.valor_item,
        i.tarifa_total,
        COALESCE(
            CAST(NULLIF(regexp_extract(lower(i.produto),
                 '([0-9]+) ?(unidades|unids|unid|uni)([^a-z]|$)', 1), '') AS INT),
            CAST(NULLIF(regexp_extract(lower(i.produto),
                 '([0-9]+) ?cart(ão|ao|ões|oes)', 1), '') AS INT)
        ) AS unid_kit
    FROM loja_ml.silver.itens_pedido i
    JOIN loja_ml.silver.pedidos p USING (pedido_id)
    WHERE p.status = 'paid'
      AND lower(i.produto) RLIKE 'cart(ão|ao|ões|oes)'
)
SELECT
    mes,
    anuncio_id,
    produto,
    tipo_anuncio,
    unid_kit                                                          AS unidades_por_kit,
    COUNT(*)                                                          AS pedidos,
    SUM(quantidade)                                                   AS kits,
    SUM(quantidade * unid_kit)                                        AS cartoes,
    ROUND(SUM(valor_item), 2)                                         AS faturamento,
    ROUND(SUM(valor_item) / SUM(quantidade), 2)                       AS preco_medio_kit,
    ROUND(SUM(valor_item) / NULLIF(SUM(quantidade * unid_kit), 0), 2) AS preco_por_cartao,
    ROUND(SUM(tarifa_total), 2)                                       AS tarifas
FROM cartoes
GROUP BY mes, anuncio_id, produto, tipo_anuncio, unid_kit
""")

print("gold.cartoes_preco_unitario criada")

# COMMAND ----------

#EM CONTRUÇÃO

spark.sql("""
CREATE OR REPLACE TABLE loja_ml.gold.cancelamentos
COMMENT 'Pedidos cancelados do Mercado Livre por mês, motivo, quem pediu e anúncio.'
AS
SELECT
    CAST(DATE_TRUNC('MONTH', p.criado_em) AS DATE)           AS mes,
    COALESCE(p.cancelamento_codigo, 'sem_motivo')            AS motivo,
    COALESCE(p.cancelamento_solicitado_por, 'desconhecido')  AS solicitado_por,
    i.anuncio_id,
    i.produto,
    COUNT(*)                                                 AS pedidos_cancelados,
    SUM(i.quantidade)                                        AS unidades,
    ROUND(SUM(i.valor_item), 2)                              AS valor_cancelado,
    ROUND(AVG((unix_timestamp(p.cancelado_em) - unix_timestamp(p.criado_em)) / 3600), 1) AS horas_ate_cancelar
FROM loja_ml.silver.pedidos p
JOIN loja_ml.silver.itens_pedido i USING (pedido_id)
WHERE p.status = 'cancelled'
GROUP BY 1, 2, 3, 4, 5
""")
print("gold.cancelamentos criada")

# COMMAND ----------

#EM CONTRUÇÃO

spark.sql("""
CREATE OR REPLACE TABLE loja_ml.gold.padrao_vendas
COMMENT 'Vendas pagas do Mercado Livre por dia da semana e hora do dia (horário de São Paulo).'
AS
SELECT
    dayofweek(criado_em) AS dia_semana_num,
    CASE dayofweek(criado_em)
        WHEN 1 THEN 'domingo' WHEN 2 THEN 'segunda' WHEN 3 THEN 'terça'
        WHEN 4 THEN 'quarta'  WHEN 5 THEN 'quinta'  WHEN 6 THEN 'sexta'
        WHEN 7 THEN 'sábado' END                  AS dia_semana,
    hour(criado_em)                               AS hora,
    COUNT(*)                                      AS pedidos,
    ROUND(SUM(valor_total), 2)                    AS faturamento
FROM loja_ml.silver.pedidos
WHERE status = 'paid'
GROUP BY 1, 2, 3
""")
print("gold.padrao_vendas criada")

# COMMAND ----------

#EM CONTRUÇÃO

spark.sql("""
CREATE OR REPLACE TABLE loja_ml.gold.anuncios_parados
COMMENT 'Por anúncio (pedidos pagos): primeira e última venda, dias sem vender e vendas dos últimos 90 dias.'
AS
WITH vendas AS (
    SELECT i.anuncio_id, i.produto, i.quantidade, i.valor_item, p.criado_em
    FROM loja_ml.silver.itens_pedido i
    JOIN loja_ml.silver.pedidos p USING (pedido_id)
    WHERE p.status = 'paid'
)
SELECT
    anuncio_id,
    MAX_BY(produto, criado_em)                                         AS produto,
    MIN(criado_em)                                                     AS primeira_venda,
    MAX(criado_em)                                                     AS ultima_venda,
    DATEDIFF(current_date(), CAST(MAX(criado_em) AS DATE))             AS dias_sem_vender,
    COUNT(*)                                                           AS pedidos,
    SUM(quantidade)                                                    AS unidades,
    ROUND(SUM(valor_item), 2)                                          AS faturamento_total,
    SUM(CASE WHEN criado_em >= date_sub(current_date(), 90) THEN 1 ELSE 0 END) AS pedidos_ultimos_90_dias
FROM vendas
GROUP BY anuncio_id
""")
print("gold.anuncios_parados criada")

# COMMAND ----------

#EM CONTRUÇÃO

spark.sql("""
CREATE OR REPLACE TABLE loja_ml.gold.tipo_anuncio
COMMENT 'Vendas pagas do Mercado Livre por mês e tipo de anúncio, com tarifa em % do faturamento.'
AS
SELECT
    CAST(DATE_TRUNC('MONTH', p.criado_em) AS DATE)                        AS mes,
    i.tipo_anuncio,
    COUNT(*)                                                              AS pedidos,
    SUM(i.quantidade)                                                     AS unidades,
    ROUND(SUM(i.valor_item), 2)                                           AS faturamento,
    ROUND(SUM(i.valor_item) / SUM(i.quantidade), 2)                       AS preco_medio_item,
    ROUND(SUM(i.tarifa_total), 2)                                         AS tarifas,
    ROUND(SUM(i.tarifa_total) / NULLIF(SUM(i.valor_item), 0) * 100, 1)    AS tarifa_pct
FROM loja_ml.silver.itens_pedido i
JOIN loja_ml.silver.pedidos p USING (pedido_id)
WHERE p.status = 'paid'
GROUP BY 1, 2
""")
print("gold.tipo_anuncio criada")

# COMMAND ----------

#EM CONTRUÇÃO
spark.sql("""
CREATE OR REPLACE TABLE loja_ml.gold.categorias
COMMENT 'Vendas pagas do Mercado Livre por mês e categoria (código).'
AS
SELECT
    CAST(DATE_TRUNC('MONTH', p.criado_em) AS DATE)                        AS mes,
    i.categoria_id,
    COUNT(*)                                                              AS pedidos,
    SUM(i.quantidade)                                                     AS unidades,
    ROUND(SUM(i.valor_item), 2)                                           AS faturamento,
    ROUND(SUM(i.tarifa_total), 2)                                         AS tarifas
FROM loja_ml.silver.itens_pedido i
JOIN loja_ml.silver.pedidos p USING (pedido_id)
WHERE p.status = 'paid'
GROUP BY 1, 2
""")
print("gold.categorias criada")

# COMMAND ----------

#EM CONTRUÇÃO

spark.sql("""
CREATE OR REPLACE TABLE loja_ml.gold.faturamento_diario
COMMENT 'Faturamento diário de pedidos pagos do Mercado Livre, com média móvel de 7 dias. Dias sem venda aparecem com zero.'
AS
WITH vendas AS (
    SELECT CAST(criado_em AS DATE) AS dia,
           COUNT(*)                AS pedidos_pagos,
           SUM(valor_total)        AS faturamento
    FROM loja_ml.silver.pedidos
    WHERE status = 'paid'
    GROUP BY 1
),
limites AS (SELECT MIN(dia) AS mn, MAX(dia) AS mx FROM vendas),
calendario AS (SELECT explode(sequence(mn, mx, INTERVAL 1 DAY)) AS dia FROM limites)
SELECT
    c.dia,
    COALESCE(v.pedidos_pagos, 0)                       AS pedidos_pagos,
    ROUND(COALESCE(v.faturamento, 0), 2)               AS faturamento,
    ROUND(AVG(COALESCE(v.faturamento, 0)) OVER (
        ORDER BY c.dia ROWS BETWEEN 6 PRECEDING AND CURRENT ROW), 2) AS media_movel_7d
FROM calendario c
LEFT JOIN vendas v USING (dia)
""")
print("gold.faturamento_diario criada")