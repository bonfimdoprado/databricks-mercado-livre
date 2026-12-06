# Databricks notebook source
# MAGIC %md
# MAGIC # 30 · Silver de pedidos
# MAGIC Transforma a bronze em tabelas confiáveis: tipos corretos, datas num fuso só e uma linha por pedido (a versão mais recente).
# MAGIC Dados pessoais e identificadores de pagamento ficam de fora.

# COMMAND ----------

# datas lidas e mostradas no horário de São Paulo
spark.conf.set("spark.sql.session.timeZone", "America/Sao_Paulo")

spark.sql("""
CREATE OR REPLACE TABLE loja_ml.silver.pedidos
COMMENT 'Pedidos do Mercado Livre: uma linha por pedido (versão mais recente), sem dados pessoais.'
AS
SELECT
    size(order_items)                           AS qtd_itens,
    order_items[0].item.id                      AS anuncio_id,
    order_items[0].item.title                   AS produto,
    order_items[0].item.category_id             AS categoria_id,
    order_items[0].quantity                     AS quantidade,
    order_items[0].unit_price                   AS preco_unitario,
    order_items[0].sale_fee                     AS tarifa_venda,
    order_items[0].listing_type_id              AS tipo_anuncio,
    id                                          AS pedido_id,
    pack_id,
    status,
    status_detail,
    fulfilled,
    currency_id                                 AS moeda,
    total_amount                                AS valor_total,
    paid_amount                                 AS valor_pago,
    shipping.id                                 AS envio_id,
    context.channel                             AS canal,
    cancel_detail.code                          AS cancelamento_codigo,
    cancel_detail.`group`                       AS cancelamento_grupo,
    cancel_detail.requested_by                  AS cancelamento_solicitado_por,
    CAST(cancel_detail.date AS TIMESTAMP)       AS cancelado_em,
    CAST(date_created AS TIMESTAMP)             AS criado_em,
    CAST(date_closed AS TIMESTAMP)              AS fechado_em,
    CAST(date_last_updated AS TIMESTAMP)        AS atualizado_em,
    coletado_em
FROM loja_ml.bronze.pedidos
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY id
    ORDER BY CAST(date_last_updated AS TIMESTAMP) DESC, coletado_em DESC
) = 1
""")

print("silver.pedidos criada")

# COMMAND ----------

spark.conf.set("spark.sql.session.timeZone", "America/Sao_Paulo")

spark.sql("""
CREATE OR REPLACE TABLE loja_ml.silver.itens_pedido
COMMENT 'Itens dos pedidos do Mercado Livre: uma linha por item de cada pedido (versão mais recente do pedido).'
AS
WITH atuais AS (
    SELECT *
    FROM loja_ml.bronze.pedidos
    QUALIFY ROW_NUMBER() OVER (
        PARTITION BY id
        ORDER BY CAST(date_last_updated AS TIMESTAMP) DESC, coletado_em DESC
    ) = 1
)
SELECT
    id                                          AS pedido_id,
    pos + 1                                     AS item_seq,
    it.item.id                                  AS anuncio_id,
    it.item.title                               AS produto,
    it.item.category_id                         AS categoria_id,
    it.item.seller_sku                          AS sku,
    it.item.variation_id                        AS variacao_id,
    it.item.condition                           AS condicao,
    it.listing_type_id                          AS tipo_anuncio,
    it.currency_id                              AS moeda,
    it.quantity                                 AS quantidade,
    it.unit_price                               AS preco_unitario,
    ROUND(it.unit_price * it.quantity, 2)       AS valor_item,
    it.sale_fee                                 AS tarifa_unitaria,
    ROUND(it.sale_fee * it.quantity, 2)         AS tarifa_total,
    CAST(date_created AS TIMESTAMP)             AS criado_em,
    CAST(date_last_updated AS TIMESTAMP)        AS atualizado_em,
    coletado_em
FROM atuais
LATERAL VIEW posexplode(order_items) t AS pos, it
""")

print("silver.itens_pedido criada")

# COMMAND ----------

