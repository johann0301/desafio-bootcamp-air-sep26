import re
import sys
from functools import lru_cache
from pathlib import Path

import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


# P10 marcou 0,215; a menor pergunta respondível marcou 0,301.
LIMIAR_SIMILARIDADE = 0.29
RESPOSTA_NAO_ENCONTRADA = (
    "Não encontrei essa informação nas políticas vigentes. "
    "Procure a área de Pessoas e Cultura."
)
TERMOS_GENERICOS_CONSULTA = frozenset(
    "a as o os um uma de da do das dos em no na nos nas e ou que qual quais "
    "como quando por para com sem ao aos ate apos eu meu minha meus minhas "
    "posso pode devo deve quanto quantos quantas politica politicas empresa "
    "empresas valor valores informacao informacoes".split()
)
TERMOS_DE_TERMINO = {
    "vence", "vencem", "vencimento", "expira", "expiram", "expiracao", "validade",
    "acaba", "acabam", "termina", "terminam", "termino", "encerra", "encerram",
    "encerramento", "encerrado", "encerrada", "encerrados", "encerradas",
}
ATRIBUTOS = ({"cor", "cores"}, {"marca", "marcas"}, {"peso", "pesa"})


def carregar_documentos(raiz: Path) -> pd.DataFrame:
    raiz = Path(raiz)
    documentos = pd.read_csv(raiz / "metadados.csv")
    colunas_obrigatorias = ["doc_id", "titulo", "status", "arquivo"]
    faltantes = sorted(set(colunas_obrigatorias) - set(documentos.columns))
    if faltantes:
        raise ValueError(
            "metadados.csv sem colunas obrigatórias: " + ", ".join(faltantes)
        )
    if documentos[colunas_obrigatorias].isna().any().any():
        raise ValueError("metadados.csv contém campos obrigatórios vazios.")

    indices_disponiveis = []
    textos = []
    avisos = []
    for indice, doc in documentos.iterrows():
        caminho = raiz / "corpus" / doc["arquivo"]
        try:
            texto = caminho.read_text(encoding="utf-8")
        except FileNotFoundError:
            avisos.append(
                f"arquivo Markdown ausente para {doc['doc_id']}: {doc['arquivo']}."
            )
            continue
        except (OSError, UnicodeError) as erro:
            avisos.append(
                f"Markdown ilegível para {doc['doc_id']}: {doc['arquivo']} "
                f"({type(erro).__name__}: {erro})."
            )
            continue
        indices_disponiveis.append(indice)
        textos.append(texto)

    documentos = documentos.loc[indices_disponiveis].copy()
    documentos["texto"] = textos
    documentos.attrs["avisos_insumos"] = avisos
    if documentos.empty:
        detalhes = " ".join(avisos)
        raise ValueError(f"nenhum Markdown legível. {detalhes}".strip())
    return documentos


def criar_chunks(documentos: pd.DataFrame) -> pd.DataFrame:
    chunks = []
    for doc in documentos.itertuples(index=False):
        # O cabeçalho anterior ao primeiro ## não vira chunk.
        secoes = list(re.finditer(r"^## (.+)$", doc.texto, flags=re.MULTILINE))
        for indice, secao in enumerate(secoes):
            inicio = secao.end()
            if indice + 1 < len(secoes):
                fim = secoes[indice + 1].start()
            else:
                fim = len(doc.texto)
            chunks.append(
                {
                    "doc_id": doc.doc_id,
                    "titulo": doc.titulo,
                    "secao": secao.group(1).strip(),
                    "status": doc.status,
                    "texto": doc.texto[inicio:fim].strip(),
                }
            )
    return pd.DataFrame(chunks, columns=["doc_id", "titulo", "secao", "status", "texto"])


def criar_indice(chunks: pd.DataFrame):
    vetorizador = TfidfVectorizer(lowercase=True, strip_accents="unicode")
    # O nome da seção ajuda a encontrar respostas na FAQ.
    textos_indexados = chunks["secao"] + " " + chunks["texto"]
    matriz_chunks = vetorizador.fit_transform(textos_indexados)
    return vetorizador, matriz_chunks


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
        "Leitura dirigida pelo metadados.csv; vigência pela coluna status.",
        "",
        "| doc_id | status | número de palavras |",
        "| --- | --- | ---: |",
    ]
    for doc in resumir_documentos(documentos).itertuples(index=False):
        linhas.append(f"| {doc.doc_id} | {doc.status} | {doc.numero_palavras} |")
    if len(documentos) != 12 or contagem.to_dict() != {"vigente": 11, "revogada": 1}:
        linhas.extend(
            [
                "",
                "Inconsistência nos insumos: eram esperados 12 documentos "
                "(11 vigentes e 1 revogado). Continuo com os documentos disponíveis.",
            ]
        )
    for aviso in documentos.attrs.get("avisos_insumos", []):
        linhas.extend(["", f"Inconsistência nos insumos: {aviso}"])
    return "\n".join(linhas) + "\n"


