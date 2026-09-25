import tempfile
import unittest
from pathlib import Path


class LeituraDoCorpusTest(unittest.TestCase):
    def test_carrega_o_texto_de_cada_arquivo_indicado_no_csv(self):
        with tempfile.TemporaryDirectory() as pasta_temporaria:
            raiz = Path(pasta_temporaria)
            corpus = raiz / "corpus"
            corpus.mkdir()

            (corpus / "POL-001.md").write_text(
                "# Política de férias\nEmpresa: Exemplo\n\n## Prazo\nPeça com 30 dias.\n",
                encoding="utf-8",
            )
            (corpus / "POL-002.md").write_text(
                "# Trabalho remoto\nEmpresa: Exemplo\n\n## Regra\nAté 3 dias.\n",
                encoding="utf-8",
            )
            (raiz / "metadados.csv").write_text(
                "doc_id,titulo,status,arquivo\n"
                "POL-001,Política de férias,vigente,POL-001.md\n"
                "POL-002,Trabalho remoto,revogada,POL-002.md\n",
                encoding="utf-8",
            )

            try:
                from assistente import carregar_documentos
            except ImportError as erro:
                self.fail(f"carregar_documentos ainda não existe: {erro}")

            documentos = carregar_documentos(raiz)

            self.assertEqual(len(documentos), 2)
            self.assertEqual(
                documentos["status"].tolist(), ["vigente", "revogada"]
            )
            self.assertIn("Peça com 30 dias.", documentos.loc[0, "texto"])
            self.assertIn("Até 3 dias.", documentos.loc[1, "texto"])


if __name__ == "__main__":
    unittest.main()
