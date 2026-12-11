import io
from decimal import Decimal

from cotahist import linha, zip_cotahist


def test_parse_linha_le_os_campos(transform):
    item = transform.parse_linha(linha("PETR4", "20261210", 41.42, abertura=40.95, empresa="PETROBRAS",
                                       negocios=40881, volume=1586690925.0))
    assert item == {
        "ticker": "PETR4", "data": "2026-12-10", "mercado": "010", "empresa": "PETROBRAS",
        "abertura": Decimal("40.95"), "maxima": Decimal("41.42"), "minima": Decimal("40.95"),
        "fechamento": Decimal("41.42"), "negocios": 40881, "volume": Decimal("1586690925.00"),
    }


def test_parse_linha_ignora_cabecalho_e_linha_quebrada(transform):
    assert transform.parse_linha("00COTAHIST.2026BOVESPA 20261210".ljust(245)) is None
    assert transform.parse_linha("01202612") is None
    assert transform.parse_linha(linha("PETR4", "20261210", 0)) is None  # sem preço


def test_parse_cotahist_filtra_tickers_e_mercado(transform):
    linhas = [
        linha("PETR4", "20261210", 41.42),
        linha("PETR4F", "20261210", 41.40, mercado="020"),   # fracionário
        linha("PETR4", "20261210", 1.00, mercado="070"),     # opção com o mesmo código: fica de fora
        linha("MGLU3", "20261210", 10.00),                   # fora da lista
        linha("BPAC11", "20261210", 54.16),
    ]
    itens = transform.parse_cotahist(linhas, {"PETR4", "BPAC11"})
    assert [(i["ticker"], i["fechamento"]) for i in itens] == [("PETR4", Decimal("41.42")), ("BPAC11", Decimal("54.16"))]
    assert "mercado" not in itens[0]


def test_ler_zip_devolve_as_linhas(transform):
    conteudo = zip_cotahist([linha("VALE3", "20261210", 57.33)])
    linhas = list(transform.ler_zip(conteudo))
    assert len(linhas) == 3 and linhas[1].startswith("0120261210")


class FakeBatch:
    def __init__(self, destino):
        self.destino = destino

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def put_item(self, Item):
        self.destino.append(Item)


class FakeTable:
    def __init__(self):
        self.itens = []

    def batch_writer(self, overwrite_by_pkeys):
        assert overwrite_by_pkeys == ["ticker", "data"]
        return FakeBatch(self.itens)


class FakeS3:
    def get_object(self, Bucket, Key):
        conteudo = zip_cotahist([linha("VALE3", "20261210", 57.33), linha("MGLU3", "20261210", 10.0)])
        return {"Body": io.BytesIO(conteudo)}


def test_handler_grava_itens_do_evento_s3(transform, monkeypatch):
    tabela = FakeTable()
    monkeypatch.setattr(transform, "s3_client", lambda: FakeS3())
    monkeypatch.setattr(transform, "table", lambda: tabela)
    monkeypatch.setenv("TICKERS", "VALE3, petr4")
    evento = {"Records": [{"s3": {"bucket": {"name": "b"},
                                  "object": {"key": "raw/data%3D2026-12-10/COTAHIST_D10122026.ZIP"}}}]}

    resultado = transform.handler(evento, None)

    assert resultado == {"itens_gravados": 1}
    assert tabela.itens[0]["ticker"] == "VALE3"
    assert tabela.itens[0]["origem"] == "raw/data=2026-12-10/COTAHIST_D10122026.ZIP"
