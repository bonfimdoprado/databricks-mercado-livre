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

## Tray (vendas por período)

- **De onde vem.** Relatório "Vendas por período" exportado do painel da loja na Tray (arquivo `.xlsx`). A API da Tray exige chaves de aplicativo liberadas pela Tray, que não foram obtidas, por isso a carga é por arquivo.
- **Um dia por linha.** O relatório é agregado por dia: não traz pedido, produto, frete nem tarifa. Por isso a Tray só tem faturamento, não tem valor líquido nem margem.
- **Faturamento.** `Valor das vendas` é o faturamento da Tray (vendas pagas, sem cancelados), equivalente ao `faturamento` do Mercado Livre.
- **Pedidos em outros status.** Em alguns dias, `pedidos` é maior que `vendas + cancelados`: são pedidos que não estão pagos nem cancelados. O relatório não informa o status deles. A gold mostra essa diferença em `pedidos_outros_status` e `valor_outros_status`, em vez de escondê-la.
- **Carga incremental.** Cada arquivo novo cobre só os dias seguintes ao último dia já carregado (`MAX(data)` da silver) e vai até **ontem**, nunca até hoje (o dia corrente ainda está incompleto). O relatório pode não trazer os últimos dias do período pedido, então o próximo arquivo sempre começa no dia seguinte ao último que está na silver.
- **Sem duplicidade.** Se alguma data aparecer duas vezes, a silver para com erro em vez de gravar. Isso acontece quando os períodos de dois arquivos se sobrepõem.
- **Arquivo original intocado.** O `.xlsx` é guardado como foi baixado; a bronze lê tudo como texto e a conversão de tipos acontece na silver.
- **Limite do dado.** Pedidos cancelados ou pagos depois da exportação não corrigem dias já carregados.
- **Nome do arquivo.** A bronze reconhece o que já foi carregado pelo nome do arquivo. Um arquivo corrigido, mas com o mesmo nome, é ignorado; para recarregar, é preciso apagar antes as linhas do arquivo antigo na bronze.

## Canais unificados (`loja_geral`)

- **Uma linha por dia e canal.** `silver.vendas_diarias` usa as mesmas colunas para todos os canais; `canal_vendas` diz de onde veio.
- **Nulo não é zero.** Unidades, tarifas, frete e valor líquido ficam nulos na Tray, porque o relatório não informa. Zero indicaria que não houve custo.
- **Mensal calculado do diário.** `gold.faturamento_mensal` soma a tabela diária, então os dois níveis sempre batem.
- **Conferência.** O notebook termina com uma consulta que compara o Mercado Livre unificado com `loja_ml.gold.faturamento_mensal`. O esperado é não devolver nenhuma linha.
- **Comparação entre canais.** O valor da Tray parece incluir o frete pago pelo cliente, e o do Mercado Livre considera só os produtos. Os dois não são exatamente a mesma medida.
- **Meta do mês.** Faturamento do mesmo mês do ano anterior + 20%, somando todos os canais.
- **Dias sem venda.** No painel, os dias sem venda do Mercado Livre aparecem como zero até a data da última extração. Na Tray, um dia sem linha significa relatório ainda não carregado.

## Segurança

- Nenhum segredo no código ou nos notebooks publicados.
- As credenciais ficam em uma tabela de configuração fora do repositório.
- O app do painel roda com uma service principal que só lê o schema `gold`.
- O app do Mercado Livre deve ter permissões **somente de leitura**.
