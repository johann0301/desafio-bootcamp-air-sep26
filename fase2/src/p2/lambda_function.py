import re
from contextlib import closing
from io import BytesIO

import boto3
import pandas as pd

s3 = boto3.client("s3")


def ler_arquivo(bucket, chave):
    objeto = s3.get_object(Bucket=bucket, Key=chave)
    with closing(objeto["Body"]) as corpo:
        return corpo.read()


def ler_metadados(bucket):
    csv = ler_arquivo(bucket, "raw/metadados.csv")
    documentos = pd.read_csv(BytesIO(csv), dtype=str, keep_default_na=False)

    colunas = [
        "doc_id", "titulo", "area_responsavel", "vigencia_inicio",
        "versao", "status", "arquivo",
    ]
    if set(documentos.columns) != set(colunas):
        raise ValueError("As colunas do metadados.csv não correspondem ao esquema esperado.")
    if documentos.empty:
        raise ValueError("O metadados.csv está sem documentos.")
    for coluna in ("doc_id", "arquivo"):
        valores = documentos[coluna].str.strip()
        if valores.eq("").any() or valores.duplicated().any():
            raise ValueError(f"Há valores vazios ou repetidos em {coluna}.")
    if not documentos["status"].isin(["vigente", "revogada"]).all():
        raise ValueError("Status inválido no metadados.csv.")
    return documentos[colunas]


def criar_chunks(doc, texto):
    # O cabeçalho antes do primeiro ## não faz parte das seções.
    secoes = list(re.finditer(r"^## (.+)$", texto, flags=re.MULTILINE))
    if not secoes:
        raise ValueError(f"Documento sem seções: {doc.arquivo}")

    chunks = []
    for indice, secao in enumerate(secoes):
        fim = secoes[indice + 1].start() if indice + 1 < len(secoes) else len(texto)
        titulo = secao.group(1).strip()
        trecho = texto[secao.end():fim].strip()
        if not titulo or not trecho:
            raise ValueError(f"Seção vazia em {doc.arquivo}: {titulo}")
        chunks.append({
            "doc_id": doc.doc_id,
            "secao": titulo,
            "texto": trecho,
            "status": doc.status,
        })
    return chunks


def gravar_tabelas(bucket, documentos, chunks):
    tabelas = {"trusted/documentos/documentos.parquet": documentos}
    for status in ("vigente", "revogada"):
        chave = f"trusted/chunks/status={status}/chunks.parquet"
        # O catálogo lê o status pelo caminho da partição.
        tabelas[chave] = chunks.loc[chunks["status"] == status, ["doc_id", "secao", "texto"]]

    arquivos = {}
    for chave, tabela in tabelas.items():
        parquet = tabela.to_parquet(engine="pyarrow", index=False)
        leitura = pd.read_parquet(BytesIO(parquet), engine="pyarrow")
        pd.testing.assert_frame_equal(tabela.reset_index(drop=True), leitura)
        arquivos[chave] = parquet

    for chave, parquet in arquivos.items():
        s3.put_object(Bucket=bucket, Key=chave, Body=parquet)

    return {chave: len(parquet) for chave, parquet in arquivos.items()}


def lambda_handler(event, context):
    bucket = event["bucket"]
    documentos = ler_metadados(bucket)
    registros = []
    arquivos_lidos = 0
    total_bytes = 0

    for doc in documentos.itertuples(index=False):
        conteudo = ler_arquivo(bucket, f"raw/corpus/{doc.arquivo}")
        texto = conteudo.decode("utf-8-sig").replace("\r\n", "\n")
        if not texto.strip():
            raise ValueError(f"Documento vazio: {doc.arquivo}")
        registros.extend(criar_chunks(doc, texto))
        arquivos_lidos += 1
        total_bytes += len(conteudo)

    chunks = pd.DataFrame(registros)
    tamanhos = gravar_tabelas(bucket, documentos, chunks)
    return {
        "documentos": len(documentos),
        "arquivos_lidos": arquivos_lidos,
        "bytes_markdown": total_bytes,
        "por_status": documentos["status"].value_counts().to_dict(),
        "chunks": len(chunks),
        "chunks_por_status": chunks["status"].value_counts().to_dict(),
        "chunks_por_documento": chunks.groupby("doc_id", sort=False).size().to_dict(),
        "parquet_bytes": tamanhos,
    }
