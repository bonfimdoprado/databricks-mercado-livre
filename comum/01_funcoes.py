# Databricks notebook source
import re, unicodedata

# nomes de coluna sem acento/espaço: "Valor pedidos cancelados" -> "valor_pedidos_cancelados"
def limpar_nome(nome):
    nome = unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "_", nome.lower()).strip("_")

# COMMAND ----------

