# Passo a passo: do zero ao deploy automático

> **Já fez o projeto de câmbio (`cambio-dashboard-aws`)?** Então a conta AWS, o usuário `rafael-dev` e as ferramentas já estão prontos: pule as Etapas 0 a 2. Na Etapa 7, pule também a 7.1 (o provedor do GitHub é criado uma vez só por conta).

Tempo estimado: 2 a 3 horas na primeira vez. Os comandos estão para Windows (PowerShell). No Mac, troque `winget` por `brew` e use `/` nos caminhos.

---

## Etapa 0 — Proteja a sua conta AWS (faça isso primeiro)

1. Crie a conta em aws.amazon.com, se ainda não tiver.
2. Ative o **MFA** no usuário root: menu do canto superior direito > *Security credentials* > *Assign MFA device*.
3. Crie um **alerta de orçamento**: busque **Budgets** no console > *Create budget* > modelo **Zero spend budget** (avisa assim que qualquer centavo for cobrado) ou um *Monthly cost budget* de US$ 5. Coloque o seu e-mail.
4. No canto superior direito, troque a região para **South America (São Paulo) sa-east-1**.

> Este projeto usa só serviços pagos por uso (Lambda, S3, DynamoDB on-demand, API Gateway). Com o volume dele, o custo esperado é próximo de zero, mas o alerta é a sua rede de segurança.

## Etapa 1 — Usuário para trabalhar pelo terminal

Nunca use o usuário root no dia a dia.

1. No console, abra **IAM** > *Users* > *Create user*. Nome: `rafael-dev`.
2. Em *Permissions*, escolha *Attach policies directly* > marque **AdministratorAccess**. Isso é aceitável numa conta pessoal de estudo; numa empresa, você teria permissões mais restritas.
3. Abra o usuário criado > aba *Security credentials* > *Create access key* > opção **Command Line Interface (CLI)**. Copie o *Access key ID* e o *Secret access key*.

> As chaves dão acesso total à sua conta. Nunca coloque essas chaves em arquivo dentro do projeto nem no GitHub.

## Etapa 2 — Ferramentas no computador

```powershell
winget install Git.Git
winget install Python.Python.3.12
winget install Amazon.AWSCLI
winget install Amazon.SAM-CLI
winget install OpenJS.NodeJS.LTS   # para o frontend React
```

Feche e abra o terminal de novo e confira:

```powershell
git --version
python --version      # 3.12.x  (o sam build precisa da mesma versão do runtime)
aws --version
sam --version
node --version        # 20.x ou mais novo
```

Configure a AWS CLI com as chaves da Etapa 1:

```powershell
aws configure
# AWS Access Key ID: (cole)
# AWS Secret Access Key: (cole)
# Default region name: sa-east-1
# Default output format: json

aws sts get-caller-identity   # deve mostrar o usuário rafael-dev
```

## Etapa 3 — Entenda o projeto e rode os testes

Abra a pasta do projeto (`acoes-dashboard-aws`) no VS Code.

| Arquivo | O que faz |
|---|---|
| `template.yaml` | Descreve **toda** a infraestrutura: bucket, tabela, 3 Lambdas, agendamento, API, alarmes e e-mail de alerta |
| `src/ingest/app.py` | Baixa da B3 o arquivo oficial de cotações de cada pregão (COTAHIST, um zip por dia) e salva o original em `raw/` no S3 |
| `src/transform/app.py` | É acionada quando um arquivo chega no S3; lê o formato de largura fixa da B3, filtra as ações acompanhadas e grava no DynamoDB |
| `src/api/app.py` | Responde `GET /acoes` com o último fechamento, variações, volatilidade, maior queda e histórico de cada ação |
| `frontend/` | Site React (Vite): simulador de investimento, métricas de risco, gráfico com comparação ao Ibovespa e tabela das ações |
| `local/servidor.py` | Roda a API no seu computador, sem AWS, com os arquivos reais da B3 (Etapa 3.1) |
| `tests/` | Testes que simulam S3, DynamoDB e os arquivos da B3, sem precisar da AWS nem de internet |
| `.github/workflows/ci-cd.yml` | Roda os testes em todo push e faz deploy quando é na `main` |

```powershell
cd "C:\Users\Rayre\OneDrive\Documentos\acoes-dashboard-aws"
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
pytest -q          # esperado: 15 passed
```

> Se o PowerShell bloquear o `activate`, pule essa linha e use `.venv\Scripts\python -m pip ...` e `.venv\Scripts\python -m pytest -q`.

