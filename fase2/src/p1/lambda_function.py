import json
from urllib.parse import unquote_plus

import boto3
from botocore.exceptions import ClientError

s3 = boto3.client("s3")


def registrar_arquivo(metadados):
    caminho = metadados["arquivo"].removeprefix("raw/")
    controle = f"trusted/controle_ingestao/{caminho}.{metadados['etag']}.json"
    try:
        s3.put_object(
            Bucket=metadados["bucket"],
            Key=controle,
            Body=json.dumps(metadados, ensure_ascii=False).encode("utf-8"),
            ContentType="application/json",
            IfNoneMatch="*",
        )
    except ClientError as erro:
        codigo = erro.response["Error"]["Code"]
        http = erro.response["ResponseMetadata"]["HTTPStatusCode"]
        if codigo != "PreconditionFailed" or http != 412:
            raise
        return "duplicado"
    return "registrado"


def lambda_handler(event, context):
    if event.get("Event") == "s3:TestEvent":
        return {"status": "teste_s3"}

    resumo = {"registrado": 0, "duplicado": 0}
    for registro in event["Records"]:
        if not registro["eventName"].startswith("ObjectCreated:"):
            continue

        objeto = registro["s3"]["object"]
        chave = unquote_plus(objeto["key"])
        if not chave.startswith("raw/") or chave.endswith("/"):
            continue

        metadados = {
            "bucket": registro["s3"]["bucket"]["name"],
            "arquivo": chave,
            "tamanho_bytes": objeto["size"],
            "data_hora": registro["eventTime"],
            "etag": objeto["eTag"],
        }
        status = registrar_arquivo(metadados)
        resumo[status] += 1
        print(json.dumps({**metadados, "status": status}, ensure_ascii=False))

    return resumo
