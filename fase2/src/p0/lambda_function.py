import boto3
from botocore.exceptions import ClientError

s3 = boto3.client("s3")


def lambda_handler(event, context):
    bucket = event["bucket"]
    try:
        s3.get_bucket_versioning(Bucket=bucket)
    except ClientError as erro:
        codigo = erro.response["Error"]["Code"]
        status = erro.response["ResponseMetadata"]["HTTPStatusCode"]
        if codigo != "AccessDenied" or status != 403:
            raise
        print(f"{context.aws_request_id} s3:GetBucketVersioning {bucket} {codigo} HTTP {status}")
        return {"codigo": codigo, "http": status}

    raise RuntimeError("A consulta ao versionamento foi permitida.")
