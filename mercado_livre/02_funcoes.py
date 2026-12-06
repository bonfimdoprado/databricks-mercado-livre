# Databricks notebook source
# MAGIC %md
# MAGIC # 02 · Funções
# MAGIC Funções compartilhadas do projeto. Não rode este notebook sozinho:
# MAGIC os outros notebooks o importam com `%run ./02_funcoes`.

# COMMAND ----------

# bibliotecas usadas pelas funções (quem importar este notebook as recebe também)
import requests

# endereço da API que emite os tokens
URL_TOKEN = "https://api.mercadolibre.com/oauth/token"


def obter_token():
    """Renova o acesso ao Mercado Livre e devolve um access token (vale 6 horas).

    Lê as credenciais da tabela e grava o refresh token novo na mesma hora,
    porque o antigo deixa de valer a cada renovação.
    """
    # lê a única linha da tabela de credenciais
    c = spark.table("loja_ml.config.credenciais").first()

    # pede um token novo, trocando o refresh token guardado
    r = requests.post(
        URL_TOKEN,
        headers={"accept": "application/json", "content-type": "application/x-www-form-urlencoded"},
        data={
            "grant_type": "refresh_token",
            "client_id": c.client_id,
            "client_secret": c.client_secret,
            "refresh_token": c.refresh_token,
        },
        timeout=30,
    )

    # se não deu certo, para com o motivo do erro
    if r.status_code != 200:
        raise RuntimeError(f"falha ao renovar o token ({r.status_code}): {r.text}")

    t = r.json()

    # grava o refresh token novo ANTES de devolver qualquer coisa
    novo = t["refresh_token"]
    spark.sql(f"UPDATE loja_ml.config.credenciais SET refresh_token = '{novo}', atualizado_em = current_timestamp()")

    # devolve só o access token
    return t["access_token"]