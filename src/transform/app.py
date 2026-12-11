"""Lambda de tratamento: lê o zip COTAHIST que chegou no S3, extrai as ações acompanhadas e grava no DynamoDB.

Disparada automaticamente por um evento "ObjectCreated" do bucket, no prefixo raw/.

O COTAHIST é um arquivo texto de largura fixa (245 caracteres por linha), em latin-1:
    linha "00" = cabeçalho, "01" = cotação de um papel, "99" = rodapé.
Os preços vêm sem vírgula, com 2 casas decimais implícitas: "0000000004142" = R$ 41,42.
"""
import io
import json
import os
import urllib.parse
import zipfile
from decimal import Decimal

import boto3

TICKERS_PADRAO = "PETR4,VALE3,ITUB4,BBDC4,BBAS3,BPAC11,ABEV3,WEGE3,B3SA3,BOVA11"
MERCADO_A_VISTA = "010"

# (início, fim) de cada campo, contando do 0 como no Python. Fonte: layout oficial do COTAHIST na B3.
CAMPOS = {
    "tipo": (0, 2),
    "data": (2, 10),
    "ticker": (12, 24),
    "mercado": (24, 27),
    "empresa": (27, 39),
    "abertura": (56, 69),
    "maxima": (69, 82),
    "minima": (82, 95),
    "fechamento": (108, 121),
    "negocios": (147, 152),
    "volume": (170, 188),
}

_s3 = None
_table = None


def s3_client():
    global _s3
    if _s3 is None:
        _s3 = boto3.client("s3")
    return _s3


def table():
    global _table
    if _table is None:
        _table = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])
    return _table


def campo(linha, nome):
    ini, fim = CAMPOS[nome]
    return linha[ini:fim].strip()


def preco(texto):
    """'0000000004142' -> Decimal('41.42')"""
    return (Decimal(int(texto)) / 100).quantize(Decimal("0.01"))


def parse_linha(linha):
    """Converte uma linha de cotação em item do DynamoDB. Devolve None se a linha não for de cotação válida."""
    if len(linha) < 188 or campo(linha, "tipo") != "01":
        return None
    try:
        d = campo(linha, "data")
        item = {
            "ticker": campo(linha, "ticker"),
            "data": f"{d[:4]}-{d[4:6]}-{d[6:8]}",
            "mercado": campo(linha, "mercado"),
            "empresa": campo(linha, "empresa"),
            "abertura": preco(campo(linha, "abertura")),
            "maxima": preco(campo(linha, "maxima")),
            "minima": preco(campo(linha, "minima")),
            "fechamento": preco(campo(linha, "fechamento")),
            "negocios": int(campo(linha, "negocios")),
            "volume": preco(campo(linha, "volume")),
        }
    except ValueError:
        return None
    return item if item["fechamento"] > 0 else None


def parse_cotahist(linhas, tickers):
    """Fica só com as ações da lista, no mercado à vista (sem fracionário, opções ou termo)."""
    itens = []
    for linha in linhas:
        if linha[12:24].strip() not in tickers:  # filtro barato antes de ler a linha inteira
            continue
        item = parse_linha(linha)
        if item and item["mercado"] == MERCADO_A_VISTA:
            item.pop("mercado")
            itens.append(item)
    return itens


def ler_zip(conteudo):
    """Abre o zip e devolve as linhas do .TXT de dentro, sem carregar tudo como texto de uma vez."""
    with zipfile.ZipFile(io.BytesIO(conteudo)) as z:
        nome = z.namelist()[0]
        with z.open(nome) as arquivo:
            for linha in io.TextIOWrapper(arquivo, encoding="latin-1"):
                yield linha.rstrip("\r\n")


def parse_tickers(texto):
    return {t.strip().upper() for t in texto.split(",") if t.strip()}


def handler(event, context):
    tickers = parse_tickers(os.environ.get("TICKERS", TICKERS_PADRAO))
    total = 0
    for record in event.get("Records", []):
        bucket = record["s3"]["bucket"]["name"]
        key = urllib.parse.unquote_plus(record["s3"]["object"]["key"])

        obj = s3_client().get_object(Bucket=bucket, Key=key)
        itens = parse_cotahist(ler_zip(obj["Body"].read()), tickers)

        # put_item com a mesma chave (ticker + data) sobrescreve: rodar de novo não duplica nada.
        with table().batch_writer(overwrite_by_pkeys=["ticker", "data"]) as batch:
            for item in itens:
                batch.put_item(Item={**item, "origem": key})
        total += len(itens)

    print(json.dumps({"evento": "tratamento_concluido", "itens_gravados": total}))
    return {"itens_gravados": total}
