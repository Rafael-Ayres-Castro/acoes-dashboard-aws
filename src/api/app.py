"""Lambda da API: GET /acoes?dias=30

Devolve, para cada ação acompanhada, o último fechamento, as variações, métricas de risco
e o histórico diário para o gráfico. Com ?ticker=PETR4 devolve só uma ação.
"""
import datetime as dt
import json
import math
import os
import statistics
from decimal import Decimal

import boto3
from boto3.dynamodb.conditions import Key

TICKERS_PADRAO = "PETR4,VALE3,ITUB4,BBDC4,BBAS3,BPAC11,ABEV3,WEGE3,B3SA3,BOVA11"
REFERENCIA = "BOVA11"  # ETF que replica o Ibovespa: serve de comparação para as ações
NOMES = {
    "PETR4": "Petrobras PN",
    "VALE3": "Vale ON",
    "ITUB4": "Itaú Unibanco PN",
    "BBDC4": "Bradesco PN",
    "BBAS3": "Banco do Brasil ON",
    "BPAC11": "BTG Pactual Unit",
    "ABEV3": "Ambev ON",
    "WEGE3": "WEG ON",
    "B3SA3": "B3 ON",
    "BOVA11": "Ibovespa (ETF BOVA11)",
}
DIAS_PADRAO = 30
DIAS_MAX = 730
PREGOES_POR_ANO = 252

_table = None


def table():
    global _table
    if _table is None:
        _table = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])
    return _table


def tickers():
    texto = os.environ.get("TICKERS", TICKERS_PADRAO)
    return [t.strip().upper() for t in texto.split(",") if t.strip()]


def resposta(status, corpo):
    return {
        "statusCode": status,
        "headers": {"Content-Type": "application/json; charset=utf-8"},
        "body": json.dumps(
            corpo,
            ensure_ascii=False,
            default=lambda o: float(o) if isinstance(o, Decimal) else str(o),
        ),
    }


def consultar(ticker, inicio, fim):
    condicao = Key("ticker").eq(ticker) & Key("data").between(inicio, fim)
    itens, kwargs = [], {"KeyConditionExpression": condicao}
    while True:  # o DynamoDB pagina resultados grandes
        pagina = table().query(**kwargs)
        itens.extend(pagina.get("Items", []))
        if "LastEvaluatedKey" not in pagina:
            break
        kwargs["ExclusiveStartKey"] = pagina["LastEvaluatedKey"]
    return itens


def variacao_pct(atual, anterior):
    """Variação percentual com 2 casas; None quando não dá para calcular."""
    if not anterior:
        return None
    return round(float((Decimal(atual) - Decimal(anterior)) / Decimal(anterior) * 100), 2)


def volatilidade_anual_pct(precos):
    """Desvio padrão dos retornos diários, anualizado (x raiz de 252 pregões). Mede o quanto o preço oscila."""
    if len(precos) < 3:
        return None
    retornos = [math.log(float(b) / float(a)) for a, b in zip(precos, precos[1:])]
    return round(statistics.stdev(retornos) * math.sqrt(PREGOES_POR_ANO) * 100, 2)


def maior_queda_pct(precos):
    """Maior queda de um pico até um fundo no período (drawdown máximo), em % negativo."""
    if len(precos) < 2:
        return None
    pico, pior = float(precos[0]), 0.0
    for p in map(float, precos):
        pico = max(pico, p)
        pior = min(pior, (p - pico) / pico)
    return round(pior * 100, 2)


def resumo(ticker, itens):
    historico = [{"data": i["data"], "fechamento": i["fechamento"]} for i in itens]
    precos = [h["fechamento"] for h in historico]
    ultimo = itens[-1] if itens else None
    return {
        "ticker": ticker,
        "nome": NOMES.get(ticker) or (ultimo or {}).get("empresa", ticker),
        "ultimo": {
            "data": ultimo["data"],
            "fechamento": ultimo["fechamento"],
            "abertura": ultimo["abertura"],
            "maxima": ultimo["maxima"],
            "minima": ultimo["minima"],
            "volume": ultimo["volume"],
        } if ultimo else None,
        "variacao_dia_pct": variacao_pct(precos[-1], precos[-2]) if len(precos) > 1 else None,
        "variacao_periodo_pct": variacao_pct(precos[-1], precos[0]) if precos else None,
        "volatilidade_anual_pct": volatilidade_anual_pct(precos),
        "maior_queda_pct": maior_queda_pct(precos),
        "historico": historico,
    }


def handler(event, context):
    params = (event or {}).get("queryStringParameters") or {}
    lista = tickers()

    try:
        dias = int(params.get("dias", DIAS_PADRAO))
    except ValueError:
        return resposta(400, {"erro": "'dias' deve ser um número inteiro"})
    if not 1 <= dias <= DIAS_MAX:
        return resposta(400, {"erro": f"'dias' deve ficar entre 1 e {DIAS_MAX}"})

    ticker = params.get("ticker")
    if ticker:
        ticker = ticker.upper()
        if ticker not in lista:
            return resposta(400, {"erro": "Ação não acompanhada", "opcoes": lista})
        escolhidos = [ticker]
    else:
        escolhidos = lista

    fim = dt.date.today()
    inicio = fim - dt.timedelta(days=dias)
    acoes = [resumo(t, consultar(t, inicio.isoformat(), fim.isoformat())) for t in escolhidos]

    return resposta(200, {
        "inicio": inicio.isoformat(),
        "fim": fim.isoformat(),
        "fonte": "B3 - COTAHIST (fechamento diário, preços sem ajuste por proventos)",
        "referencia": REFERENCIA,
        "acoes": acoes,
    })
