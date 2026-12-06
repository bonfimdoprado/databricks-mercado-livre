# Databricks notebook source
spark.sql("CREATE CATALOG IF NOT EXISTS loja_ml")

for schema in ["bronze", "silver", "gold", "config"]:
    spark.sql(f"CREATE SCHEMA IF NOT EXISTS loja_ml.{schema}")

spark.sql("CREATE VOLUME IF NOT EXISTS loja_ml.bronze.raw")

print("ambiente pronto")

# COMMAND ----------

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

print("tabela criada")

# COMMAND ----------

dbutils.widgets.text("client_id", "")
dbutils.widgets.text("client_secret", "")
dbutils.widgets.text("redirect_uri", "")
dbutils.widgets.text("code", "")

# COMMAND ----------

CLIENT_ID = dbutils.widgets.get("client_id").strip()
CLIENT_SECRET = dbutils.widgets.get("client_secret").strip()
REDIRECT_URI = dbutils.widgets.get("redirect_uri").strip()

assert CLIENT_ID and CLIENT_SECRET and REDIRECT_URI, "preencha client_id, client_secret e redirect_uri nas caixinhas do topo"

print("dados do app lidos")

# COMMAND ----------

from urllib.parse import urlencode

link = "https://auth.mercadolivre.com.br/authorization?" + urlencode({
    "response_type": "code",
    "client_id": CLIENT_ID,
    "redirect_uri": REDIRECT_URI,
})

print(link)

# COMMAND ----------

import requests

URL_TOKEN = "https://api.mercadolibre.com/oauth/token"
CABECALHOS = {"accept": "application/json", "content-type": "application/x-www-form-urlencoded"}

CODE = dbutils.widgets.get("code").strip()
assert CODE, "cole o code na caixinha 'code' e rode esta célula de novo"

tokens = None
resp = requests.post(
    URL_TOKEN,
    headers=CABECALHOS,
    data={
        "grant_type": "authorization_code",
        "client_id": CLIENT_ID,
        "client_secret": CLIENT_SECRET,
        "code": CODE,
        "redirect_uri": REDIRECT_URI,
    },
    timeout=30,
)

if resp.status_code != 200:
    print("erro:", resp.status_code, resp.text)
    resp.raise_for_status()

tokens = resp.json()
print("token recebido · expira em", tokens["expires_in"], "s")

# COMMAND ----------

assert tokens, "rode a célula 6 com um code novo antes de salvar"

spark.sql("DELETE FROM loja_ml.config.credenciais")

df = spark.createDataFrame(
    [(CLIENT_ID, CLIENT_SECRET, tokens["refresh_token"], str(tokens["user_id"]))],
    "client_id string, client_secret string, refresh_token string, user_id string",
).selectExpr("*", "current_timestamp() AS atualizado_em")

df.write.mode("append").saveAsTable("loja_ml.config.credenciais")

print("credenciais salvas")