import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd
import pyarrow.parquet as pq


VALIDADOR = Path(__file__).resolve().parents[1] / "src/p3/validar.py"


def ler_arquivo(caminho):
    # Lê só as colunas gravadas, sem acrescentar o status da pasta.
    return pq.ParquetFile(caminho).read().to_pandas()


class TesteQualidade(unittest.TestCase):
    def setUp(self):
        pasta = TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.raw = Path(pasta.name) / "raw"
        self.trusted = Path(pasta.name) / "trusted"
        (self.raw / "corpus").mkdir(parents=True)
        self.documentos = self.trusted / "documentos/documentos.parquet"
        self.documentos.parent.mkdir(parents=True)
        self.vigentes = self.trusted / "chunks/status=vigente/chunks.parquet"
        self.revogadas = self.trusted / "chunks/status=revogada/chunks.parquet"

        linhas = [
            ["A", "Férias", "RH", "2026-01-01", "2.0", "vigente", "a.md"],
            ["B", "Folgas", "RH", "2024-01-01", "1.0", "revogada", "b.md"],
        ]
        colunas = ["doc_id", "titulo", "area_responsavel", "vigencia_inicio",
                   "versao", "status", "arquivo"]
        self.docs = pd.DataFrame(linhas, columns=colunas)
        self.salvar_documentos(self.docs)
        for linha, destino in zip(linhas, (self.vigentes, self.revogadas)):
            destino.parent.mkdir(parents=True)
            texto = f"Regra de {linha[1]}."
            (self.raw / "corpus" / linha[-1]).write_text(
                f"# {linha[1]}\n## Objetivo\n{texto}\n", encoding="utf-8"
            )
            pd.DataFrame([{"doc_id": linha[0], "secao": "Objetivo", "texto": texto}]).to_parquet(
                destino, index=False
            )

    def salvar_documentos(self, docs):
        docs.to_csv(self.raw / "metadados.csv", index=False)
        docs.to_parquet(self.documentos, index=False)

    def validar(self, codigo):
        resultado = subprocess.run(
            [sys.executable, str(VALIDADOR), "--raw", str(self.raw), "--trusted",
             str(self.trusted), "--documentos", "2", "--secoes", "2"],
            capture_output=True, text=True,
        )
        self.assertEqual(resultado.returncode, codigo, resultado.stdout + resultado.stderr)
        return resultado.stdout + resultado.stderr

    def test_duplicata_e_correcao(self):
        dados = ler_arquivo(self.vigentes)
        duplicado = pd.concat([dados, dados], ignore_index=True)
        duplicado.to_parquet(self.vigentes, index=False)
        self.assertIn("chaves repetidas: 1", self.validar(1))
        duplicado.drop_duplicates().to_parquet(self.vigentes, index=False)
        self.assertIn("sem divergências", self.validar(0))

    def test_ausencia_nas_duas_zonas(self):
        self.salvar_documentos(self.docs.iloc[:1])
        ler_arquivo(self.revogadas).iloc[:0].to_parquet(self.revogadas, index=False)
        self.assertIn("Esperado 2, obtido 1", self.validar(1))

    def test_divergencia_com_mesma_contagem(self):
        dados = ler_arquivo(self.vigentes)
        dados.loc[0, "texto"] = "Outro texto."
        dados.to_parquet(self.vigentes, index=False)
        self.assertIn("seções divergentes", self.validar(1))

    def test_coluna_com_tipo_incorreto(self):
        self.docs.assign(versao=[2, 1]).to_parquet(self.documentos, index=False)
        self.assertIn("esperado texto", self.validar(1))

    def test_nulo_e_campo_em_branco(self):
        self.docs.assign(titulo=[None, "   "]).to_parquet(self.documentos, index=False)
        self.assertIn("nulos: 1 | vazios: 1", self.validar(1))
