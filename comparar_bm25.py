"""Comparação opcional de recuperação TF-IDF e BM25 (Stretch B)."""

import re
import unicodedata
from pathlib import Path

import pandas as pd
from rank_bm25 import BM25Okapi

from assistente import (
    LIMIAR_SIMILARIDADE,
    avaliar_perguntas,
    buscar,
    calcular_metricas,
    carregar_perguntas,
    main as gerar_saidas_obrigatorias,
    preparar_dados,
)


def tokenizar(texto: str) -> list[str]:
    """Repete minúsculas, remoção de acentos e tamanho mínimo do TF-IDF."""
    sem_acentos = "".join(
        caractere
        for caractere in unicodedata.normalize("NFKD", texto.lower())
        if not unicodedata.combining(caractere)
    )
    return re.findall(r"(?u)\b\w\w+\b", sem_acentos)


def criar_indice_bm25(chunks: pd.DataFrame) -> BM25Okapi:
    textos = chunks["secao"] + " " + chunks["texto"]
    return BM25Okapi([tokenizar(texto) for texto in textos])


def buscar_bm25(
    pergunta: str, chunks: pd.DataFrame, indice: BM25Okapi, k: int = 3
) -> list[dict]:
    if k <= 0:
        return []

    scores = indice.get_scores(tokenizar(pergunta))
    # Aplica o mesmo filtro de vigência da busca TF-IDF.
    vigentes = [
        posicao for posicao, status in enumerate(chunks["status"])
        if status == "vigente"
    ]
    melhores = sorted(vigentes, key=lambda posicao: scores[posicao], reverse=True)[:k]
    resultados = []
    for posicao in melhores:
        chunk = chunks.iloc[posicao].to_dict()
        chunk["score"] = float(scores[posicao])
        resultados.append(chunk)
    return resultados


def avaliar_comparacao(raiz: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    perguntas = carregar_perguntas(
        raiz, ("pergunta_id", "pergunta", "doc_esperado")
    )
    base = avaliar_perguntas(raiz, perguntas=perguntas)
    _, chunks, _, _ = preparar_dados(raiz)
    indice = criar_indice_bm25(chunks)
    linhas = []
    for pergunta in perguntas.itertuples(index=False):
        resultados = buscar_bm25(pergunta.pergunta, chunks, indice, k=3)
        linhas.append(
            {
                "pergunta_id": pergunta.pergunta_id,
                "doc_esperado": pergunta.doc_esperado,
                "doc_retornado_1": resultados[0]["doc_id"] if resultados else "nenhum",
                "doc_ids_top3": [chunk["doc_id"] for chunk in resultados],
                "score": resultados[0]["score"] if resultados else 0.0,
            }
        )
    return base, pd.DataFrame(linhas)


def gerar_evidencia_stretch(raiz: Path) -> str:
    base, bm25 = avaliar_comparacao(raiz)
    metrica_base = calcular_metricas(base)
    metrica_bm25 = calcular_metricas(bm25)
    base_por_id = base.set_index("pergunta_id")
    _, chunks, _, _ = preparar_dados(raiz)
    indice_bm25 = criar_indice_bm25(chunks)
    consulta_extra = "Quando recebo meus acessos?"
    top_extra_base = buscar(consulta_extra, k=1, raiz=raiz)[0]["doc_id"]
    top_extra_bm25 = buscar_bm25(consulta_extra, chunks, indice_bm25, k=1)[0]["doc_id"]
    linhas = [
        "# Stretch opcional — Opção B: TF-IDF × BM25",
        "",
        "O BM25 usa os mesmos chunks, os campos seção + texto e minúsculas sem acentos. "
        "Ambos os métodos excluem documentos revogados antes de escolher o top-3.",
        "",
        "| pergunta_id | doc_esperado | top-1 TF-IDF | top-1 BM25 | score BM25 | STATUS base | acerto BM25 |",
        "| --- | --- | --- | --- | ---: | --- | --- |",
    ]
    for linha in bm25.itertuples(index=False):
        status_base = base_por_id.loc[linha.pergunta_id, "status"]
        top1_base = base_por_id.loc[linha.pergunta_id, "doc_retornado_1"]
        if linha.doc_esperado == "nao_encontrado":
            acerto = "não aplicável"
        elif linha.doc_retornado_1 == linha.doc_esperado:
            acerto = "sim"
        else:
            acerto = "não"
        linhas.append(
            f"| {linha.pergunta_id} | {linha.doc_esperado} | {top1_base} | "
            f"{linha.doc_retornado_1} | {linha.score:.2f} | "
            f"{status_base} | {acerto} |"
        )

    total = metrica_base["total_respondiveis"]
    linhas.extend(
        [
            "",
            f"- TF-IDF Hit@1: {metrica_base['acertos_1']}/{total} = {metrica_base['hit_1']:.2f}.",
            f"- TF-IDF Hit@3: {metrica_base['acertos_3']}/{total} = {metrica_base['hit_3']:.2f}.",
            f"- BM25 Hit@1: {metrica_bm25['acertos_1']}/{total} = {metrica_bm25['hit_1']:.2f}.",
            f"- BM25 Hit@3: {metrica_bm25['acertos_3']}/{total} = {metrica_bm25['hit_3']:.2f}.",
            "",
            *[
                f"{linha.pergunta_id}: STATUS do assistente base {linha.status}; "
                "fora do denominador das métricas."
                for linha in base.itertuples(index=False)
                if linha.doc_esperado == "nao_encontrado"
            ],
            "",
            f"Consulta extra sobre acessos: top-1 TF-IDF {top_extra_base}; "
            f"top-1 BM25 {top_extra_bm25}.",
            "",
            "## Conclusão",
            "",
        ]
    )
    if (metrica_base["hit_1"], metrica_base["hit_3"]) == (
        metrica_bm25["hit_1"], metrica_bm25["hit_3"]
    ):
        linhas.append("1. TF-IDF e BM25 tiveram o mesmo Hit@1 e Hit@3 neste gabarito.")
    else:
        linhas.append("1. Os métodos tiveram resultados diferentes; a tabela mostra os casos.")
    linhas.extend(
        [
            f"2. Os scores BM25 têm escala própria; o limiar {LIMIAR_SIMILARIDADE:.2f} "
            "do cosseno não pode ser reutilizado.",
            f"3. Na consulta extra, TF-IDF retornou {top_extra_base} e BM25 "
            f"retornou {top_extra_bm25}; ambos usam o título da seção no índice.",
        ]
    )
    return "\n".join(linhas) + "\n"


def main() -> None:
    raiz = Path(__file__).resolve().parent
    gerar_saidas_obrigatorias(raiz)
    evidencia = gerar_evidencia_stretch(raiz)
    with (raiz / "saidas.md").open("a", encoding="utf-8") as saidas:
        saidas.write("\n" + evidencia)


if __name__ == "__main__":
    main()
