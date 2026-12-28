"""Compara o corpus original com os Parquet baixados do S3."""

import argparse
from collections import Counter
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq


DOCUMENTOS = [
    "doc_id", "titulo", "area_responsavel", "vigencia_inicio",
    "versao", "status", "arquivo",
]
CHUNKS = ["doc_id", "secao", "texto", "status"]
STATUS = ("vigente", "revogada")


def ler_raw(raiz):
    docs = pd.read_csv(raiz / "metadados.csv", dtype=str, keep_default_na=False)
    if set(docs.columns) != set(DOCUMENTOS) or docs.empty:
        raise ValueError("CSV vazio ou com colunas diferentes das sete esperadas.")
    arquivos = docs["arquivo"].str.strip()
    if arquivos.eq("").any() or arquivos.duplicated().any():
        raise ValueError("Há arquivos vazios ou repetidos na coluna arquivo do CSV.")
    if not docs["status"].isin(STATUS).all():
        raise ValueError("Status inválido no CSV.")

    # Conta as seções pelas linhas do Markdown, sem chamar a transformação.
    chunks = []
    for doc in docs.itertuples(index=False):
        arquivo = raiz / "corpus" / doc.arquivo
        linhas = arquivo.read_text(encoding="utf-8-sig").splitlines()
        inicios = [i for i, linha in enumerate(linhas) if linha.startswith("## ")]
        if not inicios:
            raise ValueError(f"{doc.doc_id} sem seções no Markdown.")
        for inicio, fim in zip(inicios, inicios[1:] + [len(linhas)]):
            secao = linhas[inicio][3:].strip()
            texto = "\n".join(linhas[inicio + 1:fim]).strip()
            chunks.append((doc.doc_id, secao, texto, doc.status))
    return docs[DOCUMENTOS], pd.DataFrame(chunks, columns=CHUNKS)


def ler_parquet(caminho, colunas):
    tabela = pq.ParquetFile(caminho).read()
    if tabela.column_names != colunas:
        raise ValueError(f"Colunas inesperadas em {caminho}: {tabela.column_names}")
    for campo in tabela.schema:
        if not (pa.types.is_string(campo.type) or pa.types.is_large_string(campo.type)):
            raise ValueError(f"{caminho} tem {campo.name} do tipo {campo.type}, esperado texto.")
    return tabela.to_pandas()


def ler_trusted(raiz):
    metadados = raiz / "documentos/documentos.parquet"
    arquivos = {s: raiz / "chunks" / f"status={s}" / "chunks.parquet" for s in STATUS}
    esperados = {metadados, *arquivos.values()}
    for tabela in ("documentos", "chunks"):
        for arquivo in (raiz / tabela).rglob("*.parquet"):
            if arquivo not in esperados:
                raise ValueError(f"Parquet inesperado na tabela {tabela}: {arquivo}")

    docs = ler_parquet(metadados, DOCUMENTOS)
    partes = []
    for status, arquivo in arquivos.items():
        parte = ler_parquet(arquivo, CHUNKS[:-1])
        parte["status"] = status
        partes.append(parte)
    return docs, pd.concat(partes, ignore_index=True)


def conferir(nome, origem, destino, chave, esperado):
    print(f"\n{nome} — chave {', '.join(chave)}")
    print("Esquema conferido. Colunas de texto:", ", ".join(destino.columns))
    falha = False
    for zona, tabela in [("raw", origem), ("trusted", destino)]:
        nulos = tabela.isna().sum().sum()
        vazios = sum(tabela[col].str.strip().eq("").sum() for col in tabela)
        repetidos = tabela.duplicated(chave).sum()
        print(f"{zona} | linhas: {len(tabela)} | nulos: {nulos} | vazios: {vazios} "
              f"| chaves repetidas: {repetidos}")
        if len(tabela) != esperado:
            print(f"Contagem incorreta em {zona}. Esperado {esperado}, obtido {len(tabela)}.")
            falha = True
        if nulos or vazios or repetidos:
            falha = True
    return not falha


def por_documento(tabela):
    # A ordem pode mudar quando os dados são separados em partições.
    grupos = {}
    for linha in tabela.fillna("").itertuples(index=False, name=None):
        grupos.setdefault(linha[0], Counter())[linha] += 1
    return grupos


def reconciliar(raw, trusted):
    docs_raw, chunks_raw = map(por_documento, raw)
    docs_trusted, chunks_trusted = map(por_documento, trusted)
    ids = docs_raw.keys() | docs_trusted.keys() | chunks_raw.keys() | chunks_trusted.keys()
    print("\nDocumento | Docs raw | Docs trusted | Chunks raw | Chunks trusted | Resultado")
    correto = True
    for doc_id in sorted(ids):
        documentos = docs_raw.get(doc_id, Counter())
        documentos_s3 = docs_trusted.get(doc_id, Counter())
        secoes = chunks_raw.get(doc_id, Counter())
        secoes_s3 = chunks_trusted.get(doc_id, Counter())
        diferencas = []
        if documentos != documentos_s3:
            diferencas.append("metadados divergentes")
        if secoes != secoes_s3:
            diferencas.append("seções divergentes")
        if diferencas:
            correto = False
        print(
            doc_id or "(sem ID)", documentos.total(), documentos_s3.total(),
            secoes.total(), secoes_s3.total(), ", ".join(diferencas) or "iguais", sep=" | ",
        )
    return correto


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, required=True, help="Pasta do CSV e de corpus/")
    parser.add_argument("--trusted", type=Path, required=True, help="Pasta de documentos/ e chunks/")
    parser.add_argument("--documentos", type=int, default=12, help="Documentos esperados no lote")
    parser.add_argument("--secoes", type=int, default=46, help="Seções esperadas no lote")
    args = parser.parse_args()
    try:
        raw = ler_raw(args.raw)
        trusted = ler_trusted(args.trusted)
        docs_ok = conferir("documentos", raw[0], trusted[0], ["doc_id"], args.documentos)
        chunks_ok = conferir("chunks", raw[1], trusted[1], ["doc_id", "secao"], args.secoes)
        valores_ok = reconciliar(raw, trusted)
    except (OSError, ValueError, pa.ArrowException) as erro:
        parser.exit(1, f"Falha na validação: {erro}\n")
    if not (docs_ok and chunks_ok and valores_ok):
        parser.exit(1, "Falha na validação dos dados.\n")
    print("\nValidação concluída sem divergências.")


if __name__ == "__main__":
    main()
