# Databricks notebook source
# MAGIC %md
# MAGIC # 00 · Setup
# MAGIC Cria a casa do projeto: catálogo, schemas, volume e tabela de credenciais.
# MAGIC Pode rodar quantas vezes quiser: nada é apagado nem duplicado.

# COMMAND ----------

# cria o catálogo, a "gaveta de cima"; se já existir, não faz nada
spark.sql("CREATE CATALOG IF NOT EXISTS loja_ml")

# cria um schema para cada camada e um para as configurações
for schema in ["bronze", "silver", "gold", "config"]:
    spark.sql(f"CREATE SCHEMA IF NOT EXISTS loja_ml.{schema}")

# cria o volume onde ficam os arquivos brutos da API
spark.sql("CREATE VOLUME IF NOT EXISTS loja_ml.bronze.raw")

print("estrutura pronta")

# COMMAND ----------

# cria a tabela das credenciais; se já existir, mantém como está (e com os dados)
spark.sql("""
CREATE TABLE IF NOT EXISTS loja_ml.config.credenciais (
    client_id      STRING,
    client_secret  STRING,
    refresh_token  STRING,
    user_id        STRING,
    atualizado_em  TIMESTAMP
)
COMMENT 'Credenciais do app do Mercado Livre. Sensivel: so o dono do projeto pode ler.'
""")

print("tabela de credenciais pronta")

# COMMAND ----------

# lista os schemas do catálogo, para conferir que os quatro existem
display(spark.sql("SHOW SCHEMAS IN loja_ml"))

# confere se a tabela de credenciais continua com a linha da autorização
print("linhas em credenciais:", spark.table("loja_ml.config.credenciais").count())

# COMMAND ----------

# cria a tabela que guarda a marca da última extração de cada fonte
spark.sql("""
CREATE TABLE IF NOT EXISTS loja_ml.config.controle_extracao (
    fonte            STRING,
    ultima_extracao  STRING,
    atualizado_em    TIMESTAMP
)
COMMENT 'Marca da ultima extracao bem-sucedida de cada fonte (carga incremental).'
""")

print("tabela de controle pronta")