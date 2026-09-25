import tempfile
import unittest
from pathlib import Path

import pandas as pd

from assistente import (
    carregar_documentos,
    criar_chunks,
    gerar_evidencia_p0,
    gerar_evidencia_p1,
    resumir_documentos,
)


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


class EvidenciaDaParteZeroTest(unittest.TestCase):
    def test_resumo_conta_palavras_sem_contar_marcadores_markdown(self):
        documentos = pd.DataFrame(
            [
                {
                    "doc_id": "POL-001",
                    "status": "vigente",
                    "texto": "# Título\nOlá, mundo!",
                },
                {
                    "doc_id": "POL-002",
                    "status": "revogada",
                    "texto": "## Regra\nDois dias.",
                },
            ]
        )

        resumo = resumir_documentos(documentos)

        self.assertEqual(
            resumo.to_dict("records"),
            [
                {"doc_id": "POL-001", "status": "vigente", "numero_palavras": 3},
                {"doc_id": "POL-002", "status": "revogada", "numero_palavras": 3},
            ],
        )

    def test_evidencia_lista_todos_os_documentos_com_status_e_palavras(self):
        documentos = pd.DataFrame(
            [
                {"doc_id": "POL-001", "status": "vigente", "texto": "Uma regra."},
                {"doc_id": "POL-002", "status": "revogada", "texto": "Outra regra."},
            ]
        )

        evidencia = gerar_evidencia_p0(documentos)

        self.assertIn("Documentos: 2. Vigentes: 1. Revogados: 1.", evidencia)
        self.assertIn("| doc_id | status | número de palavras |", evidencia)
        self.assertIn("| POL-001 | vigente | 2 |", evidencia)
        self.assertIn("| POL-002 | revogada | 2 |", evidencia)


class ChunkingPorSecaoTest(unittest.TestCase):
    def test_divide_secoes_sem_incluir_cabecalho_e_preserva_metadados(self):
        documentos = pd.DataFrame(
            [
                {
                    "doc_id": "POL-001",
                    "titulo": "Política nova",
                    "status": "vigente",
                    "texto": "# Política nova\nEmpresa: Exemplo\n\n"
                    "## Primeira\nTexto um.\n\n## Segunda\nTexto dois.\n",
                },
                {
                    "doc_id": "POL-002",
                    "titulo": "Política antiga",
                    "status": "revogada",
                    "texto": "# Política antiga\nEmpresa: Exemplo\n"
                    "## Regra\nTexto antigo.\n",
                },
            ]
        )

        chunks = criar_chunks(documentos)

        self.assertEqual(
            chunks.to_dict("records"),
            [
                {
                    "doc_id": "POL-001",
                    "titulo": "Política nova",
                    "secao": "Primeira",
                    "status": "vigente",
                    "texto": "Texto um.",
                },
                {
                    "doc_id": "POL-001",
                    "titulo": "Política nova",
                    "secao": "Segunda",
                    "status": "vigente",
                    "texto": "Texto dois.",
                },
                {
                    "doc_id": "POL-002",
                    "titulo": "Política antiga",
                    "secao": "Regra",
                    "status": "revogada",
                    "texto": "Texto antigo.",
                },
            ],
        )

    def test_evidencia_mostra_total_por_documento_e_chunk_completo(self):
        chunks = pd.DataFrame(
            [
                {
                    "doc_id": "POL-001",
                    "titulo": "Política nova",
                    "secao": "Primeira",
                    "status": "vigente",
                    "texto": "Texto de teste.",
                },
                {
                    "doc_id": "POL-001",
                    "titulo": "Política nova",
                    "secao": "Segunda",
                    "status": "vigente",
                    "texto": "Outra regra.",
                },
                {
                    "doc_id": "POL-002",
                    "titulo": "Política antiga",
                    "secao": "Regra",
                    "status": "revogada",
                    "texto": "Texto antigo.",
                },
            ]
        )

        evidencia = gerar_evidencia_p1(chunks)

        self.assertIn("Total de chunks: 3.", evidencia)
        self.assertIn("| POL-001 | 2 |", evidencia)
        self.assertIn("| POL-002 | 1 |", evidencia)
        self.assertIn("doc_id: POL-001", evidencia)
        self.assertIn("titulo: Política nova", evidencia)
        self.assertIn("secao: Primeira", evidencia)
        self.assertIn("status: vigente", evidencia)
        self.assertIn("texto:\nTexto de teste.", evidencia)
        self.assertIn("mínimo 2 e máximo 3 palavras", evidencia)

    def test_corpus_real_tem_um_chunk_por_secao(self):
        raiz = Path(__file__).resolve().parents[1]
        if not (raiz / "metadados.csv").exists():
            self.skipTest("Insumos locais não disponíveis")

        documentos = carregar_documentos(raiz)
        chunks = criar_chunks(documentos)

        self.assertEqual(len(chunks), 46)
        self.assertEqual((chunks["status"] == "revogada").sum(), 3)
        self.assertTrue(chunks["texto"].str.contains("Empresa:").eq(False).all())
        for doc in documentos.itertuples(index=False):
            secoes = sum(linha.startswith("## ") for linha in doc.texto.splitlines())
            encontrados = (chunks["doc_id"] == doc.doc_id).sum()
            self.assertEqual(encontrados, secoes)


if __name__ == "__main__":
    unittest.main()
