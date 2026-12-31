import json
import unittest
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock

import assistente
from fase2.src.p4 import assistente_aws as aws


class TesteAssistenteAWS(unittest.TestCase):
    def setUp(self):
        temporario = TemporaryDirectory()
        self.addCleanup(temporario.cleanup)
        self.addCleanup(assistente.preparar_dados.cache_clear)
        self.raiz = Path(temporario.name)
        arquivos = {
            "raw/metadados.csv": (
                "doc_id,titulo,status,arquivo\n"
                "A,Férias,vigente,atual.md\n"
                "B,Férias,revogada,antiga.md\n"
            ),
            "raw/corpus/atual.md": "## Férias\nSolicite férias com 30 dias de antecedência.",
            "raw/corpus/antiga.md": "## Férias\nSolicite férias com 12 dias de antecedência.",
        }
        s3 = Mock()
        s3.get_object.side_effect = lambda Bucket, Key: {"Body": BytesIO(arquivos[Key].encode())}
        self.assertEqual(aws.baixar_corpus(s3, "exemplo", self.raiz), (2, 2))
        self.assertEqual(s3.get_object.call_count, 3)
        self.modelo = Mock()
        self.modelo.converse.return_value = {
            "stopReason": "end_turn",
            "usage": {"inputTokens": 100, "outputTokens": 12},
            "output": {"message": {"content": [{"text": "Solicite com\n30 dias de antecedência."}]}},
        }

    def test_modelo_recebe_so_pergunta_e_trecho_vigente(self):
        pergunta = "Solicite férias com 30 dias de antecedência."
        referencia = assistente.responder(pergunta, raiz=self.raiz)
        resposta, uso = aws.responder(pergunta, self.raiz, self.modelo)
        self.modelo.converse.assert_called_once()
        argumentos = self.modelo.converse.call_args.kwargs
        dados = json.loads(argumentos["messages"][0]["content"][0]["text"])
        self.assertEqual(dados, {"pergunta": pergunta, "trecho": referencia["resposta"]})
        self.assertNotIn("12 dias", dados["trecho"])
        self.assertEqual(uso, {"entrada": 100, "saida": 12, "chamadas": 1})
        referencia["resposta"] = "Solicite com 30 dias de antecedência."
        self.assertEqual(resposta, referencia)
        self.assertEqual(len(assistente.formatar_resposta(resposta).splitlines()), 5)

    def test_pergunta_sem_base_nao_chama_modelo(self):
        resposta, uso = aws.responder("Estacionamento?", self.raiz, self.modelo)
        self.modelo.converse.assert_not_called()
        self.assertEqual(uso["chamadas"], 0)
        self.assertEqual(resposta["status"], "nao_encontrado")
        self.assertEqual(resposta["fonte"], "nenhuma")
        self.assertEqual(resposta["resposta"], assistente.RESPOSTA_NAO_ENCONTRADA)

    def test_modelo_sem_resposta_preserva_score_e_contabiliza_a_chamada(self):
        pergunta = "Solicite férias com 30 dias de antecedência."
        referencia = assistente.responder(pergunta, raiz=self.raiz)
        self.modelo.converse.return_value["output"]["message"]["content"] = [
            {"text": "SEM_RESPOSTA."}
        ]
        resposta, uso = aws.responder(pergunta, self.raiz, self.modelo)
        self.assertEqual(resposta, assistente.resposta_nao_encontrada(pergunta, referencia["score"]))
        self.assertEqual(uso, {"entrada": 100, "saida": 12, "chamadas": 1})

    def test_resposta_interrompida_nao_e_publicada(self):
        self.modelo.converse.return_value["stopReason"] = "max_tokens"
        with self.assertRaisesRegex(RuntimeError, "max_tokens"):
            aws.responder("Solicite férias com 30 dias de antecedência.", self.raiz, self.modelo)