## Etapa 3.1 — Rodar tudo no seu computador, sem AWS

O `local/servidor.py` usa o mesmo código das três Lambdas (baixa os arquivos reais da B3, trata e responde `GET /acoes`), só que guardando os zips na pasta `local/.cache` e as cotações na memória, em vez de S3 e DynamoDB. Serve para ver o site funcionando antes de criar a conta AWS.

Precisa do Python (Etapa 3) e do Node.js (`winget install OpenJS.NodeJS.LTS`).

**Terminal 1 — API local** (na pasta do projeto):

```powershell
.venv\Scripts\python local\servidor.py
```

Na primeira vez ele baixa cerca de 1 ano de pregões (uns 280 arquivos, ~130 MB) e leva de 30 segundos a alguns minutos, dependendo da internet. Nas próximas, usa o cache e liga em segundos. Espere aparecer `API local pronta em http://127.0.0.1:8787/acoes`. Deixe esse terminal aberto.

**Terminal 2 — site React** (abra outro terminal no VS Code com o `+`):

```powershell
cd frontend
npm install        # só na primeira vez
npm run dev
```

Abra http://localhost:5173. Sem o arquivo `.env.local`, o site usa a API local automaticamente. Para parar, `Ctrl+C` em cada terminal.

> Para pegar os pregões novos, pare (`Ctrl+C`) e rode de novo: só os dias que faltam são baixados. A pasta `local/.cache` não vai para o GitHub.

## Etapa 4 — Primeiro deploy (manual)

```powershell
sam validate --lint
sam build
sam deploy --guided
```

Respostas do `--guided`:

| Pergunta | Resposta |
|---|---|
| Stack Name | `acoes-dashboard` |
| AWS Region | `sa-east-1` |
| Parameter AlertEmail | seu e-mail |
| Parameter Tickers | Enter (mantém as 10 ações, com o BOVA11 como referência do Ibovespa) |
| Confirm changes before deploy | `y` |
| Allow SAM CLI IAM role creation | `y` |
| Disable rollback | `n` |
| ApiFunction has no authentication. Is this okay? | `y` (é uma API pública de dados públicos) |
| Save arguments to configuration file | `y` |

Quando o terminal mostrar o *changeset*, confirme com `y`. No fim aparecem os **Outputs**. Copie o `ApiUrl`.

**Importante:** chega um e-mail da AWS Notifications. Clique em **Confirm subscription**, senão os alertas não chegam.

## Etapa 5 — Teste de ponta a ponta

1. **Carga histórica** (1 ano de pregões, uns 250 arquivos; leva alguns minutos), sem esperar o agendamento das 21h:

   ```powershell
   sam remote invoke IngestFunction --stack-name acoes-dashboard --event-file events/backfill.json
   ```

2. Espere uns 10 segundos (o S3 dispara o tratamento sozinho) e consulte a API:

   ```powershell
   curl.exe "COLE_O_ApiUrl_AQUI?ticker=BPAC11&dias=30"
   curl.exe "COLE_O_ApiUrl_AQUI"                # as 10 ações, últimos 30 dias
   curl.exe "COLE_O_ApiUrl_AQUI?ticker=MGLU3"   # fora da lista: deve responder 400 com as opções
   ```

3. Veja os logs do tratamento:

   ```powershell
   sam logs -n TransformFunction --stack-name acoes-dashboard
   ```

4. **Teste o alerta** forçando um erro no tratamento (o arquivo não existe):

   ```powershell
   sam remote invoke TransformFunction --stack-name acoes-dashboard --event '{\"Records\":[{\"s3\":{\"bucket\":{\"name\":\"nao-existe\"},\"object\":{\"key\":\"x.json\"}}}]}'
   ```

   Em até ~5 minutos chega o e-mail do alarme. Isso vira um bom print para o README.

5. **Rode o frontend React localmente:**

   ```powershell
   cd frontend
   copy .env.example .env.local     # abra o .env.local e cole o ApiUrl (agora o site usa a AWS, não a API local)
   npm install
   npm run dev                      # abra http://localhost:5173
   cd ..
   ```

   Mude o valor da simulação, troque o período (1 mês a 1 ano), clique numa ação da tabela, use *Comparar com Ibovespa* e passe o mouse no gráfico. O site publicado na AWS (Output `FrontendUrl`) só fica com conteúdo depois do primeiro deploy pelo GitHub Actions (Etapa 8), que faz o build e envia os arquivos para o bucket.

