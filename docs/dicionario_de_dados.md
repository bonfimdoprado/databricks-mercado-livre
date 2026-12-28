# Dicionário de dados

Catálogo: `loja_ml`. Schemas: `bronze`, `silver`, `gold` e `config`.

## silver.pedidos

Uma linha por pedido, com a versão mais recente.

| Coluna | Descrição |
|---|---|
| `pedido_id` | Identificador do pedido |
| `pack_id` | Número que aparece no painel do Mercado Livre |
| `status` | Situação do pedido (`paid`, `cancelled` etc.) |
| `status_detail` | Detalhe do status, quando a API informa |
| `anuncio_id` | Identificador do anúncio vendido |
| `produto` | Título do anúncio |
| `categoria_id` | Código da categoria |
| `tipo_anuncio` | Tipo do anúncio |
| `quantidade` | Unidades vendidas |
| `qtd_itens` | Quantidade de itens do pedido |
| `preco_unitario` | Preço de cada unidade |
| `tarifa_venda` | Tarifa do Mercado Livre **por unidade** |
| `valor_total` | Valor dos produtos do pedido |
| `valor_pago` | Valor pago pelo comprador |
| `moeda` | Moeda |
| `envio_id` | Identificador do envio (liga com `silver.frete`) |
| `canal` | Canal da venda |
| `fulfilled` | Campo `fulfilled` devolvido pela API |
| `cancelamento_codigo` | Motivo do cancelamento |
| `cancelamento_grupo` | Grupo do motivo |
| `cancelamento_solicitado_por` | Quem pediu o cancelamento |
| `cancelado_em` | Data e hora do cancelamento |
| `criado_em` | Data e hora da venda |
| `fechado_em` | Data e hora do fechamento |
| `atualizado_em` | Última atualização do pedido na API |
| `coletado_em` | Momento em que o dado foi coletado |

## silver.frete

Uma linha por envio consultado.

| Coluna | Descrição |
|---|---|
| `envio_id` | Identificador do envio |
| `http_status` | Resposta da consulta (200 = encontrado, 404 = envio sem custo) |
| `capturado_em` | Momento da consulta |
| `custo_total_envio` | Custo total do envio |
| `custo_comprador` | Parte paga pelo comprador |
| `custo_vendedor` | Parte paga pela loja |

## gold.pedidos_liquido

Uma linha por pedido.

| Coluna | Descrição |
|---|---|
| `pedido_id`, `pack_id`, `envio_id` | Identificadores |
| `criado_em` | Data e hora da venda |
| `status` | Situação do pedido |
| `anuncio_id`, `produto` | Anúncio vendido |
| `quantidade` | Unidades vendidas |
| `valor_total` | Valor dos produtos |
| `tarifa_total` | Tarifa do Mercado Livre do pedido (zero se não pago) |
| `frete_vendedor` | Parte do frete da loja rateada para este pedido (zero se não pago) |
| `valor_liquido` | `valor_total − tarifa_total − frete_vendedor` (zero se não pago) |
| `frete_disponivel` | `false` se o pedido tem envio, mas o frete ainda não foi consultado |

## gold.faturamento_mensal

Uma linha por mês.

| Coluna | Descrição |
|---|---|
| `mes` | Primeiro dia do mês |
| `pedidos` | Total de pedidos (pagos e cancelados) |
| `pedidos_pagos` | Pedidos com status `paid` |
| `pedidos_cancelados` | Pedidos com status `cancelled` |
| `faturamento` | Soma do valor dos pedidos pagos |
| `ticket_medio` | Faturamento dividido pelos pedidos pagos |
| `unidades` | Unidades vendidas nos pedidos pagos |
| `tarifas` | Tarifas do Mercado Livre |
| `frete` | Frete pago pela loja |
| `valor_liquido` | Faturamento − tarifas − frete |
| `margem_pct` | Valor líquido ÷ faturamento × 100 |
| `pagos_sem_frete` | Pedidos pagos ainda sem frete (se maior que zero, o líquido do mês está incompleto) |

## Outras tabelas gold

