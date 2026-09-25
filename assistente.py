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
