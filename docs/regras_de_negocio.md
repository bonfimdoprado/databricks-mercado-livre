# Regras de negócio

Decisões tomadas no projeto e o motivo de cada uma.

## Pedidos

- **Só `paid` conta no faturamento.** Pedidos cancelados aparecem na contagem de pedidos e em `gold.cancelamentos`, mas não somam valor em nenhuma tabela de faturamento. O painel do Mercado Livre inclui os cancelados nas "vendas brutas", então os números do painel dele ficam maiores que os daqui.
- **Número do pedido.** O número que o painel do Mercado Livre mostra no cabeçalho do pedido é o `pack_id`. O `pedido_id` é o identificador interno de cada pedido dentro do pack.
- **Data da venda.** Os meses e as horas usam o horário de São Paulo (`criado_em`), definido no início do notebook com `spark.sql.session.timeZone`.
- **Preço bruto.** O campo `gross_price` da API não é confiável (vem zerado em parte do histórico), por isso não é usado.
- **Dados pessoais.** Nome, endereço e demais dados do comprador não são levados para a silver nem para a gold.

## Tarifa

- A tarifa de venda (`sale_fee`) vem **por unidade**. A tarifa total do pedido é a tarifa por unidade multiplicada pela quantidade.

## Frete

- O custo do frete vem de `/shipments/{id}/costs`, **por envio**. O valor que interessa para a loja é o `custo_vendedor`.
- Um envio pode ter mais de um pedido. Para não contar o frete em dobro, ele é **rateado entre os pedidos pagos do envio**, proporcionalmente ao `valor_total`.
- Pedido cancelado não recebe frete na conta (valor líquido zero).
- A coluna `frete_disponivel` indica se o frete do pedido já foi consultado. Se for `false`, o valor líquido está sem o frete daquele pedido.

## Valor líquido e margem

- `valor_liquido = valor_total − tarifa_total − frete_vendedor` (só pedidos pagos).
- `margem_pct = valor_liquido ÷ faturamento × 100`.
- A margem é **antes do custo do produto**, que ainda não faz parte do projeto. Não é lucro.

## Extração

- **Incremental.** A cada execução, busca pedidos atualizados desde a última extração, com 1 dia de margem. A marca de controle só é gravada no fim, depois que tudo foi salvo.
- **Raw é só acréscimo.** Cada coleta vira um arquivo novo; nada é sobrescrito.
- **Janela da API.** A API de pedidos devolve cerca de 12 meses de histórico.
- **Somente endpoints oficiais** do Mercado Livre.

## Segurança

- Nenhum segredo no código ou nos notebooks publicados.
- As credenciais ficam em uma tabela de configuração fora do repositório.
- O app do painel roda com uma service principal que só lê o schema `gold`.
- O app do Mercado Livre deve ter permissões **somente de leitura**.
