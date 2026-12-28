# Lakehouse da Loja · Mercado Livre e Tray (Databricks)

## Descrição do Projeto

Este projeto realiza a extração, o tratamento e a análise dos dados de uma loja que vende no Mercado Livre e na Tray, usando a **API oficial** do Mercado Livre, relatórios exportados da Tray e o **Databricks** (plano Free Edition, computação Serverless). Os dados passam por uma arquitetura em camadas (**raw → bronze → silver → gold**), são atualizados por **Jobs** (automáticos no Mercado Livre, sob demanda na Tray) e consumidos por dois painéis: um em **AI/BI Dashboards**, que junta os dois canais, e outro em **Databricks Apps** (Streamlit), com o detalhe do Mercado Livre.

É um projeto pessoal de aprendizado, feito passo a passo, com dados reais de uma loja pequena. Nenhum dado pessoal de cliente é guardado nas camadas de análise nem publicado neste repositório.

O repositório foi pensado para receber **novas fontes de dados** no futuro: cada fonte fica em uma pasta própria (hoje, `mercado_livre/` e `tray/`), a união dos canais fica em `loja_geral/` e as funções comuns ficam em `comum/`.

![Painel de vendas](docs/img/07_painel_mensal.png)

*Faturamento por mês e por canal. Os valores em reais foram cobertos de propósito.*

### O que este projeto mostra

- **Integração de fontes diferentes:** uma API com OAuth 2.0 e planilhas Excel chegam à mesma tabela, com as mesmas colunas.
- **Carga incremental:** só entra o que é novo, sem apagar o histórico bruto.
- **Qualidade de dados:** a silver da Tray para com erro se uma data se repetir, e uma consulta compara o total unificado com o total de origem.
- **Automação:** jobs com etapas dependentes atualizam da extração até a tabela que alimenta o painel.
- **Análise para decisão:** metas calculadas a partir do ano anterior, sazonalidade por dia e comparação entre canais.

## Tecnologia

Os softwares e recursos utilizados neste projeto foram:

- Databricks Free Edition (Serverless)
- Unity Catalog, Volumes e tabelas Delta
- Databricks Jobs (agendamento, execução sob demanda e alerta de falha)
- Databricks AI/BI Dashboards
- Databricks Apps
- Python 3 e Spark SQL
- Leitura de planilhas Excel (`.xlsx`) com pandas e openpyxl

## Serviços usados

- API oficial do Mercado Livre (OAuth 2.0)
- Relatórios exportados do painel da Tray (`.xlsx`)
- GitHub

## Bibliotecas Python

- Requests
- Pandas
- openpyxl
- Streamlit
- databricks-sql-connector
- databricks-sdk

## Informações do Projeto

### Arquitetura

```mermaid
flowchart LR
    A[API do Mercado Livre] --> B[(raw: arquivos no Volume)]
    T[Relatório da Tray em Excel] --> B
    B --> C[bronze: tabelas Delta]
    C --> D[silver: dados limpos, sem duplicidade]
    D --> E[gold: tabelas de análise por canal]
    D --> G[loja_geral: canais unificados]
    E --> G
    E --> F[Painel do Mercado Livre em Databricks Apps]
    G --> H[Painel de vendas em AI/BI Dashboards]
```

| Camada | O que guarda | Como é construída |
|---|---|---|
| raw | JSON exatamente como a API devolveu, um arquivo por coleta (com data e hora no nome) | Python (`requests`), só acrescenta arquivos |
| bronze | Uma linha por registro coletado, com o nome do arquivo e o momento da coleta | `read_files` em SQL, recriada a cada execução |
| silver | Uma linha por pedido (ou por envio), sem duplicidade e sem dados pessoais | SQL com `ROW_NUMBER` para ficar com a versão mais recente |
| gold | Tabelas prontas para análise (faturamento, produtos, cancelamentos etc.) | SQL com `CREATE OR REPLACE TABLE` |

### 1 - Autorização e credenciais

O acesso à API usa OAuth 2.0. O notebook `01_autorizacao_mercadolivre` troca o código de autorização pelos tokens e os guarda em uma tabela de configuração protegida. A partir daí, a função `obter_token()` (notebook `02_funcoes`) renova o acesso a cada execução e **salva o novo refresh token**, porque ele só pode ser usado uma vez.

