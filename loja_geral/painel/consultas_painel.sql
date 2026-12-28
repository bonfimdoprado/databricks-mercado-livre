-- Consultas (datasets) do painel de vendas em AI/BI Dashboards.
-- Todas leem tabelas prontas; nenhuma traz dado pessoal de cliente.

-- =====================================================================
-- ds_vendas: Vendas por dia e canal
-- =====================================================================
-- Uma linha por dia e canal. Nos dias sem venda do ML entra zero (até a última extração).
-- A Tray já traz os dias zerados no relatório; dia sem linha = relatório não carregado.
WITH limites AS (
  SELECT MIN(data) AS ini,
    (SELECT to_date(left(MAX(ultima_extracao), 10)) FROM loja_ml.config.controle_extracao WHERE fonte = 'pedidos') AS fim
  FROM loja_geral.silver.vendas_diarias WHERE canal_vendas = 'mercado_livre'
),
dias_ml AS (SELECT explode(sequence(ini, fim, INTERVAL 1 DAY)) AS data FROM limites),
base AS (
  SELECT 'Mercado Livre' AS canal, d.data, COALESCE(v.pedidos_pagos, 0) AS pedidos_pagos, COALESCE(v.faturamento, 0) AS faturamento
  FROM dias_ml d LEFT JOIN loja_geral.silver.vendas_diarias v ON v.data = d.data AND v.canal_vendas = 'mercado_livre'
  UNION ALL
  SELECT CASE canal_vendas WHEN 'tray' THEN 'Tray' WHEN 'shopee' THEN 'Shopee' ELSE canal_vendas END, data, pedidos_pagos, faturamento
  FROM loja_geral.silver.vendas_diarias WHERE canal_vendas <> 'mercado_livre'
)
SELECT canal, data, pedidos_pagos, faturamento,
  date_format(data, 'yyyy-MM') AS mes, date_format(date_trunc('WEEK', data), 'yyyy-MM-dd') AS semana,
  element_at(array('1 seg', '2 ter', '3 qua', '4 qui', '5 sex', '6 sáb', '7 dom'), weekday(data) + 1) AS dia_semana
FROM base;
-- medida do dataset: ticket_medio = SUM(`faturamento`) / SUM(`pedidos_pagos`)

-- =====================================================================
-- ds_produtos: Produtos vendidos (ML)
-- =====================================================================
SELECT 'Mercado Livre' AS canal, to_date(from_utc_timestamp(p.criado_em, 'America/Sao_Paulo')) AS data,
  i.produto, i.quantidade, CAST(i.valor_item AS DECIMAL(14,2)) AS valor_item
FROM loja_ml.silver.itens_pedido i
JOIN loja_ml.silver.pedidos p ON p.pedido_id = i.pedido_id
WHERE p.status = 'paid';

-- =====================================================================
-- ds_atualizacao: Última venda por canal
-- =====================================================================
SELECT CASE canal_vendas WHEN 'mercado_livre' THEN 'Mercado Livre' WHEN 'tray' THEN 'Tray' ELSE canal_vendas END AS canal,
  date_format(MAX(CASE WHEN pedidos_pagos > 0 THEN data END), 'dd/MM/yyyy') AS ultima_venda
FROM loja_geral.silver.vendas_diarias GROUP BY 1;

-- =====================================================================
-- ds_meta: Meta do mês (ano anterior + 20%)
-- =====================================================================
-- Meta = faturamento do mesmo mês do ano anterior + 20%. Para mudar o percentual, altere o 1.20.
-- O mês da meta começa em jan/2027 e depois acompanha o mês atual sozinho.
WITH ref AS (
  SELECT hoje, GREATEST(CAST(trunc(hoje, 'MM') AS DATE), DATE'2027-01-01') AS ini
  FROM (SELECT to_date(from_utc_timestamp(current_timestamp(), 'America/Sao_Paulo')) AS hoje)
),
somas AS (
  SELECT r.hoje, r.ini, last_day(r.ini) AS fim,
    COALESCE(SUM(CASE WHEN v.data BETWEEN add_months(r.ini, -12) AND last_day(add_months(r.ini, -12)) THEN v.faturamento END), 0) AS ano_anterior,
    COALESCE(SUM(CASE WHEN v.data BETWEEN r.ini AND last_day(r.ini) THEN v.faturamento END), 0) AS vendido
  FROM ref r CROSS JOIN loja_geral.silver.vendas_diarias v GROUP BY r.hoje, r.ini
)
SELECT concat(element_at(array('Janeiro','Fevereiro','Março','Abril','Maio','Junho','Julho','Agosto','Setembro','Outubro','Novembro','Dezembro'), month(ini)), ' de ', year(ini)) AS mes_meta,
  ano_anterior, CAST(ano_anterior * 1.20 AS DECIMAL(14,2)) AS meta, vendido,
  CAST(GREATEST(ano_anterior * 1.20 - vendido, 0) AS DECIMAL(14,2)) AS falta,
  CAST(GREATEST(ano_anterior * 1.20 - vendido, 0) / (datediff(fim, GREATEST(hoje, ini)) + 1) AS DECIMAL(14,2)) AS por_dia
FROM somas;

-- =====================================================================
-- ds_metas_ano: Metas dos meses de 2027
-- =====================================================================
-- Cada mês de 2027 = mesmo mês de 2026 + 20%
SELECT date_format(add_months(trunc(data, 'MM'), 12), 'yyyy-MM') AS mes,
  SUM(faturamento) AS ano_anterior, CAST(SUM(faturamento) * 1.20 AS DECIMAL(14,2)) AS meta
FROM loja_geral.silver.vendas_diarias WHERE year(data) = 2026
GROUP BY 1 ORDER BY 1;