def gerar_evidencia_p1(chunks: pd.DataFrame) -> str:
    linhas = [
        "# Parte 1 — Chunking por seção",
        "",
        f"Total de chunks: {len(chunks)}.",
        "",
        "| doc_id | número de chunks |",
        "| --- | ---: |",
    ]
    for doc_id, quantidade in chunks.groupby("doc_id", sort=False).size().items():
        linhas.append(f"| {doc_id} | {quantidade} |")

    exemplo = chunks.iloc[0]
    linhas.extend(
        [
            "",
            "Exemplo completo de chunk:",
            "",
            "```text",
            f"doc_id: {exemplo['doc_id']}",
            f"titulo: {exemplo['titulo']}",
            f"secao: {exemplo['secao']}",
            f"status: {exemplo['status']}",
            "texto:",
            exemplo["texto"],
            "```",
        ]
    )
    tamanhos = [
        len(re.findall(r"\b\w+\b", texto)) for texto in chunks["texto"]
    ]
    linhas.extend(
        [
            "",
            f"Tamanhos dos chunks: mínimo {min(tamanhos)} e "
            f"máximo {max(tamanhos)} palavras.",
        ]
    )
    return "\n".join(linhas) + "\n"


def gerar_evidencia_p2(matriz_chunks) -> str:
    linhas, colunas = matriz_chunks.shape
    return (
        "# Parte 2 — Indexação com TF-IDF\n\n"
        f"- Forma da matriz: ({linhas}, {colunas}).\n"
        f"- Tamanho do vocabulário: {colunas}.\n"
        "- Campos indexados: nome da seção e texto do chunk, para recuperar "
        "perguntas presentes no título da seção.\n"
        "- Pré-processamento: converti para minúsculas, removi acentos para "
        "aceitar perguntas sem acentuação e mantive stopwords para preservar "
        "negações em português.\n"
    )


# Evita refazer o índice a cada pergunta.
@lru_cache(maxsize=1)
def preparar_dados(raiz: Path):
    documentos = carregar_documentos(raiz)
    chunks = criar_chunks(documentos)
    if chunks.empty:
        raise ValueError("nenhuma seção ## legível encontrada no corpus.")
    vetorizador, matriz_chunks = criar_indice(chunks)
    return documentos, chunks, vetorizador, matriz_chunks


def buscar(pergunta: str, k: int = 3, *, raiz: Path | None = None) -> list[dict]:
    if k <= 0:
        return []

    raiz = Path(raiz) if raiz is not None else Path(__file__).resolve().parent
    _, chunks, vetorizador, matriz_chunks = preparar_dados(raiz)
    vetor_pergunta = vetorizador.transform([pergunta])
    scores = cosine_similarity(vetor_pergunta, matriz_chunks).ravel()

    # Escolhe os melhores trechos apenas entre os vigentes.
    indices_vigentes = [
        indice for indice, status in enumerate(chunks["status"]) if status == "vigente"
    ]
    indices_ordenados = sorted(
        indices_vigentes, key=lambda indice: scores[indice], reverse=True
    )[:k]

    resultados = []
    for indice in indices_ordenados:
        chunk = chunks.iloc[indice].to_dict()
        chunk["score"] = float(scores[indice])
        resultados.append(chunk)
    return resultados


def resposta_nao_encontrada(pergunta: str, score: float) -> dict:
    return {
        "pergunta": pergunta,
        "resposta": RESPOSTA_NAO_ENCONTRADA,
        "fonte": "nenhuma",
        "score": score,
        "status": "nao_encontrado",
    }


def falta_detalhe(termos: set[str], palavras: set[str]) -> bool:
    for grupo in ATRIBUTOS:
        if termos & grupo and grupo.isdisjoint(palavras):
            return True

    # Um prazo pode estar escrito como “em até 5 dias úteis”.
    if "prazo" in termos and "ate" in palavras and palavras & {"dias", "horas"}:
        return False
    return bool(termos & TERMOS_DE_TERMINO) and TERMOS_DE_TERMINO.isdisjoint(palavras)


