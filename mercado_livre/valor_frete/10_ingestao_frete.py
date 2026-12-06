# Databricks notebook source
# MAGIC %run ../02_funcoes

# COMMAND ----------

import json, os, time
from datetime import datetime
from zoneinfo import ZoneInfo

# pasta do volume onde ficam os custos de envio brutos
PASTA_FRETE = "/Volumes/loja_ml/bronze/raw/frete"

# fuso horário usado nas datas gravadas
FUSO = ZoneInfo("America/Sao_Paulo")

# além dos envios novos, busca de novo os de pedidos atualizados nos últimos N dias,
# porque o custo pode ser ajustado depois (entrega, devolução)
DIAS_RECENTES = 30

# pausa curta entre as chamadas, para não sobrecarregar a API
PAUSA = 0.3

# COMMAND ----------

def buscar_custo_envio(token, envio_id, tentativas=3):
    """Busca o custo de um envio na API e devolve um registro com o número do envio.

    A resposta da API não traz o número do envio, então ele é guardado junto.
    Envio não encontrado (404) vira um registro sem custo; erros temporários tentam de novo.
    """
    for tentativa in range(1, tentativas + 1):
        # pede o custo deste envio
        r = requests.get(
            f"https://api.mercadolibre.com/shipments/{envio_id}/costs",
            headers={"Authorization": f"Bearer {token}"},
            timeout=30,
        )
        capturado_em = datetime.now(FUSO).isoformat(timespec="seconds")

        # deu certo: guarda a resposta inteira, como veio
        if r.status_code == 200:
            return {"envio_id": int(envio_id), "http_status": 200,
                    "capturado_em": capturado_em, "custos": r.json()}

        # envio não encontrado: registra sem custo e segue
        if r.status_code == 404:
            return {"envio_id": int(envio_id), "http_status": 404,
                    "capturado_em": capturado_em, "custos": None}

        # erro temporário (limite de chamadas ou instabilidade): espera e tenta de novo
        if r.status_code in (429, 500, 502, 503, 504) and tentativa < tentativas:
            time.sleep(2 * tentativa)
            continue

        # qualquer outro erro: para tudo
        raise RuntimeError(f"falha ao buscar o custo do envio {envio_id} ({r.status_code}): {r.text[:200]}")

# COMMAND ----------

# todos os envios que aparecem nos pedidos
todos = spark.table("loja_ml.silver.pedidos").where("envio_id IS NOT NULL")
novos = todos.select("envio_id").distinct()

# se já existe a bronze de frete, tira os envios que já foram buscados
if spark.catalog.tableExists("loja_ml.bronze.frete"):
    ja_buscados = spark.table("loja_ml.bronze.frete").select("envio_id").distinct()
    novos = novos.join(ja_buscados, "envio_id", "left_anti")

# envios de pedidos atualizados recentemente: busca de novo para pegar ajustes de custo
recentes = todos.where(f"atualizado_em >= date_sub(current_date(), {DIAS_RECENTES})").select("envio_id")

# junta as duas listas, sem repetir
pendentes = sorted({r.envio_id for r in novos.union(recentes).distinct().collect()})
print("envios a buscar:", len(pendentes))

# COMMAND ----------

# renova o acesso
token = obter_token()

# busca o custo de cada envio pendente
registros = []
for i, envio_id in enumerate(pendentes, start=1):
    registros.append(buscar_custo_envio(token, envio_id))
    if i % 50 == 0:
        print(f"{i} de {len(pendentes)}")
    time.sleep(PAUSA)

# trava: um registro só por envio
assert len({r["envio_id"] for r in registros}) == len(registros), "há envios repetidos"

# grava um arquivo novo, com data e hora no nome, só se houver registros
if registros:
    os.makedirs(PASTA_FRETE, exist_ok=True)
    agora = datetime.now(FUSO).strftime("%Y-%m-%d_%H-%M-%S")
    arquivo = f"{PASTA_FRETE}/frete_{agora}.json"
    with open(arquivo, "w") as f:
        json.dump(registros, f, ensure_ascii=False)
    sem_custo = sum(1 for r in registros if r["http_status"] == 404)
    print("envios gravados:", len(registros), "· não encontrados (404):", sem_custo)
    print("arquivo:", arquivo)
else:
    print("nenhum envio a buscar: nada foi gravado")

# COMMAND ----------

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

# COMMAND ----------

# datas lidas e mostradas no horário de São Paulo
spark.conf.set("spark.sql.session.timeZone", "America/Sao_Paulo")

spark.sql("""
CREATE OR REPLACE TABLE loja_ml.silver.frete
COMMENT 'Custo de envio do Mercado Livre: uma linha por envio (captura mais recente), sem dados pessoais.'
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