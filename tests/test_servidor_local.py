import datetime as dt
import importlib.util
import json
from pathlib import Path

import pytest

from cotahist import linha, zip_cotahist

ARQUIVO = Path(__file__).resolve().parent.parent / "local" / "servidor.py"


@pytest.fixture
def servidor():
    spec = importlib.util.spec_from_file_location("servidor_local", ARQUIVO)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)  # só carrega: não baixa nada nem abre porta
    return modulo


def test_carrega_cotacoes_usando_cache(servidor, monkeypatch, tmp_path):
    hoje = dt.date.today()
    dias = [hoje - dt.timedelta(days=2), hoje - dt.timedelta(days=1)]
    downloads = []

    def fake_baixar(dia):
        downloads.append(dia)
        if dia == dias[0]:
            return None  # feriado
        return zip_cotahist([linha("BPAC11", dia.strftime("%Y%m%d"), 54.16)])

    monkeypatch.setattr(servidor.ingest, "dias_uteis", lambda fim, n: dias)
    monkeypatch.setattr(servidor.ingest, "baixar_pregao", fake_baixar)

    servidor.carregar_cotacoes(dias=3, cache=tmp_path)
    servidor.carregar_cotacoes(dias=3, cache=tmp_path)  # segunda vez: tudo vem do cache

    assert len(downloads) == 2
    assert [i["data"] for i in servidor.COTACOES["BPAC11"]] == [dias[1].isoformat()]

    resp = servidor.api.handler({"queryStringParameters": {"ticker": "BPAC11", "dias": "7"}}, None)
    assert json.loads(resp["body"])["acoes"][0]["ultimo"]["fechamento"] == 54.16
