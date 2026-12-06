# Databricks notebook source
# datas lidas e mostradas no horário de São Paulo
spark.conf.set("spark.sql.session.timeZone", "America/Sao_Paulo")

spark.sql("""
CREATE OR REPLACE TABLE loja_ml.silver.frete
COMMENT 'Custo de envio do Mercado Livre: uma linha por envio (captura mais recente)'
AS
SELECT
    envio_id,
    http_status,
    CAST(capturado_em AS TIMESTAMP)                                          AS capturado_em,
    custos.gross_amount                                                      AS custo_total_envio,
    custos.receiver.cost                                                     AS custo_comprador,
    -- custo_vendedor: quanto a loja paga de frete neste envio.
    -- "senders" (remetentes) é uma lista, então o aggregate percorre cada item e soma o campo "cost".
    --   0D                        valor inicial da soma (zero, decimal)
    --   acc                       acumulador: o total até agora
    --   s                         o remetente que está sendo lido
    --   COALESCE(s.cost, 0D)      se o custo vier vazio, conta como zero
    -- Com um remetente só (a loja), o resultado é o custo dele. Se o envio não foi encontrado (404),
    -- "custos" é vazio e o resultado também fica vazio, em vez de um zero falso.
    aggregate(custos.senders, 0D, (acc, s) -> acc + COALESCE(s.cost, 0D))    AS custo_vendedor
FROM loja_ml.bronze.frete
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY envio_id
    ORDER BY CAST(capturado_em AS TIMESTAMP) DESC, coletado_em DESC
) = 1
""")

print("silver.frete criada")