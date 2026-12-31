"""Consulta avulsa com confirmação de contexto, separada do lote da P4."""

import argparse
import re
import sys
from itertools import pairwise
from pathlib import Path
from tempfile import TemporaryDirectory

import assistente as base
from fase2.src.p4 import assistente_aws


GENERICOS = base.TERMOS_GENERICOS_CONSULTA | {
    "prazo", "tempo", "preciso", "precisa", "tamanho", "quem", "durante", "recebo",
}
PERIODOS = {"mensal": "mes", "diario": "dia", "diaria": "dia", "semanal": "semana"}


def termos_em_comum(pergunta, trecho, analisar):
    consulta = [PERIODOS.get(t, t) for t in analisar(pergunta)]
    palavras = set(analisar(trecho["secao"] + " " + trecho["texto"]))
    if base.falta_detalhe(set(consulta), palavras):
        return 0

    termos = set(consulta) - GENERICOS
    palavras.update(analisar(trecho["titulo"]))
    palavras = {PERIODOS.get(t, t) for t in palavras}
    palavras |= {p[:-1] for p in palavras if p.endswith("s")}

    # O assunto pode coincidir sem o trecho informar o preço ou horário pedido.
    # A checagem acima já aceitou equivalências como “expiram” e “encerrados”.
    faltam = termos - palavras - base.TERMOS_DE_TERMINO
    pede_preco = any(t in consulta for t in ("valor", "preco", "custa", "custo"))
    if pede_preco and not re.search(r"\b(?:real|reais)\b|R\$", trecho["texto"], re.I):
        return 0
    if "valor" in consulta and faltam:
        return 0
    # Duas palavras seguidas sem apoio podem mudar o assunto inteiro.
    if "horas" in faltam or any(a in faltam and b in faltam for a, b in pairwise(consulta)):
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


def consultar(pergunta, raiz, bedrock=None):
    resposta, sugestao = orientar(pergunta, raiz)
    if sugestao:
        print(base.formatar_resposta(resposta), flush=True)
        print(f"Fazer uma nova consulta com este contexto? [s/N]\n{sugestao}", file=sys.stderr)
        if sys.stdin.readline().strip().lower() not in {"s", "sim"}:
            return
        resposta = base.responder(sugestao, raiz=raiz)

    if bedrock is not None and resposta["status"] == "encontrado":
        resposta, _ = assistente_aws.responder(resposta["pergunta"], raiz, bedrock)
    # Uma seção do Markdown pode ter mais de um parágrafo.
    resposta["resposta"] = " ".join(resposta["resposta"].split())
    print(base.formatar_resposta(resposta))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    origem = parser.add_mutually_exclusive_group(required=True)
    origem.add_argument("--local", type=Path, help="Pasta dos insumos para teste extrativo offline")
    origem.add_argument("--bucket", help="Bucket com o CSV e os documentos em raw/")
    parser.add_argument("--gerar", action="store_true", help="Autoriza uma chamada paga ao Bedrock")
    parser.add_argument("pergunta", help="Uma pergunta sintética entre aspas")
    args = parser.parse_args()
    pergunta = " ".join(args.pergunta.split())
    if not pergunta:
        parser.error("Informe a pergunta.")
    if args.local is not None:
        if args.gerar:
            parser.error("A geração da P4 exige --bucket.")
        consultar(pergunta, args.local)
        return

    import boto3
    from botocore.config import Config

    with TemporaryDirectory() as pasta:
        raiz = Path(pasta)
        s3 = boto3.client("s3", region_name=assistente_aws.REGIAO)
        assistente_aws.baixar_corpus(s3, args.bucket, raiz)
        bedrock = None
        if args.gerar:
            bedrock = boto3.client(
                "bedrock-runtime", region_name=assistente_aws.REGIAO,
                config=Config(retries={"total_max_attempts": 1}),
            )
        consultar(pergunta, raiz, bedrock)


if __name__ == "__main__":
    main()
