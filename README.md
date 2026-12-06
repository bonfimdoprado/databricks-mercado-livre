# Lakehouse da Loja · Mercado Livre (Databricks)

## Descrição do Projeto

Este projeto realiza a extração, o tratamento e a análise dos dados de uma loja no Mercado Livre, usando **somente a API oficial** do Mercado Livre e o **Databricks** (plano Free Edition, computação Serverless). Os dados passam por uma arquitetura em camadas (**raw → bronze → silver → gold**), rodam todos os dias de forma automática por **Jobs** e são consumidos por um painel feito em **Databricks Apps** (Streamlit).

É um projeto pessoal de aprendizado, feito passo a passo, com dados reais de uma loja pequena. Nenhum dado pessoal de cliente é guardado nas camadas de análise nem publicado neste repositório.

O repositório foi pensado para receber **novas fontes de dados** no futuro: cada fonte fica em uma pasta própria (hoje, `mercado_livre/`).

## Tecnologia

Os softwares e recursos utilizados neste projeto foram:

- Databricks Free Edition (Serverless)
- Unity Catalog, Volumes e tabelas Delta
- Databricks Jobs (agendamento e alerta de falha)
- Databricks Apps
- Python 3 e Spark SQL

## Serviços usados

- API oficial do Mercado Livre (OAuth 2.0)
- GitHub

## Bibliotecas Python

- Requests
- Pandas
- Streamlit
- databricks-sql-connector
- databricks-sdk

## Informações do Projeto

### Arquitetura

```mermaid
flowchart LR
    A[API do Mercado Livre] --> B[(raw: arquivos JSON no Volume)]
    B --> C[bronze: tabelas Delta]
    C --> D[silver: dados limpos, sem duplicidade]
    D --> E[gold: tabelas de análise]
    E --> F[Painel em Databricks Apps]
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

Dois jobs rodam todos os dias, com alerta de falha por e-mail:

| Job | Horário | Tarefas |
|---|---|---|
| `mercado_livre_pedidos` | 18:00 | ingestão → bronze → silver → gold de pedidos |
| `mercado_livre_frete` | 18:30 | ingestão do frete → bronze → silver → gold de faturamento |

O job de frete roda depois porque precisa dos pedidos já atualizados, e a gold de faturamento precisa dos dois.

![Job de pedidos](docs/img/01_job_pedidos.png)

![Job de frete](docs/img/02_job_frete.png)

![Histórico de execuções](docs/img/03_execucoes.png)

O **Lineage** do Unity Catalog mostra o caminho de cada tabela, da origem até a gold:

![Lineage](docs/img/04_lineage.png)

### 8 - Painel (Databricks Apps)

O painel em Streamlit lê **somente o schema `gold`**: o app roda com uma identidade própria (service principal) que só tem permissão de leitura nessas tabelas. Mostra faturamento, tarifas, frete, valor líquido e margem, o comparativo mês a mês e a tabela de resumo.

![Painel](docs/img/05_painel.png)

O código está em [`mercado_livre/app/`](mercado_livre/app/).

## Regras de negócio importantes

- Só pedidos com status `paid` entram no faturamento. Cancelados ficam com valor líquido zero.
- A tarifa do Mercado Livre vem por unidade e é multiplicada pela quantidade.
- O frete é por envio e é rateado entre os pedidos pagos do mesmo envio, proporcionalmente ao valor.
- O número do pedido que aparece no painel do Mercado Livre é o `pack_id`.
- O painel do Mercado Livre inclui os pedidos cancelados nas vendas brutas; as tabelas gold deste projeto não.

## Estrutura do repositório

```text
.
├── README.md
├── docs/
│   ├── regras_de_negocio.md
│   ├── dicionario_de_dados.md
│   └── img/                       prints usados neste README
└── mercado_livre/                 uma pasta por fonte de dados
    ├── 00_setup                   catálogo, schemas e volume
    ├── 01_autorizacao_mercadolivre
    ├── 02_funcoes                 renovação do token e funções comuns
    ├── pedidos/                   ingestão, bronze, silver e gold de pedidos
    ├── valor_frete/               ingestão, bronze e silver do frete
    ├── faturamento/               gold que cruza pedidos e frete
    └── app/                       painel em Databricks Apps
```

## Como reproduzir

1. Crie um app no portal de desenvolvedores do Mercado Livre, com permissões **somente de leitura**, e anote o `client_id`, o `client_secret` e a URL de redirecionamento.
2. No Databricks, importe a pasta `mercado_livre/` e rode `00_setup`.
3. Rode `01_autorizacao_mercadolivre` seguindo as instruções do início do notebook (uma única vez).
4. Rode a ingestão, a bronze e a silver de `pedidos/` e de `valor_frete/`, e depois o notebook de `faturamento/` e as gold de pedidos.
5. Crie os dois jobs (veja a tabela da seção 7) e agende.
6. Crie um app em **Databricks Apps**, adicione o SQL warehouse como recurso, dê permissão de leitura no schema `gold` à service principal do app e publique os arquivos de `mercado_livre/app/`.

## Próximos passos

- Novas fontes de dados em pastas próprias (cada uma com sua ingestão, bronze, silver e gold).
- Mais indicadores no painel: preço por cartão, cancelamentos e filtro de período.
- Custo dos produtos, para chegar ao lucro por anúncio.
