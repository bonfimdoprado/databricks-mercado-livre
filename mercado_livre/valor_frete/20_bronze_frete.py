# Databricks notebook source
# recria a tabela inteira a partir de TODOS os arquivos da pasta de frete
spark.sql("""
CREATE OR REPLACE TABLE loja_ml.bronze.frete
COMMENT 'Custos de envio do Mercado Livre como vieram da API. Uma linha por envio por captura (o mesmo envio pode repetir).'
AS
SELECT
    *,
    -- de qual arquivo veio cada linha
    _metadata.file_name AS arquivo,
    -- quando o arquivo foi gravado no volume
    _metadata.file_modification_time AS coletado_em
FROM read_files(
    '/Volumes/loja_ml/bronze/raw/frete/',
    format => 'json',
    multiLine => true
)
""")

print("bronze.frete criada")