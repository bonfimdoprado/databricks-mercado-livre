# Databricks notebook source
# MAGIC %sql
# MAGIC CREATE OR REPLACE TABLE loja_geral.gold.faturamento_mensal AS
# MAGIC
# MAGIC -- Mercado Livre
# MAGIC SELECT
# MAGIC   'mercado_livre'                                      AS canal,
# MAGIC   CAST(mes AS DATE)                                    AS mes,
# MAGIC   pedidos,
# MAGIC   pedidos_pagos,
# MAGIC   pedidos_cancelados,
# MAGIC   CAST(0 AS BIGINT)                                    AS pedidos_outros_status,
# MAGIC   CAST(ROUND(faturamento, 2)   AS DECIMAL(14,2))       AS faturamento,
# MAGIC   CAST(ROUND(ticket_medio, 2)  AS DECIMAL(14,2))       AS ticket_medio,
# MAGIC   unidades,
# MAGIC   CAST(ROUND(tarifas, 2)       AS DECIMAL(14,2))       AS tarifas,
# MAGIC   CAST(ROUND(frete, 2)         AS DECIMAL(14,2))       AS frete,
# MAGIC   CAST(ROUND(valor_liquido, 2) AS DECIMAL(14,2))       AS valor_liquido,
# MAGIC   margem_pct,
# MAGIC   pagos_sem_frete
# MAGIC FROM loja_ml.gold.faturamento_mensal
# MAGIC
# MAGIC UNION ALL
# MAGIC
# MAGIC -- Tray (sem unidades, tarifas, frete e líquido: o relatório não traz)
# MAGIC SELECT
# MAGIC   'tray'                                               AS canal,
# MAGIC   CAST(mes AS DATE)                                    AS mes,
# MAGIC   pedidos,
# MAGIC   pedidos_pagos,
# MAGIC   pedidos_cancelados,
# MAGIC   pedidos_outros_status,
# MAGIC   CAST(faturamento  AS DECIMAL(14,2))                  AS faturamento,
# MAGIC   CAST(ticket_medio AS DECIMAL(14,2))                  AS ticket_medio,
# MAGIC   CAST(NULL AS BIGINT)                                 AS unidades,
# MAGIC   CAST(NULL AS DECIMAL(14,2))                          AS tarifas,
# MAGIC   CAST(NULL AS DECIMAL(14,2))                          AS frete,
# MAGIC   CAST(NULL AS DECIMAL(14,2))                          AS valor_liquido,
# MAGIC   CAST(NULL AS DOUBLE)                                 AS margem_pct,
# MAGIC   CAST(NULL AS BIGINT)                                 AS pagos_sem_frete
# MAGIC FROM loja_tray.gold.faturamento_mensal