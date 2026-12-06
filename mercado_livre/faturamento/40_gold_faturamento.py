# Databricks notebook source

### 40 · Gold · Faturamento
#
# 1. gold.pedidos_liquido: valor líquido de cada pedido (valor − tarifa − frete).
# 2. gold.faturamento_mensal: resumo por mês, já com tarifa, frete e líquido.

# Convertendo horário de São Paulo
spark.conf.set("spark.sql.session.timeZone", "America/Sao_Paulo")




# GOLD · pedidos_liquido
# Valor líquido de cada pedido = valor - tarifa do ML - frete pago pela loja.
# Regras: só pedido "paid" conta; pedido cancelado fica com líquido 0;
# o frete é por ENVIO, então se um envio tem vários pedidos pagos, o custo é rateado entre eles na proporção do valor_total (assim a soma do frete não duplica).
spark.sql("""
CREATE OR REPLACE TABLE loja_ml.gold.pedidos_liquido
COMMENT 'Valor líquido por pedido: valor - tarifa - frete rateado. Só pedidos pagos contam; cancelados ficam com zero.'
AS
WITH base AS (
    SELECT
        p.pedido_id,
        p.pack_id,
        p.envio_id,
        p.criado_em,
        p.status,
        p.anuncio_id,
        p.produto,
        p.quantidade,
        p.valor_total,
        -- a tarifa (sale_fee) vem por unidade, então multiplica pela quantidade
        p.tarifa_venda * p.quantidade AS tarifa_total,
        -- custo que a loja paga no envio (vem da silver.frete; só envios consultados com sucesso)
        f.custo_vendedor AS frete_envio,
        -- soma dos pedidos pagos do mesmo envio: é a base do rateio
        SUM(CASE WHEN p.status = 'paid' THEN p.valor_total END)
            OVER (PARTITION BY p.envio_id) AS soma_pagos_envio
    FROM loja_ml.silver.pedidos p
    LEFT JOIN loja_ml.silver.frete f
           ON f.envio_id = p.envio_id AND f.http_status = 200
)
SELECT
    pedido_id,
    pack_id,
    envio_id,
    criado_em,
    status,
    anuncio_id,
    produto,
    quantidade,
    valor_total,
    -- cancelado ou não pago: não gera tarifa nem frete na conta
    CASE WHEN status = 'paid' THEN tarifa_total ELSE 0 END AS tarifa_total,
    -- parte do frete deste pedido (NULLIF evita dividir por zero)
    CASE WHEN status = 'paid'
         THEN COALESCE(frete_envio * valor_total / NULLIF(soma_pagos_envio, 0), 0)
         ELSE 0 END AS frete_vendedor,
    CASE WHEN status = 'paid'
         THEN valor_total - tarifa_total
              - COALESCE(frete_envio * valor_total / NULLIF(soma_pagos_envio, 0), 0)
         ELSE 0 END AS valor_liquido,
    -- false = o pedido tem envio, mas o frete ainda não chegou na silver.frete
    (envio_id IS NULL OR frete_envio IS NOT NULL) AS frete_disponivel
FROM base
""")

print("gold.pedidos_liquido criada")




# GOLD · faturamento_mensal (versão com frete)
# Resumo por mês dos pedidos do Mercado Livre.
#
# Como funciona, passo a passo:
# 1. Lê a gold.pedidos_liquido (criada na célula anterior), que já traz tarifa e frete rateado por pedido.
# 2. CREATE OR REPLACE TABLE recria a tabela inteira a cada execução, então é seguro rodar de novo.
# 3. Agrupa pelo mês da data da venda (criado_em).
# 4. Faturamento, ticket médio e unidades contam só pedidos pagos (status 'paid').
#    Tarifas, frete e líquido já vêm zerados nos pedidos não pagos.
#    A coluna "pedidos" conta todos, pagos e cancelados.
#
# Colunas geradas:
#   mes                 primeiro dia do mês
#   pedidos             total de pedidos do mês
#   pedidos_pagos       pedidos com status 'paid'
#   pedidos_cancelados  pedidos com status 'cancelled'
#   faturamento         soma do valor_total dos pedidos pagos (valor dos produtos, sem descontar nada)
#   ticket_medio        faturamento dividido pelos pedidos pagos (NULLIF evita divisão por zero)
#   unidades            quantidade de itens vendidos nos pedidos pagos
#   tarifas             tarifas do Mercado Livre nos pedidos pagos
#   frete               frete pago pela loja nos pedidos pagos
#   valor_liquido       faturamento - tarifas - frete
#   margem_pct          valor_liquido / faturamento x 100
#   pagos_sem_frete     pedidos pagos cujo frete ainda não chegou (se > 0, o líquido do mês está incompleto)

spark.sql("""
CREATE OR REPLACE TABLE loja_ml.gold.faturamento_mensal
COMMENT 'Resumo mensal do Mercado Livre: pedidos, cancelamentos, faturamento (só pedidos pagos), unidades, tarifas, frete e valor líquido.'
AS
SELECT
    CAST(DATE_TRUNC('MONTH', criado_em) AS DATE)                              AS mes,
    COUNT(*)                                                                  AS pedidos,
    SUM(CASE WHEN status = 'paid' THEN 1 ELSE 0 END)                          AS pedidos_pagos,
    SUM(CASE WHEN status = 'cancelled' THEN 1 ELSE 0 END)                     AS pedidos_cancelados,
    ROUND(SUM(CASE WHEN status = 'paid' THEN valor_total ELSE 0 END), 2)      AS faturamento,
    ROUND(SUM(CASE WHEN status = 'paid' THEN valor_total ELSE 0 END)
          / NULLIF(SUM(CASE WHEN status = 'paid' THEN 1 ELSE 0 END), 0), 2)   AS ticket_medio,
    SUM(CASE WHEN status = 'paid' THEN quantidade ELSE 0 END)                 AS unidades,
    ROUND(SUM(tarifa_total), 2)                                               AS tarifas,
    ROUND(SUM(frete_vendedor), 2)                                             AS frete,
    ROUND(SUM(valor_liquido), 2)                                              AS valor_liquido,
    ROUND(SUM(valor_liquido)
          / NULLIF(SUM(CASE WHEN status = 'paid' THEN valor_total ELSE 0 END), 0) * 100, 1) AS margem_pct,
    SUM(CASE WHEN status = 'paid' AND NOT frete_disponivel THEN 1 ELSE 0 END) AS pagos_sem_frete
FROM loja_ml.gold.pedidos_liquido
GROUP BY 1
""")

print("gold.faturamento_mensal criada")