| Tabela | Granularidade | Principais colunas |
|---|---|---|
| `faturamento_diario` | um dia | `dia`, `pedidos_pagos`, `faturamento`, `media_movel_7d` |
| `produtos_mais_vendidos` | um anúncio | `anuncio_id`, `produto`, `pedidos`, `unidades`, `faturamento`, `preco_medio`, `tarifas`, `primeira_venda`, `ultima_venda`, `ranking_faturamento` |
| `cartoes_preco_unitario` | mês + anúncio + título + tipo | `unidades_por_kit`, `kits`, `cartoes`, `faturamento`, `preco_medio_kit`, `preco_por_cartao`, `tarifas` |
| `cancelamentos` | mês + motivo + quem pediu + anúncio | `pedidos_cancelados`, `unidades`, `valor_cancelado`, `horas_ate_cancelar` |
| `padrao_vendas` | dia da semana + hora | `dia_semana`, `hora`, `pedidos`, `faturamento` |
| `anuncios_parados` | um anúncio | `primeira_venda`, `ultima_venda`, `dias_sem_vender`, `pedidos_ultimos_90_dias` |
| `tipo_anuncio` | mês + tipo de anúncio | `pedidos`, `unidades`, `faturamento`, `preco_medio_item`, `tarifas`, `tarifa_pct` |
| `categorias` | mês + categoria | `pedidos`, `unidades`, `faturamento`, `tarifas` |

---

# Catálogo `loja_tray`

Schemas: `bronze`, `silver`, `gold` e `config`. Fonte: relatório "Vendas por período" da Tray (um dia por linha).

## bronze.vendas_por_periodo

Uma linha por dia de cada arquivo carregado. Todas as colunas de dados são texto, exatamente como vieram.

| Coluna | Descrição |
|---|---|
| `dia`, `quantidade_de_pedidos`, `valor_dos_pedidos`, `quantidade_de_vendas`, `valor_das_vendas`, `quantidade_de_pedidos_cancelados`, `valor_pedidos_cancelados`, `conversao_venda` | Colunas do relatório, com nomes sem acento e sem espaço |
| `periodo_inicio`, `periodo_fim` | Período do relatório, lido do título da planilha |
| `arquivo_origem` | Nome do arquivo `.xlsx` |
| `carregado_em` | Momento da carga |

## silver.vendas

Uma linha por dia.

| Coluna | Descrição |
|---|---|
| `data` | Dia |
| `pedidos` | Pedidos do dia (qualquer status) |
| `vendas` | Pedidos vendidos (pagos) |
| `ped_cancelados` | Pedidos cancelados |
| `vl_pedidos` | Valor de todos os pedidos |
| `vl_vendas` | Valor das vendas (o faturamento) |
| `vl_cancelados` | Valor dos pedidos cancelados |
| `conversao_pct` | Vendas ÷ pedidos × 100, como o relatório entrega |
| `arquivo_origem`, `carregado_em` | Origem do dado |

## gold.faturamento_mensal

Uma linha por mês.

| Coluna | Descrição |
|---|---|
| `mes` | Primeiro dia do mês |
| `pedidos` | Todos os pedidos |
| `pedidos_pagos` | Pedidos vendidos |
| `pedidos_cancelados` | Pedidos cancelados |
| `pedidos_outros_status` | Pedidos que não estão pagos nem cancelados |
| `faturamento` | Valor das vendas |
| `valor_cancelado` | Valor dos pedidos cancelados |
| `valor_outros_status` | Valor dos pedidos em outros status |
| `ticket_medio` | Faturamento ÷ pedidos pagos |
| `conversao_pct` | Pedidos pagos ÷ pedidos × 100 |

---

# Catálogo `loja_geral`

Schemas: `silver` e `gold`. Une as vendas de todos os canais.

## silver.vendas_diarias

Uma linha por dia e canal.

| Coluna | Descrição |
|---|---|
| `canal_vendas` | Canal de origem (`mercado_livre` ou `tray`) |
| `data` | Dia da venda |
| `pedidos` | Todos os pedidos |
| `pedidos_pagos` | Pedidos pagos |
| `pedidos_cancelados` | Pedidos cancelados |
| `pedidos_outros_status` | Pedidos que não estão pagos nem cancelados |
| `faturamento` | Valor dos pedidos pagos |
| `valor_cancelado` | Valor dos pedidos cancelados |
| `unidades`, `tarifas`, `frete`, `valor_liquido` | Só do Mercado Livre; nulos na Tray |
| `pagos_sem_frete` | Pedidos pagos ainda sem frete consultado; nulo na Tray |

## gold.faturamento_mensal

Uma linha por mês e canal. Tem as mesmas medidas de `silver.vendas_diarias`, somadas por mês, e mais:

| Coluna | Descrição |
|---|---|
| `mes` | Primeiro dia do mês |
| `ticket_medio` | Faturamento ÷ pedidos pagos |
| `margem_pct` | Valor líquido ÷ faturamento × 100; nulo na Tray |
