# acoes-dashboard-aws

**Dashboard de ações da B3 com pipeline serverless na AWS**

Pipeline de dados na AWS que baixa, todo dia útil, o **arquivo oficial de cotações da B3 (COTAHIST)**, guarda o original, extrai as ações acompanhadas e disponibiliza tudo numa **API REST**. Um **site em React** mostra o fechamento de cada ação, a variação no dia e no período, volatilidade, maior queda, um simulador de "quanto R$ X investidos viraram" e um gráfico comparando a ação com o Ibovespa. Falhas geram alerta por e-mail, e cada push na `main` passa pelos testes e faz o deploy automaticamente.

Ações acompanhadas: PETR4, VALE3, ITUB4, BBDC4, BBAS3, **BPAC11 (BTG Pactual)**, ABEV3, WEGE3, B3SA3 e o ETF **BOVA11** como referência do Ibovespa. A lista é um parâmetro do template.

## Arquitetura

```mermaid
flowchart TB
    subgraph coleta["① Coleta · todo dia útil às 21h"]
        direction LR
        A[EventBridge<br/>Scheduler] -->|dispara| B[Lambda Ingest]
        C[(B3<br/>arquivo COTAHIST)] -->|1 zip por pregão| B
    end

    subgraph dados["② Armazenamento e tratamento"]
        direction LR
        D[(S3 raw/<br/>zip original)] -->|ObjectCreated| E[Lambda Transform] -->|ações da lista| F[(DynamoDB<br/>ticker + data)]
    end

    subgraph consumo["③ Consumo"]
        direction LR
        U((Usuário)) --> S[Site React<br/>S3 website] -->|GET /acoes| H[API Gateway] --> I[Lambda API]
    end

    subgraph alertas["Monitoramento"]
        direction LR
        J[CloudWatch Alarms] --> K[SNS e-mail]
    end

    coleta -->|salva o bruto| dados
    dados -->|consulta| consumo
    consumo -.erro em qualquer Lambda.-> alertas
```

| Camada | Serviço | Papel |
|---|---|---|
| Orquestração | EventBridge Scheduler | Dispara a coleta de segunda a sexta, às 21h de São Paulo, depois que a B3 publica o arquivo do pregão |
| Ingestão | Lambda (Python) + S3 | Baixa o zip de cada pregão e salva o original em `raw/data=<AAAA-MM-DD>/`. Dias sem pregão (404) são registrados e pulados |
| Tratamento | Lambda (Python) + DynamoDB | Lê o texto de largura fixa da B3, fica só com o mercado à vista das ações da lista e grava preços como `Decimal` |
| Exposição | API Gateway HTTP + Lambda | `GET /acoes?dias=90`: último fechamento, variações, volatilidade anualizada, maior queda e histórico |
| Frontend | React (Vite) + S3 website | Simulador de investimento, métricas, gráfico com comparação ao Ibovespa e tabela |
| Observabilidade | CloudWatch Logs + Alarms + SNS | Logs estruturados em JSON e alerta por e-mail a cada erro |
| Infra e deploy | AWS SAM + GitHub Actions (OIDC) | Infraestrutura como código; testes e deploy automáticos sem chaves guardadas no GitHub |

## Decisões de projeto

- **Fonte oficial:** o COTAHIST é publicado pela própria B3, é gratuito e cobre todos os papéis. O trabalho de ler o layout de largura fixa fica na camada de tratamento, que é onde ele deve estar.
- **Camada raw separada da tratada:** o zip original fica no S3. Para acompanhar uma ação nova, basta mudar a lista e reprocessar, sem baixar nada de novo.
- **Idempotência:** a chave do DynamoDB é `ticker + data`. Rodar a coleta duas vezes sobrescreve os mesmos itens em vez de duplicar.
- **Coleta tolerante a falhas:** a coleta diária olha os últimos 5 dias, então um dia que faltou é recuperado na execução seguinte.
- **Métricas no servidor:** volatilidade e maior queda são calculadas na API, uma vez, e não em cada navegador.
- **Custos sob controle:** só serviços serverless pagos por uso, DynamoDB on-demand, retenção de logs de 14 dias e expiração dos arquivos raw em 90 dias.
- **Deploy seguro:** o GitHub Actions assume uma role IAM via OIDC, então nenhuma chave de acesso da AWS fica salva no repositório.

## Exemplo de uso

```bash
curl "https://<id>.execute-api.sa-east-1.amazonaws.com/acoes?ticker=BPAC11&dias=365"
```

```json
{
  "inicio": "2025-12-11",
  "fim": "2026-12-11",
  "fonte": "B3 - COTAHIST (fechamento diário, preços sem ajuste por proventos)",
  "referencia": "BOVA11",
  "acoes": [{
    "ticker": "BPAC11",
    "nome": "BTG Pactual Unit",
    "ultimo": {"data": "2026-12-10", "fechamento": 54.16, "abertura": 55.09, "maxima": 55.19, "minima": 53.64, "volume": 869903000.0},
    "variacao_dia_pct": -2.9,
    "variacao_periodo_pct": -1.13,
    "volatilidade_anual_pct": 51.68,
    "maior_queda_pct": -39.19,
    "historico": [{"data": "2025-12-11", "fechamento": 54.78}, "..."]
  }]
}
```

Parâmetros: `dias` (1 a 730, padrão 30) e `ticker` (opcional, uma das ações da lista). Sem `ticker`, a resposta traz todas.

> Os preços do COTAHIST não são ajustados por dividendos, desdobramentos ou grupamentos, então a simulação de investimento é aproximada. O site mostra dados históricos e não é recomendação de investimento.

## Estrutura

```
├── template.yaml            # infraestrutura (AWS SAM)
├── samconfig.toml           # configuração de deploy
├── src/
│   ├── ingest/app.py        # baixa o COTAHIST da B3 -> S3
│   ├── transform/app.py     # lê o layout da B3 -> DynamoDB
│   └── api/app.py           # GET /acoes, com as métricas
├── frontend/                # site React (Vite)
│   └── src/App.jsx          # simulador, métricas e tabela; Grafico.jsx desenha as linhas
├── local/servidor.py        # roda a API no seu PC, sem AWS
├── tests/                   # testes unitários (pytest), com arquivos COTAHIST de exemplo
├── events/backfill.json     # evento para carga histórica (1 ano)
└── .github/workflows/       # CI/CD
```

## Como rodar

O passo a passo completo, da criação da conta AWS ao deploy automático, está em [docs/PASSO_A_PASSO.md](docs/PASSO_A_PASSO.md).

```bash
pip install -r requirements-dev.txt && pytest -q   # testes
sam build && sam deploy --guided                    # primeiro deploy
```

### Sem AWS (no seu computador)

O `local/servidor.py` roda o mesmo código das Lambdas com os arquivos reais da B3, guardando os zips em `local/.cache` e as cotações na memória. Precisa de Python e Node.js 20+.

```bash
python local/servidor.py                    # terminal 1: API em http://127.0.0.1:8787/acoes
cd frontend && npm install && npm run dev   # terminal 2: site em http://localhost:5173
```

### Com a API da AWS

```bash
cd frontend
cp .env.example .env.local   # cole o ApiUrl dos Outputs
npm run dev
```

## Próximos passos

- Ajustar os preços por proventos e desdobramentos (fator de ajuste) para a simulação ficar exata
- Busca de qualquer ação da B3, gravando todos os papéis do mercado à vista
- Médias móveis e alerta por e-mail quando uma ação cruzar um preço escolhido
- CloudFront + HTTPS na frente do site
