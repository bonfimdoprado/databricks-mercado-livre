# Databricks notebook source
# MAGIC %md
# MAGIC # 10 · Ingestão de pedidos
# MAGIC Baixa todos os pedidos da conta no Mercado Livre e grava uma cópia fiel (JSON) no volume.
# MAGIC Roda todo dia pelo job.

# COMMAND ----------

# MAGIC %run ./02_funcoes

# COMMAND ----------

# bibliotecas desta etapa (o requests já veio do 02_funcoes)
import json, os, time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

# onde os arquivos brutos de pedidos são gravados
PASTA_PEDIDOS = "/Volumes/loja_ml/bronze/raw/pedidos"

# quantos pedidos pedir por chamada
LIMITE = 50

# nome desta fonte na tabela de controle
FONTE = "pedidos"

# fuso horário da conta (o mesmo que a API devolve nas datas)
FUSO = ZoneInfo("America/Sao_Paulo")

# margem de segurança: recuamos 1 dia na busca para pegar mudanças que chegaram atrasadas
MARGEM = timedelta(days=1)

# COMMAND ----------

def baixar_pedidos(token, user_id, desde=None):
    """Baixa os pedidos da conta, página por página, e devolve a lista.

    Se 'desde' for informado, traz só os pedidos ATUALIZADOS a partir dessa data
    (carga incremental). Sem 'desde', traz tudo (carga completa).
    """
    # lista onde juntamos os pedidos de todas as páginas
    todos = []
    # a partir de qual pedido começar (0 = o mais recente)
    offset = 0

    # repete até buscar todas as páginas
    while True:
        # monta os parâmetros da chamada
        params = {"seller": user_id, "limit": LIMITE, "offset": offset, "sort": "date_desc"}
        # se veio uma data de corte, acrescenta o filtro por data de atualização
        if desde:
            params["order.date_last_updated.from"] = desde

        # pede uma página de pedidos
        r = requests.get(
            "https://api.mercadolibre.com/orders/search",
            headers={"Authorization": f"Bearer {token}"},
            params=params,
            timeout=30,
        )
        # se der erro, para aqui
        r.raise_for_status()
        pagina = r.json()

        # os pedidos desta página e o total geral
        resultados = pagina["results"]
        total = pagina["paging"]["total"]

        # junta os pedidos desta página aos anteriores
        todos += resultados
        print(f"offset {offset}: {len(resultados)} pedidos (acumulado {len(todos)} de {total})")

        # avança para a próxima página e para quando acabam
        offset += LIMITE
        if offset >= total or not resultados:
            break
        # pausa curta para não sobrecarregar a API
        time.sleep(0.3)

    # devolve a lista completa para quem chamou a função
    return todos



def ler_marca(fonte):
    """Devolve a data da última extração bem-sucedida da fonte, ou None se nunca houve."""
    # procura a linha desta fonte na tabela de controle
    linhas = spark.table("loja_ml.config.controle_extracao").where(f"fonte = '{fonte}'").collect()
    # se achou, devolve a data (texto); se não, devolve None
    return linhas[0].ultima_extracao if linhas else None


def gravar_marca(fonte, valor):
    """Grava (ou atualiza) a data da última extração bem-sucedida da fonte."""
    # MERGE: se a fonte já existe, atualiza a linha; se não existe, cria
    spark.sql(f"""
        MERGE INTO loja_ml.config.controle_extracao t
        USING (SELECT '{fonte}' AS fonte, '{valor}' AS ultima_extracao) s
        ON t.fonte = s.fonte
        WHEN MATCHED THEN UPDATE SET t.ultima_extracao = s.ultima_extracao, t.atualizado_em = current_timestamp()
        WHEN NOT MATCHED THEN INSERT (fonte, ultima_extracao, atualizado_em)
            VALUES (s.fonte, s.ultima_extracao, current_timestamp())
    """)



def salvar_json(pedidos, pasta):
    """Grava a lista de pedidos num arquivo JSON novo, com data e hora no nome."""
    # garante que a pasta existe
    os.makedirs(pasta, exist_ok=True)
    # data e hora no nome: cada execução gera um arquivo diferente
    agora = datetime.now(FUSO).strftime("%Y-%m-%d_%H-%M-%S")
    arquivo = f"{pasta}/pedidos_{agora}.json"
    # grava a lista inteira, exatamente como veio da API
    with open(arquivo, "w") as f:
        json.dump(pedidos, f, ensure_ascii=False)
    # devolve o caminho do arquivo
    return arquivo

# COMMAND ----------

# renova o acesso e lê o número da conta
token = obter_token()
user_id = spark.table("loja_ml.config.credenciais").first().user_id

# lê a marca da última extração bem-sucedida (None se nunca houve)
marca = ler_marca(FONTE)

# anota o horário em que ESTA extração começa: ele vira a próxima marca
inicio = datetime.now(FUSO)

# decide entre carga completa e incremental
if marca is None:
    # nunca extraiu: baixa tudo
    desde = None
    print("primeira execução: carga completa")
else:
    # já extraiu: recua 1 dia da marca e pede só o que mudou desde então
    desde = (datetime.fromisoformat(marca) - MARGEM).isoformat(timespec="milliseconds")
    print("incremental: pedidos atualizados desde", desde)

# baixa os pedidos (todos, ou só os atualizados)
pedidos = baixar_pedidos(token, user_id, desde)

# trava 1: nenhum pedido pode vir repetido na resposta
ids = [p["id"] for p in pedidos]
assert len(ids) == len(set(ids)), "há pedidos repetidos na resposta"

# trava 2: a carga completa não pode vir vazia (a conta tem vendas)
if marca is None:
    assert len(pedidos) > 0, "a carga completa veio vazia: nada foi gravado"

# grava o arquivo, mas só se houver pedidos
if pedidos:
    arquivo = salvar_json(pedidos, PASTA_PEDIDOS)
    print("pedidos gravados:", len(pedidos))
    print("arquivo:", arquivo)
else:
    print("nenhum pedido novo: nada foi gravado")

# só depois de tudo certo, atualiza a marca com o horário do início desta extração
gravar_marca(FONTE, inicio.isoformat(timespec="milliseconds")) #{valor}
print("marca atualizada")