import importlib.util
import unittest
from pathlib import Path

from assistente import calcular_metricas, carregar_documentos, criar_chunks


class ComparacaoBM25Test(unittest.TestCase):
    @unittest.skipUnless(importlib.util.find_spec("rank_bm25"), "Stretch BM25 não instalado")
    def test_compara_dez_perguntas_sem_incluir_documento_revogado(self):
        from comparar_bm25 import (
            avaliar_comparacao,
            buscar_bm25,
            criar_indice_bm25,
            gerar_evidencia_stretch,
        )

        raiz = Path(__file__).resolve().parents[1]
        if not (raiz / "metadados.csv").exists():
            self.skipTest("Insumos locais não disponíveis")

        base, bm25 = avaliar_comparacao(raiz)
        self.assertEqual(len(base), 10)
        self.assertEqual(len(bm25), 10)
        for avaliacoes in (base, bm25):
            metricas = calcular_metricas(avaliacoes)
            self.assertEqual(metricas["total_respondiveis"], 9)
            self.assertEqual(metricas["acertos_1"], 9)
            self.assertEqual(metricas["acertos_3"], 9)
            self.assertTrue(
                all("POL-004" not in top3 for top3 in avaliacoes["doc_ids_top3"])
            )

        chunks = criar_chunks(carregar_documentos(raiz))
        indice = criar_indice_bm25(chunks)
        acesso = buscar_bm25("Quando recebo meus acessos?", chunks, indice, k=1)
        self.assertEqual(acesso[0]["doc_id"], "FAQ-001")
        ferias_sem_acento = buscar_bm25("ferias?", chunks, indice, k=1)
        self.assertEqual(ferias_sem_acento[0]["doc_id"], "POL-002")
        self.assertEqual(base.loc[base["pergunta_id"] == "P10", "status"].iloc[0], "nao_encontrado")

        evidencia = gerar_evidencia_stretch(raiz)
        self.assertEqual(sum(linha.startswith("| P") for linha in evidencia.splitlines()), 10)
        self.assertIn("BM25 Hit@1: 9/9 = 1.00.", evidencia)
        self.assertIn("BM25 Hit@3: 9/9 = 1.00.", evidencia)
        self.assertIn("TF-IDF Hit@1: 9/9 = 1.00.", evidencia)
        self.assertIn("TF-IDF Hit@3: 9/9 = 1.00.", evidencia)
        self.assertIn("top-1 TF-IDF FAQ-001; top-1 BM25 FAQ-001", evidencia)


if __name__ == "__main__":
    unittest.main()