6. No console, olhe o que foi criado: **S3** (pasta `raw/`), **DynamoDB** > *Explore items*, **Lambda**, **CloudWatch** > *Alarms* e **EventBridge** > *Schedules*.

## Etapa 6 — Repositório no GitHub (pode fazer antes da AWS)

1. Em github.com, clique em **New repository**. Nome: `acoes-dashboard-aws`, **Public**, **sem** README, .gitignore ou licença (o projeto já tem).
2. Dentro da pasta do projeto (troque `SEU_USUARIO`):

   ```powershell
   git init
   git add .
   git commit -m "Dashboard de ações da B3 serverless na AWS"
   git branch -M main
   git remote add origin https://github.com/SEU_USUARIO/acoes-dashboard-aws.git
   git push -u origin main
   ```

3. Abra a aba **Actions** do repositório: os jobs `test` (Python) e `frontend` (build do React) rodam e ficam verdes. O job `deploy` aparece como *skipped* (pulado) até você ligar a AWS na Etapa 8. Isso é de propósito: o push nunca fica vermelho por falta de AWS.

> Se o `git push` reclamar de *rejected* / *fetch first*, o repositório foi criado com README ou licença. Rode `git pull origin main --allow-unrelated-histories`, salve a mensagem que abrir e faça o `git push -u origin main` de novo.

## Etapa 7 — Deploy automático com GitHub Actions (OIDC)

O GitHub vai "assumir" uma role na sua conta AWS por alguns minutos a cada deploy, sem chave guardada em lugar nenhum.

**7.1 — Provedor de identidade do GitHub na AWS**

IAM > *Identity providers* > *Add provider*:
- Provider type: **OpenID Connect**
- Provider URL: `https://token.actions.githubusercontent.com`
- Audience: `sts.amazonaws.com`

**7.2 — Role que o GitHub vai assumir**

IAM > *Roles* > *Create role* > **Web identity**:
- Identity provider: `token.actions.githubusercontent.com`
- Audience: `sts.amazonaws.com`
- GitHub organization: **seu usuário do GitHub**
- GitHub repository: `acoes-dashboard-aws`
- GitHub branch: `main`

Permissões: **AdministratorAccess** (o SAM precisa criar roles, buckets e tabelas; mesma observação da Etapa 1). Nome: `github-deploy-acoes-dashboard`. Depois de criar, copie o **ARN** da role (algo como `arn:aws:iam::123456789012:role/github-deploy-acoes-dashboard`).

> A role só aceita pedidos vindos da branch `main` do seu repositório. Nenhum outro repositório consegue usá-la.

**7.3 — Segredos no GitHub**

No repositório: *Settings* > *Secrets and variables* > *Actions* > *New repository secret*:

| Name | Valor |
|---|---|
| `AWS_DEPLOY_ROLE_ARN` | o ARN copiado |
| `ALERT_EMAIL` | seu e-mail |

## Etapa 8 — Ligar o deploy automático

No repositório: *Settings* > *Secrets and variables* > *Actions* > aba **Variables** > *New repository variable*:

| Name | Valor |
|---|---|
| `DEPLOY_AWS` | `true` |

Depois, faça qualquer commit e push (ou, na aba **Actions**, abra a última execução e clique em *Re-run all jobs*). Agora os jobs `test` e `frontend` rodam primeiro e, se passarem, o `deploy` atualiza a stack, gera o build do site com a URL da API e envia para o bucket. Abra o `FrontendUrl` dos Outputs para ver o site no ar. A partir de agora, todo push na `main` faz isso sozinho.

**Teste o fluxo:** mude algo pequeno (por exemplo, um nome em `NOMES` em `src/api/app.py`), faça commit e push, e veja a API mudar sem você rodar nenhum comando de deploy.

## Etapa 9 — Deixe o repositório apresentável

- Adicione ao README prints do e-mail de alerta, do DynamoDB com dados e da aba Actions verde.
- No GitHub, preencha o *About* (descrição + tópicos: `aws`, `serverless`, `python`, `aws-lambda`, `data-pipeline`).
- Fixe o repositório no seu perfil (*Customize your pins*).

## Etapa 10 — Apagar tudo (quando não quiser mais)

```powershell
aws s3 rm s3://NOME_DO_BUCKET --recursive    # o nome está nos Outputs (RawBucketName)
aws s3 rm s3://NOME_DO_BUCKET_DO_SITE --recursive   # Output FrontendBucketName
sam delete --stack-name acoes-dashboard
```

