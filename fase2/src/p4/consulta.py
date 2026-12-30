"""Consulta avulsa com confirmação de contexto, separada do lote da P4."""

import re

import assistente as base


GENERICOS = base.TERMOS_GENERICOS_CONSULTA | {
    "prazo", "tempo", "preciso", "precisa", "tamanho", "quem", "durante",
}


def termos_em_comum(pergunta, trecho, analisar):
    consulta = set(analisar(pergunta))
    termos = consulta - GENERICOS
    texto = f"{trecho['titulo']} {trecho['secao']} {trecho['texto']}"
    palavras = set(analisar(texto))
    palavras |= {p[:-1] for p in palavras if p.endswith("s")}

    # O assunto pode coincidir sem o trecho informar o preço ou horário pedido.
    faltam = termos - palavras
    if "valor" in consulta and (faltam or not re.search(r"\b(?:real|reais)\b|R\$", trecho["texto"], re.I)):
        return 0
    if "horas" in faltam:
        return 0
    for composto in re.findall(r"\w+(?:-\w+)+", pergunta):
        if not set(analisar(composto)).issubset(palavras):
            return 0

    # Em perguntas mais longas aceitamos alguma variação de vocabulário.
    comuns = len(termos & palavras)
    if comuns <= len(faltam) or (comuns < 4 and len(faltam) > 1):
        return 0
    return comuns


def orientar(pergunta, raiz):
    """Retorna a resposta original ou uma recusa com eventual sugestão separada."""
    resposta = base.responder(pergunta, raiz=raiz)
    candidatos = base.buscar(pergunta, k=3, raiz=raiz)
    _, _, vetorizador, _ = base.preparar_dados(raiz)
    analisar = vetorizador.build_analyzer()
    comuns = [termos_em_comum(pergunta, t, analisar) for t in candidatos]
    if resposta["status"] == "encontrado" and comuns[0]:
        return resposta, None

    recusa = base.resposta_nao_encontrada(pergunta, resposta["score"])
    maior = max(comuns, default=0)
    if not maior or comuns.count(maior) > 1:
        return recusa, None

    trecho = candidatos[comuns.index(maior)]
    sugestao = f"{pergunta} ({trecho['secao']})"
    nova = base.responder(sugestao, raiz=raiz)
    if nova["status"] == "encontrado" and nova["fonte"] == base.montar_fonte(trecho, raiz):
        return recusa, sugestao
    return recusa, None