Nenhuma senha ou token fica no código. Os dados sensíveis são digitados em caixinhas (widgets) e removidos depois do uso.

### 2 - Extração incremental (raw)

O notebook `10_ingestao_pedidos` baixa os pedidos pelo endpoint `/orders/search`:

- usa uma tabela de controle com a data da última extração, para baixar só o que mudou desde então;
- volta 1 dia a mais (margem de segurança), para pegar pedidos que mudaram de status;
- só marca a extração como concluída no final, para que uma falha no meio não perca dados;
- grava cada coleta em um arquivo JSON novo, nunca sobrescreve.

### 3 - Bronze

Um único comando junta todos os arquivos JSON do Volume e acrescenta duas colunas de origem:

```sql
CREATE OR REPLACE TABLE loja_ml.bronze.pedidos AS
SELECT *,
       _metadata.file_name              AS arquivo,
       _metadata.file_modification_time AS coletado_em
FROM read_files('/Volumes/loja_ml/bronze/raw/pedidos/', format => 'json', multiLine => true)
```

A bronze guarda **uma linha por coleta**: o mesmo pedido pode aparecer várias vezes, com status diferentes ao longo do tempo. A duplicidade é resolvida na silver.

### 4 - Silver

A silver fica com a versão mais recente de cada pedido e deixa os campos prontos para análise: valores como número, datas como data e hora, status, motivo de cancelamento e o item vendido. Os dados pessoais do comprador **não** entram nesta camada. Há também a tabela `silver.itens_pedido`, com uma linha por item.

### 5 - Frete (segundo endpoint)

O custo do frete não vem no pedido: ele é consultado por envio, em `/shipments/{id}/costs`. Os notebooks da pasta `valor_frete/` repetem o mesmo desenho (raw → bronze → silver):

- consulta só os envios que ainda não foram buscados, mais os de pedidos atualizados nos últimos 30 dias;
- faz pausa entre as chamadas e tenta de novo em caso de limite de requisições ou erro do servidor;
- a silver guarda o custo total do envio, quanto ficou com o comprador e quanto ficou com o vendedor.

### 6 - Gold

| Tabela | O que responde |
|---|---|
| `pedidos_liquido` | Quanto sobrou de cada pedido depois da tarifa e do frete |
| `faturamento_mensal` | Resumo por mês: faturamento, tarifas, frete, valor líquido e margem |
| `faturamento_diario` | Faturamento por dia, com média móvel de 7 dias |
| `produtos_mais_vendidos` | Desempenho de cada anúncio e ranking por faturamento |
| `cartoes_preco_unitario` | Preço pago por cartão, a partir da quantidade informada no título do anúncio |
| `cancelamentos` | Cancelamentos por mês, motivo, quem pediu e anúncio |
| `padrao_vendas` | Vendas por dia da semana e hora |
| `anuncios_parados` | Dias sem vender por anúncio |
| `tipo_anuncio` | Vendas e tarifa em % por tipo de anúncio |
| `categorias` | Vendas por categoria |

O valor líquido de cada pedido usa o frete rateado entre os pedidos pagos do mesmo envio, para que o custo do frete nunca seja contado em dobro:

```sql
CASE WHEN status = 'paid'
     THEN valor_total - tarifa_total
          - COALESCE(frete_envio * valor_total / NULLIF(soma_pagos_envio, 0), 0)
     ELSE 0 END AS valor_liquido
```

As regras completas estão em [`docs/regras_de_negocio.md`](docs/regras_de_negocio.md) e as colunas em [`docs/dicionario_de_dados.md`](docs/dicionario_de_dados.md).

### 7 - Jobs

Dois jobs do Mercado Livre rodam todos os dias, com alerta de falha por e-mail, e um job da Tray roda sob demanda:

| Job | Horário | Tarefas |
|---|---|---|
| `mercado_livre_pedidos` | 18:00 | ingestão → bronze → silver → gold de pedidos |
| `mercado_livre_frete` | 18:05 | ingestão do frete → bronze → silver → gold de faturamento do Mercado Livre → faturamento geral |
| `tray_faturamento` | sob demanda (sem agendamento) | bronze → silver de vendas da Tray → faturamento geral |

