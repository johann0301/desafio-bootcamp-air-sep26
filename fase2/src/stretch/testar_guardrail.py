"""Testa uma entrada no Guardrail da Horizonte, sem gerar resposta com um modelo."""

import argparse

import boto3
from botocore.config import Config


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("guardrail_id", help="ID do Guardrail na conta da turma")
    parser.add_argument("pergunta", help="Pergunta sintética de até 1.000 caracteres")
    args = parser.parse_args()
    if not 0 < len(args.pergunta.strip()) <= 1000:
        parser.error("Informe uma pergunta entre 1 e 1.000 caracteres.")

    cliente = boto3.client(
        "bedrock-runtime", region_name="us-east-1", config=Config(retries={"total_max_attempts": 1})
    )
    resultado = cliente.apply_guardrail(
        guardrailIdentifier=args.guardrail_id,
        guardrailVersion="DRAFT",
        source="INPUT",
        content=[{"text": {"text": args.pergunta.strip()}}],
        outputScope="FULL",
    )
    print("Pergunta:", args.pergunta.strip())
    print("Ação:", resultado["action"])
    for avaliacao in resultado["assessments"]:
        for topico in avaliacao.get("topicPolicy", {}).get("topics", []):
            if topico.get("detected") or topico["action"] == "BLOCKED":
                print("Tópico detectado:", topico["name"])
    for saida in resultado["outputs"]:
        print("Mensagem:", saida["text"])
    print("Unidades de tópicos:", resultado["usage"]["topicPolicyUnits"])


if __name__ == "__main__":
    main()
