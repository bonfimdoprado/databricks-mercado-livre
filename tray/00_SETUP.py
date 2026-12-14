# Databricks notebook source
# MAGIC %sql
# MAGIC -- catálogo exclusivo da Tray
# MAGIC CREATE CATALOG IF NOT EXISTS loja_tray;
# MAGIC
# MAGIC -- as camadas do medalhão
# MAGIC CREATE SCHEMA IF NOT EXISTS loja_tray.bronze;
# MAGIC CREATE SCHEMA IF NOT EXISTS loja_tray.silver;
# MAGIC CREATE SCHEMA IF NOT EXISTS loja_tray.gold;
# MAGIC CREATE SCHEMA IF NOT EXISTS loja_tray.config;

# COMMAND ----------

# MAGIC %sql
# MAGIC -- o volume é a "pasta" onde os relatórios exportados da Tray ficam guardados como chegaram
# MAGIC CREATE VOLUME IF NOT EXISTS loja_tray.bronze.raw;

# COMMAND ----------

# MAGIC %sql
# MAGIC SHOW SCHEMAS IN loja_tray;

# COMMAND ----------

