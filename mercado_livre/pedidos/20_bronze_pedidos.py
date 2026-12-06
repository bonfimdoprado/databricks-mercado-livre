# Databricks notebook source
# MAGIC %md
# MAGIC # 20 · Bronze de pedidos
# MAGIC Lê os arquivos JSON de pedidos do volume e cria a tabela bronze, uma linha por pedido capturado.
# MAGIC Não limpa nada: o mesmo pedido pode aparecer em várias capturas. A silver escolhe a versão mais recente.

# COMMAND ----------

# recria a tabela inteira a partir de TODOS os arquivos da pasta
spark.sql("""
CREATE OR REPLACE TABLE loja_ml.bronze.pedidos
COMMENT 'Pedidos do Mercado Livre como vieram da API. Uma linha por pedido por captura (o mesmo pedido pode repetir).'
AS
SELECT
    *,
    -- de qual arquivo veio cada linha
    _metadata.file_name AS arquivo,
    -- quando o arquivo foi gravado no volume
    _metadata.file_modification_time AS coletado_em
FROM read_files(
    '/Volumes/loja_ml/bronze/raw/pedidos/',
    format => 'json',
    multiLine => true
)
""")

print("tabela bronze pedidos criada")