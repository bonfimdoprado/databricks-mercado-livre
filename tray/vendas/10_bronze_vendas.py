# Databricks notebook source
# MAGIC %run ../../01_funcoes

# COMMAND ----------

origem  = "/Volumes/loja_tray/bronze/raw/Vendas_por_periodo0124_12122026.xlsx"
pasta   = "/Volumes/loja_tray/bronze/raw/vendas_por_periodo"
dbutils.fs.mkdirs(pasta)
dbutils.fs.mv(origem, f"{pasta}/Vendas_por_periodo0124_12122026.xlsx")
display(dbutils.fs.ls(pasta))

# COMMAND ----------

import re
import pandas as pd
from pyspark.sql import functions as F

PASTA  = "/Volumes/loja_tray/bronze/raw/vendas_por_periodo/"
TABELA = "loja_tray.bronze.vendas_por_periodo"

# 1) arquivos .xlsx que existem na pasta
arquivos = {f.name for f in dbutils.fs.ls(PASTA) if f.name.lower().endswith(".xlsx")}

# 2) Verifica os arquivos que já foram gravados anteriormente e salva só os novos
if spark.catalog.tableExists(TABELA):
    ja_carregados = {r.arquivo_origem for r in
                     spark.table(TABELA).select("arquivo_origem").distinct().collect()}
else:
    ja_carregados = set()

novos = sorted(arquivos - ja_carregados)
print("Arquivos novos:", novos)

# 3) carrega cada arquivo novo e acrescenta na bronze
for nome in novos:
    caminho = PASTA + nome

    # linha 1 = título "Vendas por período - 01/01/2024 até 12/12/2026" -> pega as duas datas
    titulo = str(pd.read_excel(caminho, header=None, nrows=1).iloc[0, 0])
    datas = re.findall(r"\d{2}/\d{2}/\d{4}", titulo)
    if len(datas) != 2:
        raise ValueError(f"Não achei o período no título de {nome}: {titulo}")

    # dados: cabeçalho na linha 2;
    pdf = pd.read_excel(caminho, skiprows=1, dtype=str).dropna(how="all")
    pdf.columns = [limpar_nome(c) for c in pdf.columns]   # função vinda do 01_funcoes
    pdf = pdf.astype(object).where(pdf.notna(), None)

    df = (spark.createDataFrame(pdf)
          .withColumn("periodo_inicio", F.lit(datas[0]))
          .withColumn("periodo_fim",    F.lit(datas[1]))
          .withColumn("arquivo_origem", F.lit(nome))
          .withColumn("carregado_em",   F.current_timestamp()))

   # df.write.mode("append").saveAsTable(TABELA)
    print(f"{nome}: {df.count()} linhas carregadas (período {datas[0]} a {datas[1]})")