O job de frete roda depois porque precisa dos pedidos já atualizados, e a gold de faturamento precisa dos dois. Os jobs `mercado_livre_frete` e `tray_faturamento` terminam na mesma etapa, `gold_faturamento_geral`: qualquer canal que receba dados novos atualiza a tabela unificada.

![Job de pedidos](docs/img/01_job_pedidos.png)

![Job de frete](docs/img/02_job_frete.png)

![Job da Tray](docs/img/06_job_tray.png)

![Histórico de execuções](docs/img/03_execucoes.png)

O **Lineage** do Unity Catalog mostra o caminho de cada tabela, da origem até a gold:

![Lineage](docs/img/04_lineage.png)

### 8 - Painel do Mercado Livre (Databricks Apps)

O painel em Streamlit lê **somente o schema `gold`**: o app roda com uma identidade própria (service principal) que só tem permissão de leitura nessas tabelas. Mostra faturamento, tarifas, frete, valor líquido e margem, o comparativo mês a mês e a tabela de resumo.

![Painel](docs/img/05_painel.png)

O código está em [`mercado_livre/app/`](mercado_livre/app/).

### 9 - Tray (vendas por período)

A API da Tray exige chaves de aplicativo liberadas pela própria Tray, então a fonte é o relatório **"Vendas por período"**, exportado do painel da loja em `.xlsx` (uma linha por dia). A pasta `tray/vendas/` segue o mesmo desenho em camadas:

- **raw:** o arquivo `.xlsx` guardado como foi baixado, em um Volume (`loja_tray`).
- **bronze:** cada arquivo novo é acrescentado à tabela, com todas as colunas em texto, o período do relatório (lido do título da planilha) e o nome do arquivo. O notebook compara os arquivos da pasta com os já carregados, então só lê o que é novo.
- **silver:** converte os tipos (data, inteiros e decimais) e para com erro se alguma data aparecer duas vezes, em vez de gravar duplicado.
- **gold:** a Tray não tem uma gold própria; o faturamento mensal dela é calculado junto com o dos outros canais, em `loja_geral` (seção 10).

A carga é **incremental por arquivo**: cada exportação começa no dia seguinte ao último dia já carregado e vai até ontem. O job `tray_faturamento` não tem horário; ele é executado depois de subir um arquivo novo, e cada execução é uma entrega.

O relatório da Tray é agregado por dia e não traz frete nem tarifa, então a Tray tem **faturamento, mas não valor líquido nem margem**. Em alguns dias existem pedidos que não estão pagos nem cancelados; a tabela unificada os mostra em `pedidos_outros_status`.

### 10 - Canais unificados (`loja_geral`)

O notebook `gold_faturamento_geral` junta os canais em duas tabelas:

| Tabela | O que guarda |
|---|---|
| `loja_geral.silver.vendas_diarias` | Uma linha por dia e canal, com as mesmas colunas para todos |
| `loja_geral.gold.faturamento_mensal` | O resumo por mês e canal, calculado a partir da tabela diária |

- a coluna `canal_vendas` identifica a origem, então um canal novo (como a Shopee) entra com mais um `UNION ALL`;
- o que a Tray não informa (unidades, tarifas, frete e valor líquido) fica **nulo**, e não zero, para não parecer que o custo foi zero;
- a última célula é uma **conferência**: compara o Mercado Livre da tabela unificada com a gold do Mercado Livre e só devolve linhas se houver diferença em pedidos, faturamento ou valor líquido.

![Lineage dos canais unificados](docs/img/09_lineage_geral.png)

### 11 - Painel de vendas (AI/BI Dashboards)

O painel lê as tabelas unificadas e tem filtros de canal e de período em duas abas:

- **Mensal:** faturamento, pedidos e ticket médio, barras empilhadas por canal com uma linha de referência, a meta do mês (mesmo mês do ano anterior + 20%) e quanto falta vender por dia para chegar nela.
- **Diário:** quantidade de vendas e faturamento por dia, um calendário de vendas em mapa de calor, vendas por dia da semana e produtos mais vendidos (por enquanto, só do Mercado Livre).

