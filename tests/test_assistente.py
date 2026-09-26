import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

import pandas as pd

from assistente import (
    LIMIAR_SIMILARIDADE,
    RESPOSTA_NAO_ENCONTRADA,
    avaliar_perguntas,
    buscar,
    calcular_metricas,
    carregar_documentos,
    criar_chunks,
    criar_indice,
    gerar_evidencia_p0,
    gerar_evidencia_p1,
    gerar_evidencia_p2,
    gerar_evidencia_p3,
    gerar_evidencia_p4,
    gerar_evidencia_p5,
    main,
    responder,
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


class InsumosInconsistentesTest(unittest.TestCase):
    def test_registra_divergencia_e_continua_gerando_saidas(self):
        with tempfile.TemporaryDirectory() as pasta_temporaria:
            raiz = Path(pasta_temporaria)
            corpus = raiz / "corpus"
            corpus.mkdir()
            (corpus / "POL-001.md").write_text(
                "# Política atual\n## Regra\nTexto vigente.\n", encoding="utf-8"
            )
            (corpus / "POL-002.md").write_text(
                "# Política antiga\n## Regra\nTexto revogado.\n", encoding="utf-8"
            )
            (raiz / "metadados.csv").write_text(
                "doc_id,titulo,status,arquivo\n"
                "POL-001,Política atual,vigente,POL-001.md\n"
                "POL-002,Política antiga,revogada,POL-002.md\n",
                encoding="utf-8",
            )

            main(raiz)

            saida = (raiz / "saidas.md").read_text(encoding="utf-8")
            self.assertIn("Documentos: 2. Vigentes: 1. Revogados: 1.", saida)
            self.assertIn("Inconsistência nos insumos", saida)
            self.assertIn("| POL-002 | revogada |", saida)
            self.assertIn("Total de chunks: 2.", saida)
            self.assertIn("Forma da matriz: (2,", saida)
            self.assertIn("perguntas_gabarito.csv ausente", saida)

    def test_registra_markdown_ausente_e_continua_com_documento_legivel(self):
        with tempfile.TemporaryDirectory() as pasta_temporaria:
            raiz = Path(pasta_temporaria)
            corpus = raiz / "corpus"
            corpus.mkdir()
            (corpus / "POL-001.md").write_text(
                "# Política atual\n## Regra\nTexto vigente.\n", encoding="utf-8"
            )
            (raiz / "metadados.csv").write_text(
                "doc_id,titulo,status,arquivo\n"
                "POL-001,Política atual,vigente,POL-001.md\n"
                "POL-002,Política antiga,revogada,POL-002.md\n",
                encoding="utf-8",
            )

            main(raiz)

            saida = (raiz / "saidas.md").read_text(encoding="utf-8")
            self.assertIn("Documentos: 1. Vigentes: 1. Revogados: 0.", saida)
            self.assertIn("arquivo Markdown ausente para POL-002: POL-002.md.", saida)
            self.assertIn("| POL-001 | vigente |", saida)
            self.assertNotIn("| POL-002 | revogada |", saida)
            self.assertIn("Total de chunks: 1.", saida)
            self.assertIn("Forma da matriz: (1,", saida)

    def test_registra_markdown_com_codificacao_invalida_e_continua(self):
        with tempfile.TemporaryDirectory() as pasta_temporaria:
            raiz = Path(pasta_temporaria)
            corpus = raiz / "corpus"
            corpus.mkdir()
            (corpus / "politica.md").write_text(
                "# Política atual\n## Regra\nTexto vigente.\n", encoding="utf-8"
            )
            (corpus / "ilegivel.md").write_bytes(b"\xff")
            (raiz / "metadados.csv").write_text(
                "doc_id,titulo,status,arquivo\n"
                "POL-001,Política atual,vigente,politica.md\n"
                "POL-002,Política antiga,revogada,ilegivel.md\n",
                encoding="utf-8",
            )

            main(raiz)

            saida = (raiz / "saidas.md").read_text(encoding="utf-8")
            self.assertIn("Markdown ilegível para POL-002: ilegivel.md", saida)
            self.assertIn("| POL-001 | vigente |", saida)
            self.assertIn("Total de chunks: 1.", saida)
            self.assertIn("Forma da matriz: (1,", saida)

    def test_registra_csv_de_metadados_sem_colunas_obrigatorias(self):
        with tempfile.TemporaryDirectory() as pasta_temporaria:
            raiz = Path(pasta_temporaria)
            (raiz / "metadados.csv").write_text(
                "doc_id,status\nPOL-001,vigente\n", encoding="utf-8"
            )

            main(raiz)

            saida = (raiz / "saidas.md").read_text(encoding="utf-8")
            self.assertIn("metadados.csv sem colunas obrigatórias", saida)
            self.assertIn("arquivo", saida)
            self.assertIn("titulo", saida)
            self.assertNotIn("# Parte 1", saida)

    def test_registra_quando_nenhum_markdown_pode_ser_lido(self):
        with tempfile.TemporaryDirectory() as pasta_temporaria:
            raiz = Path(pasta_temporaria)
            (raiz / "corpus").mkdir()
            (raiz / "metadados.csv").write_text(
                "doc_id,titulo,status,arquivo\n"
                "POL-001,Política atual,vigente,ausente.md\n",
                encoding="utf-8",
            )

            main(raiz)

            saida = (raiz / "saidas.md").read_text(encoding="utf-8")
            self.assertIn("nenhum Markdown legível", saida)
            self.assertIn("POL-001", saida)
            self.assertIn("ausente.md", saida)
            self.assertNotIn("# Parte 1", saida)


    def test_csv_de_perguntas_invalido_preserva_partes_anteriores(self):
        with tempfile.TemporaryDirectory() as pasta_temporaria:
            raiz = Path(pasta_temporaria)
            corpus = raiz / "corpus"
            corpus.mkdir()
            (corpus / "politica.md").write_text(
                "# Política atual\n## Regra\nTexto vigente.\n", encoding="utf-8"
            )
            (raiz / "metadados.csv").write_text(
                "doc_id,titulo,status,arquivo\n"
                "POL-001,Política atual,vigente,politica.md\n",
                encoding="utf-8",
            )
            (raiz / "perguntas_gabarito.csv").write_text(
                "pergunta_id,pergunta\nP01,Qual é a regra?\n", encoding="utf-8"
            )

            main(raiz)

            saida = (raiz / "saidas.md").read_text(encoding="utf-8")
            self.assertIn("# Parte 0", saida)
            self.assertIn("# Parte 1", saida)
            self.assertIn("# Parte 2", saida)
            self.assertIn("P01: Qual é a regra?", saida)
            self.assertEqual(saida.count("perguntas_gabarito.csv sem colunas obrigatórias"), 2)
            self.assertIn("doc_esperado", saida)
            self.assertNotIn("Hit@1:", saida)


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


class IndexacaoTfIdfTest(unittest.TestCase):
    def test_vetoriza_todos_os_chunks_com_minusculas_e_sem_acentos(self):
        chunks = pd.DataFrame(
            {
                "status": ["vigente", "revogada", "vigente"],
                "secao": ["Ausência", "Regra", "Objetivo"],
                "texto": ["Não há férias.", "Política revogada.", "Trabalho remoto."],
            }
        )

        vetorizador, matriz = criar_indice(chunks)

        self.assertEqual(matriz.shape[0], 3)
        self.assertEqual(matriz.shape[1], len(vetorizador.vocabulary_))
        self.assertIn("nao", vetorizador.vocabulary_)
        self.assertIn("ferias", vetorizador.vocabulary_)
        self.assertIn("ausencia", vetorizador.vocabulary_)
        self.assertNotIn("Não", vetorizador.vocabulary_)
        self.assertGreater(matriz[1].nnz, 0)

    def test_evidencia_informa_forma_vocabulario_e_preprocessamento(self):
        chunks = pd.DataFrame(
            {
                "secao": ["Direito", "Regra"],
                "texto": ["Férias anuais.", "Trabalho remoto."],
            }
        )
        _, matriz = criar_indice(chunks)

        evidencia = gerar_evidencia_p2(matriz)

        self.assertIn(f"Forma da matriz: {matriz.shape}.", evidencia)
        self.assertIn(
            f"Tamanho do vocabulário: {matriz.shape[1]}.", evidencia
        )
        self.assertIn("minúsculas", evidencia)
        self.assertIn("removi acentos", evidencia)
        self.assertIn("mantive stopwords", evidencia)
        self.assertIn("nome da seção e texto do chunk", evidencia)

    def test_corpus_real_indexa_todas_as_secoes(self):
        raiz = Path(__file__).resolve().parents[1]
        if not (raiz / "metadados.csv").exists():
            self.skipTest("Insumos locais não disponíveis")

        chunks = criar_chunks(carregar_documentos(raiz))
        vetorizador, matriz = criar_indice(chunks)

        self.assertEqual(matriz.shape[0], 46)
        self.assertEqual(matriz.shape[1], len(vetorizador.vocabulary_))
        self.assertGreater(matriz.shape[1], 0)
        indice_revogado = chunks.index[chunks["status"] == "revogada"][0]
        self.assertGreater(matriz[indice_revogado].nnz, 0)


class RecuperacaoTopKTest(unittest.TestCase):
    def test_busca_respeita_status_do_csv_e_limite_k(self):
        with tempfile.TemporaryDirectory() as pasta_temporaria:
            raiz = Path(pasta_temporaria)
            corpus = raiz / "corpus"
            corpus.mkdir()
            (corpus / "antiga.md").write_text(
                "# Antiga\n## Regra\nTrabalho remoto trabalho remoto.\n",
                encoding="utf-8",
            )
            (corpus / "POL-010_REVOGADA.md").write_text(
                "# Atual\n## Regra\nTrabalho remoto permitido.\n",
                encoding="utf-8",
            )
            (corpus / "faq.md").write_text(
                "# FAQ\n## Dúvida\nO trabalho remoto depende de aprovação.\n",
                encoding="utf-8",
            )
            (raiz / "metadados.csv").write_text(
                "doc_id,titulo,status,arquivo\n"
                "POL-004,Antiga,revogada,antiga.md\n"
                "POL-010,Atual,vigente,POL-010_REVOGADA.md\n"
                "FAQ-001,FAQ,vigente,faq.md\n",
                encoding="utf-8",
            )

            resultados = buscar("trabalho remoto", k=3, raiz=raiz)
            primeiro = buscar("trabalho remoto", k=1, raiz=raiz)

            self.assertEqual(len(resultados), 2)
            self.assertEqual({r["doc_id"] for r in resultados}, {"POL-010", "FAQ-001"})
            self.assertTrue(all(r["status"] == "vigente" for r in resultados))
            self.assertGreaterEqual(resultados[0]["score"], resultados[1]["score"])
            self.assertEqual(primeiro, resultados[:1])

    def test_corpus_real_registra_tres_resultados_e_exclui_pol004(self):
        raiz = Path(__file__).resolve().parents[1]
        if not (raiz / "perguntas_gabarito.csv").exists():
            self.skipTest("Insumos locais não disponíveis")

        perguntas = pd.read_csv(raiz / "perguntas_gabarito.csv")
        for pergunta_id in ("P01", "P02", "P10"):
            pergunta = perguntas.loc[
                perguntas["pergunta_id"] == pergunta_id, "pergunta"
            ].iloc[0]
            resultados = buscar(pergunta, raiz=raiz)
            self.assertEqual(len(resultados), 3)
            self.assertTrue(all(r["status"] == "vigente" for r in resultados))
            self.assertTrue(all(r["doc_id"] != "POL-004" for r in resultados))
            self.assertEqual(
                [r["score"] for r in resultados],
                sorted((r["score"] for r in resultados), reverse=True),
            )
            if pergunta_id == "P02":
                self.assertEqual(resultados[0]["doc_id"], "POL-005")

        evidencia = gerar_evidencia_p3(raiz)
        self.assertEqual(evidencia.count("doc_id:"), 9)
        self.assertNotIn("POL-004", evidencia)
        for linha in evidencia.splitlines():
            if "doc_id:" in linha:
                self.assertRegex(linha, r"score: \d+\.\d{2}$")


class RespostaExtrativaTest(unittest.TestCase):
    def setUp(self):
        self.raiz = Path(__file__).resolve().parents[1]

    def pergunta_real(self, pergunta_id):
        caminho = self.raiz / "perguntas_gabarito.csv"
        if not caminho.exists():
            self.skipTest("Insumos locais não disponíveis")
        perguntas = pd.read_csv(caminho)
        return perguntas.loc[
            perguntas["pergunta_id"] == pergunta_id, "pergunta"
        ].iloc[0]

    def test_p02_copia_chunk_vigente_e_cita_fonte(self):
        pergunta = self.pergunta_real("P02")
        melhor = buscar(pergunta, k=1, raiz=self.raiz)[0]

        resposta = responder(pergunta, raiz=self.raiz)

        self.assertEqual(resposta["status"], "encontrado")
        self.assertEqual(resposta["resposta"], melhor["texto"])
        self.assertEqual(resposta["score"], melhor["score"])
        self.assertEqual(
            resposta["fonte"],
            "POL-005 | Política de Trabalho Híbrido (versão 2) "
            "| Seção: Regra de trabalho remoto",
        )
        self.assertNotIn("POL-004", str(resposta))

    def test_pergunta_igual_a_secao_da_faq_recupera_resposta_de_onboarding(self):
        pergunta = "Quando recebo meus acessos?"
        if not (self.raiz / "metadados.csv").exists():
            self.skipTest("Insumos locais não disponíveis")

        resposta = responder(pergunta, raiz=self.raiz)

        self.assertEqual(resposta["status"], "encontrado")
        self.assertEqual(
            resposta["resposta"],
            "Em até 2 dias úteis após a admissão. Veja a POL-001.",
        )
        self.assertIn("FAQ-001", resposta["fonte"])
        self.assertIn("Política de origem: POL-001", resposta["fonte"])

    def test_p10_se_abstem_e_mantem_score(self):
        pergunta = self.pergunta_real("P10")
        score_busca = buscar(pergunta, k=1, raiz=self.raiz)[0]["score"]

        resposta = responder(pergunta, raiz=self.raiz)

        self.assertEqual(resposta["status"], "nao_encontrado")
        self.assertEqual(resposta["resposta"], RESPOSTA_NAO_ENCONTRADA)
        self.assertEqual(resposta["fonte"], "nenhuma")
        self.assertEqual(resposta["score"], score_busca)

    def test_limiar_usa_comparacao_estrita(self):
        chunk = {
            "doc_id": "POL-TESTE",
            "titulo": "Política atual",
            "secao": "Regra",
            "status": "vigente",
            "texto": "Texto integral da regra.",
            "score": LIMIAR_SIMILARIDADE,
        }
        with patch("assistente.buscar", return_value=[chunk]), patch(
            "assistente.sem_suporte_lexical", return_value=False
        ), patch("assistente.preparar_dados", return_value=(None, None, None, None)):
            no_limiar = responder("Pergunta")
        self.assertEqual(no_limiar["status"], "encontrado")
        self.assertEqual(no_limiar["resposta"], chunk["texto"])

        chunk["score"] = LIMIAR_SIMILARIDADE - 0.001
        with patch("assistente.buscar", return_value=[chunk]):
            abaixo = responder("Pergunta")
        self.assertEqual(abaixo["status"], "nao_encontrado")
        self.assertEqual(abaixo["fonte"], "nenhuma")

        with patch("assistente.buscar", return_value=[]):
            sem_resultados = responder("Pergunta")
        self.assertEqual(sem_resultados["status"], "nao_encontrado")
        self.assertEqual(sem_resultados["score"], 0.0)

    def test_faq_cita_origem_vigente_e_recusa_origem_revogada(self):
        if not (self.raiz / "metadados.csv").exists():
            self.skipTest("Insumos locais não disponíveis")

        resposta = responder(
            "O buddy é indicado pelo gestor direto na primeira semana",
            raiz=self.raiz,
        )
        self.assertEqual(resposta["status"], "encontrado")
        self.assertIn("FAQ-001", resposta["fonte"])
        self.assertIn("Política de origem: POL-001", resposta["fonte"])

        faq_revogada = {
            "doc_id": "FAQ-001",
            "titulo": "Perguntas Frequentes",
            "secao": "Regra",
            "texto": "Regra antiga. Veja a POL-004.",
            "score": 0.9,
        }
        with patch("assistente.buscar", return_value=[faq_revogada]):
            recusada = responder("Regra antiga?", raiz=self.raiz)
        self.assertEqual(recusada["status"], "nao_encontrado")
        self.assertEqual(recusada["fonte"], "nenhuma")
        self.assertNotIn("POL-004", recusada["resposta"])

    def test_cli_imprime_apenas_os_cinco_campos(self):
        pergunta = self.pergunta_real("P10")
        processo = subprocess.run(
            [sys.executable, str(self.raiz / "assistente.py"), pergunta],
            cwd=self.raiz,
            capture_output=True,
            text=True,
            check=True,
        )
        linhas = processo.stdout.strip().splitlines()
        self.assertEqual(processo.stderr, "")
        self.assertEqual(
            [linha.split(":", 1)[0] for linha in linhas],
            ["PERGUNTA", "RESPOSTA", "FONTE", "SCORE", "STATUS"],
        )
        self.assertEqual(linhas[2], "FONTE: nenhuma")
        self.assertRegex(linhas[3], r"^SCORE: \d+\.\d{2}$")
        self.assertEqual(linhas[4], "STATUS: nao_encontrado")

    def test_consultas_sem_tema_no_corpus_nao_recebem_resposta(self):
        if not (self.raiz / "metadados.csv").exists():
            self.skipTest("Insumos locais não disponíveis")

        for pergunta in (
            "politica de estacionamento?",
            "qual o valor do estacionamento?",
            "Qual é a política de estacionamento da empresa?",
        ):
            with self.subTest(pergunta=pergunta):
                resposta = responder(pergunta, raiz=self.raiz)
                self.assertEqual(resposta["status"], "nao_encontrado")
                self.assertEqual(resposta["fonte"], "nenhuma")
                if pergunta == "qual o valor do estacionamento?":
                    self.assertGreater(resposta["score"], LIMIAR_SIMILARIDADE)

    def test_pergunta_sem_acentos_sobre_ferias_encontra_politica(self):
        if not (self.raiz / "metadados.csv").exists():
            self.skipTest("Insumos locais não disponíveis")

        resposta = responder("ferias?", raiz=self.raiz)
        self.assertEqual(resposta["status"], "encontrado")
        self.assertIn("POL-002", resposta["fonte"])
        informal = responder("quantos dia de antecedência para solicitar ferias?", raiz=self.raiz)
        self.assertEqual(informal["status"], "encontrado")
        self.assertIn("POL-002", informal["fonte"])

    def test_cli_interativo_aceita_varias_perguntas(self):
        if not (self.raiz / "metadados.csv").exists():
            self.skipTest("Insumos locais não disponíveis")

        processo = subprocess.run(
            [sys.executable, str(self.raiz / "assistente.py"), "--interativo"],
            cwd=self.raiz,
            input="Quando recebo meus acessos?\nQual é a política de estacionamento?\n\n",
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertEqual(processo.stderr, "")
        self.assertEqual(processo.stdout.count("PERGUNTA:"), 2)
        self.assertEqual(processo.stdout.count("RESPOSTA:"), 2)
        self.assertEqual(processo.stdout.count("FONTE:"), 2)
        self.assertEqual(processo.stdout.count("SCORE:"), 2)
        self.assertEqual(processo.stdout.count("STATUS:"), 2)
        self.assertIn("STATUS: encontrado", processo.stdout)
        self.assertIn("STATUS: nao_encontrado", processo.stdout)

    def test_evidencia_p4_registra_limiar_p02_e_p10(self):
        self.pergunta_real("P02")
        evidencia = gerar_evidencia_p4(self.raiz)

        self.assertIn("Threshold: 0.29.", evidencia)
        self.assertIn("P10 sem resposta (0.215)", evidencia)
        self.assertIn("menor score das perguntas respondíveis (0.301)", evidencia)
        self.assertIn("## P02", evidencia)
        self.assertIn("## P10", evidencia)
        self.assertEqual(evidencia.count("PERGUNTA:"), 2)
        self.assertIn("STATUS: encontrado", evidencia)
        self.assertIn("STATUS: nao_encontrado", evidencia)
        self.assertNotIn("POL-004", evidencia)


class AvaliacaoComGabaritoTest(unittest.TestCase):
    def setUp(self):
        self.raiz = Path(__file__).resolve().parents[1]

    def test_hit_k_usa_apenas_perguntas_respondiveis(self):
        avaliacoes = pd.DataFrame(
            [
                {
                    "doc_esperado": "POL-A",
                    "doc_retornado_1": "POL-A",
                    "doc_ids_top3": ["POL-A", "POL-B", "POL-C"],
                },
                {
                    "doc_esperado": "POL-B",
                    "doc_retornado_1": "POL-C",
                    "doc_ids_top3": ["POL-C", "POL-B", "POL-A"],
                },
                {
                    "doc_esperado": "nao_encontrado",
                    "doc_retornado_1": "POL-C",
                    "doc_ids_top3": ["POL-C", "POL-A", "POL-B"],
                },
            ]
        )

        metricas = calcular_metricas(avaliacoes)

        self.assertEqual(metricas["total_respondiveis"], 2)
        self.assertEqual(metricas["acertos_1"], 1)
        self.assertEqual(metricas["acertos_3"], 2)
        self.assertEqual(metricas["hit_1"], 0.5)
        self.assertEqual(metricas["hit_3"], 1.0)

    def test_avaliacao_real_percorre_gabarito_e_preserva_top3(self):
        caminho = self.raiz / "perguntas_gabarito.csv"
        if not caminho.exists():
            self.skipTest("Insumos locais não disponíveis")
        gabarito = pd.read_csv(caminho)

        avaliacoes = avaliar_perguntas(self.raiz)
        metricas = calcular_metricas(avaliacoes)

        self.assertEqual(len(avaliacoes), 10)
        self.assertEqual(
            avaliacoes["pergunta_id"].tolist(), gabarito["pergunta_id"].tolist()
        )
        self.assertEqual(
            avaliacoes["doc_esperado"].tolist(), gabarito["doc_esperado"].tolist()
        )
        for linha in avaliacoes.itertuples(index=False):
            self.assertEqual(len(linha.doc_ids_top3), 3)
            self.assertEqual(linha.doc_retornado_1, linha.doc_ids_top3[0])
            self.assertNotIn("POL-004", linha.doc_ids_top3)
        p10 = avaliacoes.loc[avaliacoes["pergunta_id"] == "P10"].iloc[0]
        self.assertEqual(p10["doc_esperado"], "nao_encontrado")
        self.assertEqual(p10["status"], "nao_encontrado")
        self.assertEqual(metricas["total_respondiveis"], 9)
        self.assertEqual(metricas["acertos_1"], 9)
        self.assertEqual(metricas["acertos_3"], 9)

    def test_evidencia_real_tem_tabela_metricas_e_analise_curta(self):
        if not (self.raiz / "perguntas_gabarito.csv").exists():
            self.skipTest("Insumos locais não disponíveis")

        evidencia = gerar_evidencia_p5(self.raiz)
        linhas_tabela = [
            linha for linha in evidencia.splitlines() if linha.startswith("| P")
        ]
        linhas_analise = [
            linha for linha in evidencia.splitlines() if re.match(r"^\d+\.", linha)
        ]

        self.assertEqual(len(linhas_tabela), 10)
        self.assertIn("Hit@1: 9/9 = 1.00.", evidencia)
        self.assertIn("Hit@3: 9/9 = 1.00.", evidencia)
        self.assertIn("P10: STATUS nao_encontrado; acerto.", evidencia)
        self.assertGreater(len(linhas_analise), 0)
        self.assertLessEqual(len(linhas_analise), 5)
        self.assertIn("P05 retornou POL-009", evidencia)
        self.assertIn(evidencia, (self.raiz / "saidas.md").read_text(encoding="utf-8"))

    def test_p10_com_status_errado_e_reportada_como_erro(self):
        avaliacoes = pd.DataFrame(
            [
                {
                    "pergunta_id": "P04",
                    "doc_esperado": "POL-006",
                    "doc_retornado_1": "POL-006",
                    "doc_ids_top3": ["POL-006"],
                    "score": 0.31,
                    "status": "encontrado",
                },
                {
                    "pergunta_id": "P10",
                    "doc_esperado": "nao_encontrado",
                    "doc_retornado_1": "POL-003",
                    "doc_ids_top3": ["POL-003"],
                    "score": 0.40,
                    "status": "encontrado",
                },
            ]
        )
        with tempfile.TemporaryDirectory() as pasta_temporaria:
            raiz = Path(pasta_temporaria)
            (raiz / "perguntas_gabarito.csv").write_text(
                "pergunta_id,pergunta,doc_esperado\n"
                "P04,Qual é o prazo?,POL-006\n"
                "P10,Qual é a regra?,nao_encontrado\n",
                encoding="utf-8",
            )
            with patch("assistente.avaliar_perguntas", return_value=avaliacoes):
                evidencia = gerar_evidencia_p5(raiz)

        self.assertIn(
            "| P10 | nao_encontrado | POL-003 | 0.40 | encontrado | não |",
            evidencia,
        )
        self.assertIn("P10: STATUS encontrado; erro.", evidencia)
        self.assertIn("Hit@1: 1/1 = 1.00.", evidencia)

    def test_evidencia_registra_gabarito_ausente(self):
        with tempfile.TemporaryDirectory() as pasta_temporaria:
            evidencia = gerar_evidencia_p5(Path(pasta_temporaria))

        self.assertIn("perguntas_gabarito.csv ausente", evidencia)


if __name__ == "__main__":
    unittest.main()