Os buckets precisam estar vazios para o `sam delete` conseguir apagá-lo. A tabela, as Lambdas, os alarmes e os logs saem junto com a stack.

---

## Problemas comuns

| Sintoma | Causa provável |
|---|---|
| `sam build` reclama da versão do Python | O Python 3.12 não está no PATH. Use `py -3.12` ou rode `sam build --use-container` (precisa do Docker) |
| API responde `"ultimo": null` / site diz que não há cotações | O tratamento ainda não rodou ou falhou: veja `sam logs -n TransformFunction --stack-name acoes-dashboard` |
| O pregão de hoje não aparece | A B3 publica o arquivo do dia só depois do fechamento do mercado. A coleta roda às 21h e olha os últimos 5 dias, então recupera qualquer dia que tenha faltado |
| Sábado, domingo e feriado não aparecem | Normal: não há pregão. A B3 responde 404 e a coleta registra o dia em `sem_pregao` |
| Uma ação "caiu" 50% ou mais de um dia para o outro | Provavelmente um desdobramento ou grupamento: os preços do COTAHIST não são ajustados. Confira nos comunicados da empresa |
| Quero acompanhar outra ação | Mude o parâmetro `Tickers` no `sam deploy` (ou o padrão no `template.yaml`) e rode o backfill de novo |
| Job `deploy` fica *skipped* | Falta a variável `DEPLOY_AWS` = `true` (Etapa 8). Atenção: é em *Variables*, não em *Secrets* |
| Job `deploy` falha com *Not authorized to perform sts:AssumeRoleWithWebIdentity* | Usuário/repositório/branch digitados errado na role da Etapa 7.2, ou o segredo `AWS_DEPLOY_ROLE_ARN` errado |
| Site mostra *Não consegui falar com a API (http://127.0.0.1:8787...)* | O servidor local não está rodando: `.venv\Scripts\python local\servidor.py` em outro terminal |
| Site mostra *Defina VITE_API_URL* | Build de produção sem a URL da API: crie o `frontend/.env.local` com o `ApiUrl` |
| Site mostra *Failed to fetch* | URL errada no `.env.local`, ou a stack ainda sem o CORS: rode `sam build` e `sam deploy` de novo |
| Deploy falha no `FrontendBucketPolicy` com *Access Denied* | O *Block Public Access* está ligado na conta inteira: S3 > *Block Public Access settings for this account* |
| Alarme não manda e-mail | A assinatura do SNS não foi confirmada (Etapa 4) |

## Para estar pronto na entrevista

Você deve conseguir explicar com as suas palavras:

1. Por que separar `raw/` no S3 do dado tratado no DynamoDB? *(reprocessar sem chamar a API de novo; auditoria)*
2. O que acontece se a coleta rodar duas vezes no mesmo dia? *(nada duplica: a chave é ticker + data)*
3. Como você leu o arquivo da B3? *(é texto de largura fixa: cada campo está numa posição da linha, e os preços vêm sem vírgula com 2 casas implícitas)*
4. Por que usar `Decimal` e não `float`? *(o DynamoDB exige; e float perde precisão com valores financeiros)*
5. Como a Lambda de tratamento sabe que tem arquivo novo? *(evento `ObjectCreated` do S3)*
6. Por que OIDC em vez de colocar as chaves da AWS nos *secrets*? *(credenciais temporárias, nada para vazar)*
7. O que você faria se o site da B3 ficasse fora do ar? *(retry com backoff, DLQ, alarme já avisa)*
8. Por que o site precisa de CORS? *(o navegador bloqueia chamadas a outro domínio se a API não autorizar; o `CorsConfiguration` do template libera só GET)*
9. Por que o build do React acontece no deploy e não no seu PC? *(a URL da API só existe depois do `sam deploy`; o pipeline lê o Output e injeta em `VITE_API_URL`)*
10. O que é volatilidade e como você calculou? *(desvio padrão dos retornos diários, vezes a raiz de 252 pregões para anualizar)*
11. Por que comparar com o BOVA11? *(é um ETF que replica o Ibovespa e está no mesmo arquivo da B3; o índice em si não está)*
12. Qual a limitação da simulação de investimento? *(preços sem ajuste por dividendos e desdobramentos; o próximo passo seria usar o fator de ajuste)*
13. Como isso se compara a uma automação em UiPath com Orchestrator? *(agendamento = trigger, S3/fila = queue, CloudWatch = logs/alertas do Orchestrator)*
