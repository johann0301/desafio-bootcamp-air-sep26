import re
from pathlib import Path

import pandas as pd


def carregar_documentos(raiz: Path) -> pd.DataFrame:
    raiz = Path(raiz)
    documentos = pd.read_csv(raiz / "metadados.csv")
    documentos["texto"] = [
        (raiz / "corpus" / arquivo).read_text(encoding="utf-8")
        for arquivo in documentos["arquivo"]
    ]
    return documentos


def resumir_documentos(documentos: pd.DataFrame) -> pd.DataFrame:
    resumo = documentos[["doc_id", "status"]].copy()
    resumo["numero_palavras"] = [
        len(re.findall(r"\b\w+\b", texto)) for texto in documentos["texto"]
    ]
    return resumo


def gerar_evidencia_p0(documentos: pd.DataFrame) -> str:
    contagem = documentos["status"].value_counts()
    linhas = [
        "# Parte 0 — Setup e leitura do corpus",
        "",
        f"Documentos: {len(documentos)}. Vigentes: {contagem.get('vigente', 0)}. "
        f"Revogados: {contagem.get('revogada', 0)}.",
        "",
        "| doc_id | status | número de palavras |",
        "| --- | --- | ---: |",
    ]
    for doc in resumir_documentos(documentos).itertuples(index=False):
        linhas.append(f"| {doc.doc_id} | {doc.status} | {doc.numero_palavras} |")
    return "\n".join(linhas) + "\n"


def main() -> None:
    raiz = Path(__file__).resolve().parent
    documentos = carregar_documentos(raiz)
    status = documentos["status"].value_counts().to_dict()
    if len(documentos) != 12 or status != {"vigente": 11, "revogada": 1}:
        raise ValueError("O corpus deve ter 12 documentos: 11 vigentes e 1 revogado.")
    (raiz / "saidas.md").write_text(gerar_evidencia_p0(documentos), encoding="utf-8")


if __name__ == "__main__":
    main()