def sem_suporte_lexical(
    pergunta: str, vetorizador: TfidfVectorizer, chunks: pd.DataFrame, trecho: dict
) -> bool:
    analisar = vetorizador.build_analyzer()
    termos = set(analisar(pergunta)) - TERMOS_GENERICOS_CONSULTA
    palavras = set(analisar(trecho["secao"] + " " + trecho["texto"]))
    if falta_detalhe(termos, palavras):
        return True

    vocabulario_vigente = set()
    for chunk in chunks.loc[chunks["status"] == "vigente"].itertuples(index=False):
        vocabulario_vigente.update(analisar(chunk.secao + " " + chunk.texto))
    conhecidos = sum(termo in vocabulario_vigente for termo in termos)
    desconhecidos = len(termos) - conhecidos
    # Recusa perguntas sem termos suficientes nos documentos vigentes.
    return conhecidos == 0 or (
        desconhecidos > 0 and (conhecidos < 2 or conhecidos < desconhecidos)
    )


def montar_fonte(chunk: dict, raiz: Path | None = None) -> str | None:
    fonte = (
        f"{chunk['doc_id']} | {chunk['titulo']} | "
        f"Seção: {chunk['secao']}"
    )
    # Algumas respostas da FAQ citam a política de origem.
    referencia = re.search(r"\bVeja a ([\w-]+)\b", chunk["texto"])
    if referencia is None:
        return fonte

    raiz = Path(raiz) if raiz is not None else Path(__file__).resolve().parent
    documentos, _, _, _ = preparar_dados(raiz)
    origem = documentos.loc[
        (documentos["doc_id"] == referencia.group(1))
        & (documentos["status"] == "vigente")
    ]
    if origem.empty:
        return None

    politica = origem.iloc[0]
    return (
        f"{fonte} | Política de origem: "
        f"{politica['doc_id']} | {politica['titulo']}"
    )


def responder(pergunta: str, *, raiz: Path | None = None) -> dict:
    resultados = buscar(pergunta, k=1, raiz=raiz)
    melhor = resultados[0] if resultados else None
    score = melhor["score"] if melhor else 0.0

    if score < LIMIAR_SIMILARIDADE:
        return resposta_nao_encontrada(pergunta, score)

    raiz = Path(raiz) if raiz is not None else Path(__file__).resolve().parent
    _, chunks, vetorizador, _ = preparar_dados(raiz)
    if sem_suporte_lexical(pergunta, vetorizador, chunks, melhor):
        return resposta_nao_encontrada(pergunta, score)

    fonte = montar_fonte(melhor, raiz=raiz)
    if fonte is None:
        return resposta_nao_encontrada(pergunta, score)

    return {
        "pergunta": pergunta,
        "resposta": melhor["texto"],
        "fonte": fonte,
        "score": score,
        "status": "encontrado",
    }


def formatar_resposta(resultado: dict) -> str:
    return "\n".join(
        [
            f"PERGUNTA: {resultado['pergunta']}",
            f"RESPOSTA: {resultado['resposta']}",
            f"FONTE: {resultado['fonte']}",
            f"SCORE: {resultado['score']:.2f}",
            f"STATUS: {resultado['status']}",
        ]
    )


def carregar_perguntas(
    raiz: Path, colunas_obrigatorias: tuple[str, ...]
) -> pd.DataFrame:
    caminho = raiz / "perguntas_gabarito.csv"
    if not caminho.exists():
        raise ValueError("perguntas_gabarito.csv ausente.")
    try:
        perguntas = pd.read_csv(caminho)
    except (OSError, UnicodeError, ValueError) as erro:
        raise ValueError(f"perguntas_gabarito.csv inválido: {erro}") from erro

    faltantes = sorted(set(colunas_obrigatorias) - set(perguntas.columns))
    if faltantes:
        raise ValueError(
            "perguntas_gabarito.csv sem colunas obrigatórias: "
            + ", ".join(faltantes)
        )
    if perguntas.empty:
        raise ValueError("perguntas_gabarito.csv sem perguntas.")
    if perguntas[list(colunas_obrigatorias)].isna().any().any():
        raise ValueError("perguntas_gabarito.csv contém campos obrigatórios vazios.")
    return perguntas


