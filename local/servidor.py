"""Servidor local: roda a API de ações no seu computador, sem conta AWS.

Usa o mesmo código das Lambdas:
  - src/ingest    -> baixa os arquivos oficiais da B3 (COTAHIST), um por pregão;
  - src/transform -> extrai as ações acompanhadas;
  - src/api       -> monta a resposta de GET /acoes.
A diferença é que os zips ficam na pasta local/.cache (no lugar do S3) e as cotações
ficam na memória (no lugar do DynamoDB).

Uso (na pasta do projeto):
    .venv\\Scripts\\python local\\servidor.py
Depois, em outro terminal: cd frontend; npm run dev
"""
import datetime as dt
import importlib.util
import json
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

PORTA = 8787
DIAS = 400  # cobre o período de 1 ano do site
RAIZ = Path(__file__).resolve().parent.parent
CACHE = RAIZ / "local" / ".cache"


def carregar(nome):
    """As três Lambdas têm um arquivo app.py; carregamos cada um com um nome próprio."""
    spec = importlib.util.spec_from_file_location(f"{nome}_app", RAIZ / "src" / nome / "app.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


ingest = carregar("ingest")
transform = carregar("transform")
api = carregar("api")

# ticker -> lista de cotações diárias em ordem de data (o papel do DynamoDB)
COTACOES = {}


def zip_do_dia(dia, cache=CACHE):
    """Devolve o zip do pregão, baixando só se ainda não estiver no cache. None = não houve pregão."""
    arquivo = cache / f"COTAHIST_D{dia.strftime('%d%m%Y')}.ZIP"
    sem_pregao = cache / f"{dia.isoformat()}.sem-pregao"
    if arquivo.exists():
        return arquivo.read_bytes()
    if sem_pregao.exists():
        return None
    conteudo = ingest.baixar_pregao(dia)
    cache.mkdir(parents=True, exist_ok=True)
    if conteudo is None:
        if dia < dt.date.today():  # hoje pode só não ter saído ainda: tenta de novo na próxima vez
            sem_pregao.touch()
        return None
    arquivo.write_bytes(conteudo)
    return conteudo


def carregar_cotacoes(dias=DIAS, cache=CACHE):
    """Faz a "ingestão + tratamento" de cada pregão do período e guarda na memória."""
    lista = set(api.tickers())
    datas = ingest.dias_uteis(dt.date.today(), dias)

    def um_dia(dia):
        conteudo = zip_do_dia(dia, cache)
        return transform.parse_cotahist(transform.ler_zip(conteudo), lista) if conteudo else []

    COTACOES.clear()
    with ThreadPoolExecutor(max_workers=8) as pool:
        for n, itens in enumerate(pool.map(um_dia, datas), start=1):
            for item in itens:
                COTACOES.setdefault(item["ticker"], []).append(item)
            if n % 50 == 0 or n == len(datas):
                print(f"  {n}/{len(datas)} dias lidos", flush=True)
    for itens in COTACOES.values():
        itens.sort(key=lambda i: i["data"])


def consultar_memoria(ticker, inicio, fim):
    """Substitui a consulta ao DynamoDB: mesma assinatura, mesmo resultado."""
    return [i for i in COTACOES.get(ticker, []) if inicio <= i["data"] <= fim]


api.consultar = consultar_memoria


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlparse(self.path)
        if url.path.rstrip("/") != "/acoes":
            self.responder(404, json.dumps({"erro": "Use /acoes"}))
            return
        params = {k: v[0] for k, v in parse_qs(url.query).items()}
        resp = api.handler({"queryStringParameters": params or None}, None)
        self.responder(resp["statusCode"], resp["body"])

    def responder(self, status, corpo):
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")  # na AWS quem faz isso é o CORS do API Gateway
        self.end_headers()
        self.wfile.write(corpo.encode("utf-8"))

    def log_message(self, formato, *args):
        print(f"  {self.command} {self.path} -> {args[1] if len(args) > 1 else ''}")


def main():
    print("Lendo os arquivos da B3 (na primeira vez baixa ~1 ano de pregões, uns 100 MB; depois usa o cache)...")
    carregar_cotacoes()
    print(f"\nAPI local pronta em http://127.0.0.1:{PORTA}/acoes")
    print("Agora, em outro terminal: cd frontend; npm run dev   (Ctrl+C aqui para parar)\n")
    servidor = ThreadingHTTPServer(("127.0.0.1", PORTA), Handler)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nServidor parado.")


if __name__ == "__main__":
    main()
