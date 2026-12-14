# Databricks notebook source
from pyspark.sql import functions as F
from pyspark.sql.window import Window

df_vendas = spark.sql("""
SELECT
  -- transforma data texto -> data
  to_date(dia, 'dd/MM/yy')                        AS data,

  -- texto -> número inteiro
  CAST(quantidade_de_pedidos            AS INT)   AS pedidos,
  CAST(quantidade_de_vendas             AS INT)   AS vendas,
  CAST(quantidade_de_pedidos_cancelados AS INT)   AS ped_cancelados,

  -- texto -> decimal com 2 casas
  CAST(valor_dos_pedidos         AS DECIMAL(12,2)) AS vl_pedidos,
  CAST(valor_das_vendas          AS DECIMAL(12,2)) AS vl_vendas,
  CAST(valor_pedidos_cancelados  AS DECIMAL(12,2)) AS vl_cancelados,

  -- percentual de conversão (vendas ÷ pedidos × 100)
  CAST(conversao_venda           AS DECIMAL(5,2))  AS conversao_pct,

  -- período do relatório: será usado para escolher a versão mais recente de cada dia
  to_date(periodo_fim, 'dd/MM/yyyy')              AS periodo_fim,

  carregado_em
FROM loja_tray.bronze.vendas_por_periodo
""")

#df_vendas.printSchema()

# COMMAND ----------

# cada arquivo cobre dias diferentes, então a silver é a bronze inteira, já tratada
df_silver = df_vendas.drop("periodo_fim")

# trava de segurança: se alguma data aparecer duas vezes, para antes de gravar
total     = df_silver.count()
distintos = df_silver.select("data").distinct().count()
if total != distintos:
    raise ValueError(
        f"Há {total - distintos} data(s) repetida(s). "
        "Confira se algum arquivo começa antes do dia seguinte ao último já carregado."
    )

(df_silver.write
    .mode("overwrite")
    .option("overwriteSchema", "true")
    .saveAsTable("loja_tray.silver.vendas"))

print(spark.table("loja_tray.silver.vendas").count(), "linhas na silver")