def gerar_evidencia_p3(raiz: Path) -> str:
    linhas = ["# Parte 3 — Recuperação top-K e vigência", ""]
    try:
        perguntas = carregar_perguntas(raiz, ("pergunta_id", "pergunta"))
    except ValueError as erro:
        linhas.append(f"Inconsistência nos insumos: {erro}")
        return "\n".join(linhas) + "\n"
    for pergunta_id in ("P01", "P02", "P10"):
        correspondencias = perguntas.loc[
            perguntas["pergunta_id"] == pergunta_id, "pergunta"
        ]
        if correspondencias.empty:
            linhas.append(f"Inconsistência nos insumos: {pergunta_id} ausente no gabarito.")
            linhas.append("")
            continue
        pergunta = correspondencias.iloc[0]
        linhas.append(f"{pergunta_id}: {pergunta}")
        linhas.append("")
        for posicao, chunk in enumerate(buscar(pergunta, k=3, raiz=raiz), start=1):
            linhas.append(
                f"{posicao}. doc_id: {chunk['doc_id']} | "
                f"seção: {chunk['secao']} | score: {chunk['score']:.2f}"
            )
        linhas.append("")
    return "\n".join(linhas).rstrip() + "\n"


def gerar_evidencia_p4(raiz: Path) -> str:
    linhas = ["# Parte 4 — Resposta extrativa e regra de não encontrado", ""]
    try:
        perguntas = carregar_perguntas(
            raiz, ("pergunta_id", "pergunta", "doc_esperado")
        )
    except ValueError as erro:
        linhas.append(f"Inconsistência nos insumos: {erro}")
        return "\n".join(linhas) + "\n"
    respostas = {
        linha.pergunta_id: responder(linha.pergunta, raiz=raiz)
        for linha in perguntas.itertuples(index=False)
    }
    respondiveis = perguntas.loc[
        perguntas["doc_esperado"] != "nao_encontrado", "pergunta_id"
    ]
    if "P10" in respostas and not respondiveis.empty:
        menor_score = min(
            respostas[pergunta_id]["score"] for pergunta_id in respondiveis
        )
        linhas.append(
            f"Threshold: {LIMIAR_SIMILARIDADE:.2f}. Escolhi esse valor entre "
            f"o score da P10 sem resposta ({respostas['P10']['score']:.3f}) "
            f"e o menor score das perguntas respondíveis ({menor_score:.3f}). "
            "Consultas sem termos específicos suficientes nos documentos vigentes também são recusadas."
        )
        linhas.append("")
    else:
        linhas.append(
            "Inconsistência nos insumos: falta P10 ou pergunta respondível "
            "para justificar o threshold."
        )
        linhas.append("")

    for pergunta_id in ("P02", "P10"):
        if pergunta_id not in respostas:
            linhas.append(f"Inconsistência nos insumos: {pergunta_id} ausente no gabarito.")
            linhas.append("")
            continue
        linhas.extend(
            [
                f"## {pergunta_id}",
                "",
                "```text",
                formatar_resposta(respostas[pergunta_id]),
                "```",
                "",
            ]
        )
    return "\n".join(linhas).rstrip() + "\n"


def avaliar_perguntas(
    raiz: Path, perguntas: pd.DataFrame | None = None
) -> pd.DataFrame:
    if perguntas is None:
        perguntas = carregar_perguntas(
            raiz, ("pergunta_id", "pergunta", "doc_esperado")
        )
    avaliacoes = []
    for linha in perguntas.itertuples(index=False):
        resultados = buscar(linha.pergunta, k=3, raiz=raiz)
        resposta = responder(linha.pergunta, raiz=raiz)
        avaliacoes.append(
            {
                "pergunta_id": linha.pergunta_id,
                "pergunta": linha.pergunta,
                "doc_esperado": linha.doc_esperado,
                "doc_retornado_1": resultados[0]["doc_id"] if resultados else "nenhum",
                "doc_ids_top3": [chunk["doc_id"] for chunk in resultados],
                "score": resposta["score"],
                "status": resposta["status"],
            }
        )
    return pd.DataFrame(avaliacoes)


def calcular_metricas(avaliacoes: pd.DataFrame) -> dict:
    respondiveis = avaliacoes.loc[
        avaliacoes["doc_esperado"] != "nao_encontrado"
    ]
    total = len(respondiveis)
    if total == 0:
        raise ValueError("O gabarito não contém perguntas respondíveis.")

    acertos_1 = sum(
        linha.doc_retornado_1 == linha.doc_esperado
        for linha in respondiveis.itertuples(index=False)
    )
    acertos_3 = sum(
        linha.doc_esperado in linha.doc_ids_top3
        for linha in respondiveis.itertuples(index=False)
    )
    return {
        "total_respondiveis": total,
        "acertos_1": acertos_1,
        "acertos_3": acertos_3,
        "hit_1": acertos_1 / total,
        "hit_3": acertos_3 / total,
    }


