import os

import pandas as pd
import streamlit as st
from databricks import sql
from databricks.sdk.core import Config

st.set_page_config(page_title="Painel da loja", layout="wide")

# Credenciais da service principal do app: o Databricks injeta sozinho,
# não existe nenhuma senha no código.
cfg = Config()
WAREHOUSE_ID = os.getenv("DATABRICKS_WAREHOUSE_ID")


@st.cache_data(ttl=600)  # guarda o resultado por 10 minutos, para não consultar a cada clique
def consultar(query: str) -> pd.DataFrame:
    """Roda uma consulta SQL no warehouse e devolve um DataFrame."""
    with sql.connect(
        server_hostname=cfg.host,
        http_path=f"/sql/1.0/warehouses/{WAREHOUSE_ID}",
        credentials_provider=lambda: cfg.authenticate,
    ) as conexao:
        with conexao.cursor() as cursor:
            cursor.execute(query)
            df = cursor.fetchall_arrow().to_pandas()
    # garante que as colunas de valor sejam números (e não texto/decimal)
    for coluna in df.columns:
        if coluna != "mes":
            df[coluna] = pd.to_numeric(df[coluna])
    return df


def brl(valor: float) -> str:
    """Formata como moeda brasileira: R$ 1.234,56"""
    return f"R$ {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


st.title("Painel da loja · Mercado Livre")

# lê só a tabela gold, que é a única que o app tem permissão de ver
df = consultar("SELECT * FROM loja_ml.gold.faturamento_mensal ORDER BY mes")

# ---- indicadores do total ----
faturamento = df["faturamento"].sum()
tarifas = df["tarifas"].sum()
frete = df["frete"].sum()
liquido = df["valor_liquido"].sum()
margem = liquido / faturamento * 100 if faturamento else 0

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Faturamento", brl(faturamento))
c2.metric("Tarifas", brl(tarifas))
c3.metric("Frete", brl(frete))
c4.metric("Valor líquido", brl(liquido))
c5.metric("Margem", f"{margem:.1f}%".replace(".", ","))

# aviso se algum pedido pago ainda estiver sem frete
if df["pagos_sem_frete"].sum() > 0:
    st.warning("Há pedidos pagos sem frete: o valor líquido está um pouco acima do real.")

# ---- gráfico mês a mês ----
st.subheader("Faturamento x valor líquido por mês")
st.bar_chart(df.set_index("mes")[["faturamento", "valor_liquido"]])

# ---- tabela ----
st.subheader("Resumo mensal")
st.dataframe(df, width="stretch", hide_index=True)
