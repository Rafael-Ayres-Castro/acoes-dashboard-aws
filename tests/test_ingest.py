import datetime as dt
import io
import urllib.error


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class FakeS3:
    def __init__(self):
        self.objetos = {}

    def put_object(self, Bucket, Key, Body, ContentType):
        self.objetos[Key] = Body


def test_baixar_pregao_monta_url(ingest, monkeypatch):
    chamadas = []

    def fake_urlopen(req, timeout):
        chamadas.append(req.full_url)
        return FakeResponse(b"zip")

    monkeypatch.setattr(ingest.urllib.request, "urlopen", fake_urlopen)
    assert ingest.baixar_pregao(dt.date(2026, 12, 10)) == b"zip"
    assert chamadas[0].endswith("/COTAHIST_D10122026.ZIP")


def test_dia_sem_pregao_retorna_none(ingest, monkeypatch):
    def fake_urlopen(req, timeout):
        raise urllib.error.HTTPError(req.full_url, 404, "Not Found", None, None)

    monkeypatch.setattr(ingest.urllib.request, "urlopen", fake_urlopen)
    assert ingest.baixar_pregao(dt.date(2026, 12, 25)) is None


def test_dias_uteis_pula_fim_de_semana(ingest):
    # 07/12/2026 é segunda; a janela de 7 dias até domingo 13/12 tem 5 dias úteis
    dias = ingest.dias_uteis(dt.date(2026, 12, 13), 7)
    assert [d.day for d in dias] == [7, 8, 9, 10, 11]


def test_handler_salva_pregoes_e_registra_feriados(ingest, monkeypatch):
    s3 = FakeS3()
    monkeypatch.setattr(ingest, "s3_client", lambda: s3)
    monkeypatch.setattr(ingest, "dias_uteis", lambda fim, dias: [dt.date(2026, 12, 24), dt.date(2026, 12, 25)])
    monkeypatch.setattr(ingest, "baixar_pregao", lambda dia: None if dia.day == 25 else b"zip")
    monkeypatch.setenv("RAW_BUCKET", "bucket-teste")

    resultado = ingest.handler({"dias": 2}, None)

    assert list(s3.objetos) == ["raw/data=2026-12-24/COTAHIST_D24122026.ZIP"]
    assert resultado["sem_pregao"] == ["2026-12-25"]
