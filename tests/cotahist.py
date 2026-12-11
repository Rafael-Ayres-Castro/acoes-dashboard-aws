"""Monta linhas e zips no formato COTAHIST da B3, para os testes não dependerem da internet."""
import io
import zipfile


def num(valor, tamanho):
    """Preço em reais -> texto sem vírgula com 2 casas implícitas e zeros à esquerda."""
    return str(round(valor * 100)).zfill(tamanho)


def linha(ticker, data, fechamento, abertura=None, mercado="010", empresa="EMPRESA", negocios=100, volume=1000.0):
    """data no formato AAAAMMDD. Gera uma linha de 245 caracteres como a da B3."""
    abertura = fechamento if abertura is None else abertura
    partes = [
        "01",                                  # 1-2   tipo de registro
        data,                                  # 3-10  data do pregão
        "02",                                  # 11-12 código BDI
        ticker.ljust(12),                      # 13-24 código de negociação
        mercado,                               # 25-27 tipo de mercado
        empresa.ljust(12)[:12],                # 28-39 nome resumido
        " " * 17,                              # 40-56 especificação, prazo, moeda
        num(abertura, 13),                     # 57-69 abertura
        num(max(abertura, fechamento), 13),    # 70-82 máxima
        num(min(abertura, fechamento), 13),    # 83-95 mínima
        num(fechamento, 13),                   # 96-108 média
        num(fechamento, 13),                   # 109-121 último (fechamento)
        "0" * 26,                              # 122-147 melhores ofertas
        str(negocios).zfill(5),                # 148-152 número de negócios
        "0" * 18,                              # 153-170 quantidade
        num(volume, 18),                       # 171-188 volume
    ]
    texto = "".join(partes)
    assert len(texto) == 188
    return texto.ljust(245)


def zip_cotahist(linhas, nome="COTAHIST_D10122026.TXT"):
    corpo = "\r\n".join(["00COTAHIST.2026BOVESPA 20261210".ljust(245), *linhas, "99COTAHIST".ljust(245)])
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        z.writestr(nome, corpo.encode("latin-1"))
    return buffer.getvalue()
