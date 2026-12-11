import json
from decimal import Decimal


def item(data, fechamento):
    v = Decimal(str(fechamento))
    return {"data": data, "fechamento": v, "abertura": v, "maxima": v, "minima": v,
            "volume": Decimal("1000"), "empresa": "X"}


def test_dias_invalido_retorna_400(api):
    for dias in ("abc", "0", "9999"):
        resp = api.handler({"queryStringParameters": {"dias": dias}}, None)
        assert resp["statusCode"] == 400


def test_ticker_fora_da_lista_retorna_400(api):
    resp = api.handler({"queryStringParameters": {"ticker": "MGLU3"}}, None)
    assert resp["statusCode"] == 400
    assert "BPAC11" in json.loads(resp["body"])["opcoes"]


def test_sem_parametros_consulta_todas_as_acoes(api, monkeypatch):
    consultados = []
    monkeypatch.setattr(api, "consultar", lambda t, i, f: consultados.append(t) or [])

    resp = api.handler({"queryStringParameters": None}, None)
    corpo = json.loads(resp["body"])

    assert resp["statusCode"] == 200
    assert len(corpo["acoes"]) == 10 and corpo["referencia"] == "BOVA11"
    assert consultados[0] == "PETR4"
    assert corpo["acoes"][0]["ultimo"] is None  # sem dados ainda


def test_resumo_calcula_variacoes_e_risco(api, monkeypatch):
    precos = [("2026-12-01", 50.0), ("2026-12-02", 55.0), ("2026-12-03", 44.0), ("2026-12-04", 46.2)]
    monkeypatch.setattr(api, "consultar", lambda t, i, f: [item(d, p) for d, p in precos])

    resp = api.handler({"queryStringParameters": {"ticker": "bpac11", "dias": "7"}}, None)
    acao = json.loads(resp["body"])["acoes"][0]

    assert acao["ticker"] == "BPAC11" and acao["nome"] == "BTG Pactual Unit"
    assert acao["ultimo"]["fechamento"] == 46.2
    assert acao["variacao_dia_pct"] == 5.0          # 44 -> 46,2
    assert acao["variacao_periodo_pct"] == -7.6     # 50 -> 46,2
    assert acao["maior_queda_pct"] == -20.0         # pico 55 -> fundo 44
    assert acao["volatilidade_anual_pct"] > 0
    assert len(acao["historico"]) == 4


def test_metricas_com_poucos_dados(api):
    assert api.volatilidade_anual_pct([Decimal("10"), Decimal("11")]) is None
    assert api.maior_queda_pct([Decimal("10")]) is None
    assert api.maior_queda_pct([Decimal("10"), Decimal("12")]) == 0.0
    assert api.variacao_pct(Decimal("5"), None) is None