![Painel de vendas, aba Diário](docs/img/08_painel_diario.png)

As consultas do painel estão em [`loja_geral/painel/consultas_painel.sql`](loja_geral/painel/consultas_painel.sql).

## Regras de negócio importantes

- Só pedidos com status `paid` entram no faturamento. Cancelados ficam com valor líquido zero.
- A tarifa do Mercado Livre vem por unidade e é multiplicada pela quantidade.
- O frete é por envio e é rateado entre os pedidos pagos do mesmo envio, proporcionalmente ao valor.
- O número do pedido que aparece no painel do Mercado Livre é o `pack_id`.
- O painel do Mercado Livre inclui os pedidos cancelados nas vendas brutas; as tabelas gold deste projeto não.
- Na Tray, o faturamento é o "Valor das vendas" do relatório (sem cancelados). As regras completas da Tray estão em [`docs/regras_de_negocio.md`](docs/regras_de_negocio.md).

## Estrutura do repositório

```text
.
├── README.md
├── docs/
│   ├── regras_de_negocio.md
│   ├── dicionario_de_dados.md
│   └── img/                       prints usados neste README
├── comum/                         funções usadas por mais de uma fonte
│   └── 01_funcoes                 ex.: padronização de nomes de coluna
├── mercado_livre/                 uma pasta por fonte de dados
│   ├── 00_setup                   catálogo, schemas e volume
│   ├── 01_autorizacao_mercadolivre
│   ├── 02_funcoes                 renovação do token e funções do Mercado Livre
│   ├── pedidos/                   ingestão, bronze, silver e gold de pedidos
│   ├── valor_frete/               ingestão, bronze e silver do frete
│   ├── faturamento/               gold que cruza pedidos e frete
│   └── app/                       painel em Databricks Apps
├── tray/
│   └── vendas/                    bronze e silver do relatório de vendas
└── loja_geral/                    união dos canais
    ├── 00_setup                   catálogo e schemas
    ├── faturamento/               vendas diárias e faturamento mensal de todos os canais
    └── painel/                    consultas do painel de vendas
```

## Como reproduzir

1. Crie um app no portal de desenvolvedores do Mercado Livre, com permissões **somente de leitura**, e anote o `client_id`, o `client_secret` e a URL de redirecionamento.
2. No Databricks, importe a pasta `mercado_livre/` e rode `00_setup`.
3. Rode `01_autorizacao_mercadolivre` seguindo as instruções do início do notebook (uma única vez).
4. Rode a ingestão, a bronze e a silver de `pedidos/` e de `valor_frete/`, e depois o notebook de `faturamento/` e as gold de pedidos.
5. Crie os dois jobs (veja a tabela da seção 7) e agende.
6. Crie um app em **Databricks Apps**, adicione o SQL warehouse como recurso, dê permissão de leitura no schema `gold` à service principal do app e publique os arquivos de `mercado_livre/app/`.

Para a Tray:

7. Crie o catálogo `loja_tray` (schemas `bronze`, `silver`, `gold`, `config`) e o Volume `loja_tray.bronze.raw`, e importe as pastas `comum/` e `tray/`.
8. Exporte o relatório "Vendas por período" do painel da Tray e suba o `.xlsx` em `/Volumes/loja_tray/bronze/raw/vendas_por_periodo/`.
9. Crie o job `tray_faturamento` (sem agendamento) e execute-o a cada arquivo novo. O próximo arquivo começa no dia seguinte ao último dia carregado e precisa ter um **nome diferente** dos anteriores.

Para os canais unificados:

10. Importe a pasta `loja_geral/`, rode `00_setup` e depois `faturamento/gold_faturamento_geral`.
11. Coloque `gold_faturamento_geral` como última etapa dos jobs `mercado_livre_frete` e `tray_faturamento`.
12. Crie um dashboard em **AI/BI Dashboards** com as consultas de `loja_geral/painel/consultas_painel.sql`.

## Próximos passos

- Incluir a Shopee como terceiro canal, quando o acesso à API for liberado.
- Trazer os produtos vendidos na Tray, para o ranking de produtos cobrir todos os canais.
- Mais indicadores no painel: preço por cartão e cancelamentos.
- Custo dos produtos, para chegar ao lucro por anúncio.