def gerar_evidencia_p5(raiz: Path) -> str:
    linhas = ["# Parte 5 — Avaliação com o gabarito", ""]
    try:
        perguntas = carregar_perguntas(
            raiz, ("pergunta_id", "pergunta", "doc_esperado")
        )
    except ValueError as erro:
        linhas.append(f"Inconsistência nos insumos: {erro}")
        return "\n".join(linhas) + "\n"

    avaliacoes = avaliar_perguntas(raiz, perguntas=perguntas)
    linhas.append(
        "Acerto: nas perguntas respondíveis, o primeiro documento deve ser o esperado; "
        "na pergunta sem resposta, STATUS deve ser nao_encontrado."
    )
    linhas.append("")
    linhas.append(
        "| pergunta_id | doc_esperado | doc_retornado_1 | score | STATUS | acerto |"
    )
    linhas.append("| --- | --- | --- | ---: | --- | --- |")
    for linha in avaliacoes.itertuples(index=False):
        if linha.doc_esperado == "nao_encontrado":
            acerto = linha.status == "nao_encontrado"
        else:
            acerto = linha.doc_retornado_1 == linha.doc_esperado
        linhas.append(
            f"| {linha.pergunta_id} | {linha.doc_esperado} | "
            f"{linha.doc_retornado_1} | {linha.score:.2f} | "
            f"{linha.status} | {'sim' if acerto else 'não'} |"
        )
    linhas.append("")
    metricas = calcular_metricas(avaliacoes)
    total = metricas["total_respondiveis"]
    linhas.append(
        f"- Hit@1: {metricas['acertos_1']}/{total} = {metricas['hit_1']:.2f}."
    )
    linhas.append(
        f"- Hit@3: {metricas['acertos_3']}/{total} = {metricas['hit_3']:.2f}."
    )
    linhas.append("")

    sem_resposta = avaliacoes.loc[
        avaliacoes["doc_esperado"] == "nao_encontrado"
    ]
    for linha in sem_resposta.itertuples(index=False):
        resultado = "acerto" if linha.status == "nao_encontrado" else "erro"
        linhas.append(f"{linha.pergunta_id}: STATUS {linha.status}; {resultado}.")

    caso_p05 = avaliacoes.loc[avaliacoes["pergunta_id"] == "P05"]
    if caso_p05.empty:
        linhas.append("Inconsistência nos insumos: P05 ausente para a análise.")
    else:
        caso = caso_p05.iloc[0]
        distancia = abs(caso["score"] - LIMIAR_SIMILARIDADE)
        linhas.extend(
            [
                "",
                "## Análise de caso próximo do limiar",
                "",
                f"1. P05 retornou {caso['doc_retornado_1']} com score "
                f"{caso['score']:.3f}, a {distancia:.3f} do limiar "
                f"{LIMIAR_SIMILARIDADE:.2f}.",
                "2. A pergunta usa ‘tamanho’ e ‘senha’, mas o trecho usa "
                "‘caracteres’ e ‘senhas’; essa diferença de palavras reduz "
                "a sobreposição lexical.",
                "3. Eu compararia o TF-IDF atual com n-gramas de caracteres "
                "do scikit-learn, mantendo a resposta extrativa, e mediria P05, "
                "P10, Hit@1, Hit@3 e o limiar.",
            ]
        )
    return "\n".join(linhas) + "\n"


def main(raiz: Path | None = None) -> None:
    raiz = Path(raiz) if raiz is not None else Path(__file__).resolve().parent
    try:
        documentos, chunks, vetorizador, matriz_chunks = preparar_dados(raiz)
    except (OSError, UnicodeError, ValueError) as erro:
        (raiz / "saidas.md").write_text(
            "# Parte 0 — Setup e leitura do corpus\n\n"
            f"Inconsistência nos insumos: {erro}\n"
            "Sem dados suficientes para construir o índice; a execução foi interrompida.\n",
            encoding="utf-8",
        )
        return

    partes = [
        gerar_evidencia_p0(documentos),
        gerar_evidencia_p1(chunks),
        gerar_evidencia_p2(matriz_chunks),
        gerar_evidencia_p3(raiz),
        gerar_evidencia_p4(raiz),
        gerar_evidencia_p5(raiz),
    ]
    (raiz / "saidas.md").write_text("\n".join(partes), encoding="utf-8")


def modo_interativo() -> None:
    while True:
        try:
            pergunta = input("Pergunta (Enter para sair): ").strip()
        except EOFError:
            break
        if not pergunta:
            break
        print()
        print(formatar_resposta(responder(pergunta)))
        print()


if __name__ == "__main__":
    if sys.argv[1:] == ["--interativo"]:
        modo_interativo()
    elif len(sys.argv) > 1:
        print(formatar_resposta(responder(" ".join(sys.argv[1:]))))
    else:
        main()
