import json
import unittest
from io import BytesIO
from unittest.mock import Mock, patch

import pyarrow.parquet as pq
from botocore.exceptions import ClientError


# As duas Lambdas criam o cliente na importação, antes do primeiro evento.
with patch("boto3.client"):
    from fase2.src.p1 import lambda_function as ingestao
    from fase2.src.p2 import lambda_function as transformacao


class TesteCarga(unittest.TestCase):
    def test_reenvio_preserva_o_primeiro_registro(self):
        evento = {
            "eventName": "ObjectCreated:Put",
            "eventTime": "2026-12-01T10:00:00Z",
            "s3": {
                "bucket": {"name": "exemplo"},
                "object": {"key": "raw/metadados.csv", "size": 48, "eTag": "abc"},
            },
        }
        s3 = Mock()
        duplicado = ClientError({
            "Error": {"Code": "PreconditionFailed"},
            "ResponseMetadata": {"HTTPStatusCode": 412},
        }, "PutObject")
        s3.put_object.side_effect = [{}, duplicado]
        with patch.object(ingestao, "s3", s3):
            primeira = ingestao.lambda_handler({"Records": [evento]}, None)
            evento["eventTime"] = "2026-12-01T11:00:00Z"
            segunda = ingestao.lambda_handler({"Records": [evento]}, None)

        self.assertEqual(primeira, {"registrado": 1, "duplicado": 0})
        self.assertEqual(segunda, {"registrado": 0, "duplicado": 1})
        gravacao, reenvio = s3.put_object.call_args_list
        self.assertEqual(gravacao.kwargs["Key"], "trusted/controle_ingestao/metadados.csv.abc.json")
        self.assertEqual(reenvio.kwargs["Key"], gravacao.kwargs["Key"])
        for chamada in (gravacao, reenvio):
            self.assertEqual(chamada.kwargs["IfNoneMatch"], "*")
        self.assertEqual(json.loads(gravacao.kwargs["Body"])["data_hora"], "2026-12-01T10:00:00Z")

    def test_particao_vem_do_csv_mesmo_quando_o_nome_sugere_o_contrario(self):
        arquivos = {
            "raw/metadados.csv": (
                "doc_id,titulo,area_responsavel,vigencia_inicio,versao,status,arquivo\n"
                "A,Férias,RH,2026-01-01,2,vigente,ferias_REVOGADA.md\n"
                "B,Férias,RH,2024-01-01,1,revogada,antiga.md\n"
            ),
            "raw/corpus/ferias_REVOGADA.md": "# Férias\n## Prazo\n30 dias.\n## Canal\nPortal.",
            "raw/corpus/antiga.md": "## Prazo\n12 dias.",
        }
        s3 = Mock()
        s3.get_object.side_effect = lambda Bucket, Key: {"Body": BytesIO(arquivos[Key].encode())}
        with patch.object(transformacao, "s3", s3):
            resumo = transformacao.lambda_handler({"bucket": "exemplo"}, None)

        self.assertEqual(resumo["chunks_por_status"], {"vigente": 2, "revogada": 1})
        self.assertEqual(s3.put_object.call_count, 3)
        tabelas = {}
        for chamada in s3.put_object.call_args_list:
            tabelas[chamada.kwargs["Key"]] = pq.ParquetFile(BytesIO(chamada.kwargs["Body"])).read()
        documentos = tabelas["trusted/documentos/documentos.parquet"]
        self.assertEqual(documentos.shape, (2, 7))
        vigentes = tabelas["trusted/chunks/status=vigente/chunks.parquet"]
        revogadas = tabelas["trusted/chunks/status=revogada/chunks.parquet"]
        self.assertEqual(vigentes.to_pylist(), [
            {"doc_id": "A", "secao": "Prazo", "texto": "30 dias."},
            {"doc_id": "A", "secao": "Canal", "texto": "Portal."},
        ])
        self.assertEqual(revogadas.to_pylist(), [
            {"doc_id": "B", "secao": "Prazo", "texto": "12 dias."},
        ])
