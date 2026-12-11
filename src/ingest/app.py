"""Lambda de ingestão: baixa o arquivo oficial de cotações da B3 (COTAHIST) e salva o zip original no S3.

A B3 publica um arquivo por pregão com o resumo do dia de todos os papéis negociados:
    https://bvmf.bmfbovespa.com.br/InstDados/SerHist/COTAHIST_DddmmAAAA.ZIP
Em fim de semana e feriado não há pregão e o endereço responde 404.

Disparada todo dia útil pelo EventBridge Scheduler. Também pode ser chamada
manualmente com {"dias": 365} para fazer uma carga histórica (backfill).
"""
import datetime as dt
import json
import os
import urllib.error
import urllib.request

import boto3

B3_URL = "https://bvmf.bmfbovespa.com.br/InstDados/SerHist/COTAHIST_D{data}.ZIP"

_s3 = None


def s3_client():
    """Cria o cliente S3 só na primeira chamada (facilita os testes)."""
    global _s3
    if _s3 is None:
        _s3 = boto3.client("s3")
    return _s3


def baixar_pregao(dia, timeout=60):
    """Baixa o zip do pregão de um dia. Retorna None quando não houve pregão (404)."""
    url = B3_URL.format(data=dia.strftime("%d%m%Y"))
    req = urllib.request.Request(url, headers={"User-Agent": "acoes-dashboard-aws"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read()
    except urllib.error.HTTPError as err:
        if err.code == 404:
            return None
        raise


def dias_uteis(fim, dias):
    """Datas de segunda a sexta dos últimos `dias` dias (os feriados a B3 responde com 404)."""
    inicio = fim - dt.timedelta(days=dias - 1)
    total = (fim - inicio).days + 1
    return [d for d in (inicio + dt.timedelta(n) for n in range(total)) if d.weekday() < 5]


def handler(event, context):
    event = event or {}
    bucket = os.environ["RAW_BUCKET"]
    dias = int(event.get("dias", os.environ.get("DIAS_JANELA", "5")))

    salvos, sem_pregao = [], []
    for dia in dias_uteis(dt.date.today(), dias):
        conteudo = baixar_pregao(dia)
        if conteudo is None:
            sem_pregao.append(dia.isoformat())
            continue
        key = f"raw/data={dia.isoformat()}/COTAHIST_D{dia.strftime('%d%m%Y')}.ZIP"
        s3_client().put_object(Bucket=bucket, Key=key, Body=conteudo, ContentType="application/zip")
        salvos.append({"data": dia.isoformat(), "bytes": len(conteudo), "key": key})

    # Log estruturado: fica fácil de filtrar no CloudWatch Logs Insights.
    print(json.dumps({"evento": "ingestao_concluida", "arquivos": len(salvos), "sem_pregao": sem_pregao}))
    return {"arquivos": salvos, "sem_pregao": sem_pregao}
