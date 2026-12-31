import csv
import subprocess
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import BytesIO, StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

import assistente as base
from fase2.src.p4 import assistente_aws, consulta


RAIZ = Path(__file__).resolve().parents[2]


class TesteConfirmacao(unittest.TestCase):
    def setUp(self):
        pasta = TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.addCleanup(base.preparar_dados.cache_clear)
        self.raiz = Path(pasta.name)
        (self.raiz / "metadados.csv").write_text(
            "doc_id,titulo,status,arquivo\n"
            "A,Transporte,vigente,atual.md\n"
            "B,Viagens,revogada,anterior.md\n", encoding="utf-8"
        )
        corpus = self.raiz / "corpus"
        corpus.mkdir()
        (corpus / "atual.md").write_text(
            "## Transporte coletivo\nO passe mensal cobre duas viagens por dia. "
            "A solicitação deve ser registrada com antecedência no portal da empresa. "
            "O gestor aprova o pedido em cinco dias úteis.", encoding="utf-8"
        )
        (corpus / "anterior.md").write_text(
            "## Solicitar passe mensal\nO passe mensal cobre oito viagens.", encoding="utf-8"
        )
        self.pergunta = "Como solicitar o passe mensal?"
        self.modelo = Mock()
        self.modelo.converse.return_value = {
            "stopReason": "end_turn", "usage": {"inputTokens": 20, "outputTokens": 8},
            "output": {"message": {"content": [{"text": "Solicite no portal."}]}},
        }

    def executar_terminal(self, escolha):
        saida, avisos = StringIO(), StringIO()
        with redirect_stdout(saida), redirect_stderr(avisos), patch("sys.stdin", StringIO(escolha)):
            consulta.consultar(self.pergunta, self.raiz, self.modelo)
        self.assertIn("Transporte coletivo", avisos.getvalue())
        self.assertNotIn("oito viagens", saida.getvalue())
        return saida.getvalue().strip().splitlines()

    def test_sem_confirmacao_fica_a_recusa_sem_modelo(self):
        self.assertLess(base.buscar(self.pergunta, raiz=self.raiz)[0]["score"], 0.29)
        for escolha in ("n\n", "\n", ""):
            with self.subTest(escolha=escolha):
                linhas = self.executar_terminal(escolha)
                self.assertEqual(len(linhas), 5)
                self.assertEqual(linhas[-1], "STATUS: nao_encontrado")
                self.modelo.converse.assert_not_called()

    def test_nao_oferece_assunto_sem_o_preco_pedido(self):
        resposta, sugestao = consulta.orientar("Quanto custa o passe mensal?", self.raiz)
        self.assertEqual(resposta["status"], "nao_encontrado")
        self.assertIsNone(sugestao)

    def test_responde_quando_a_politica_informa_o_detalhe(self):
        (self.raiz / "corpus/atual.md").write_text(
            "## Cadeira ergonômica\nA cor da cadeira ergonômica é preta.\n"
            "## Vale-refeição\nO vale-refeição vence em 30 dias.\n"
            "## Plano de saúde\nO plano de saúde termina no desligamento.",
            encoding="utf-8",
        )
        for pergunta, fato in (
            ("Qual a cor da cadeira ergonômica?", "preta"),
            ("Quando o vale-refeição vence?", "30 dias"),
            ("Quando acaba o plano de saúde?", "no desligamento"),
        ):
            with self.subTest(pergunta=pergunta):
                resposta, sugestao = consulta.orientar(pergunta, self.raiz)
                self.assertIsNone(sugestao)
                self.assertIn(fato, resposta["resposta"])

    def test_arredondamento_do_score_nao_autoriza_geracao(self):
        pergunta = "Transporte coletivo"
        score = base.buscar(pergunta, raiz=self.raiz)[0]["score"]
        self.assertLess(score, base.LIMIAR_SIMILARIDADE)
        self.assertEqual(round(score, 2), base.LIMIAR_SIMILARIDADE)
        with redirect_stdout(StringIO()) as saida, patch("sys.stdin", StringIO()):
            consulta.consultar(pergunta, self.raiz, self.modelo)
        self.assertIn("STATUS: nao_encontrado", saida.getvalue())
        self.modelo.converse.assert_not_called()

    def test_comando_local_usa_a_pasta_sem_gabarito(self):
        processo = subprocess.run(
            [sys.executable, "-m", "fase2.src.p4.consulta", "--local", str(self.raiz),
             self.pergunta], cwd=RAIZ, input="s\n", text=True, capture_output=True,
        )
        self.assertEqual(processo.returncode, 0, processo.stderr)
        self.assertIn("Transporte coletivo", processo.stderr)
        self.assertEqual(len(processo.stdout.splitlines()), 10)
        self.assertIn("O passe mensal cobre duas viagens", processo.stdout)

    def test_geracao_exige_bucket(self):
        with patch("sys.argv", ["consulta", "--local", ".", "--gerar", self.pergunta]):
            with redirect_stderr(StringIO()), self.assertRaises(SystemExit) as erro:
                consulta.main()
        self.assertEqual(erro.exception.code, 2)

    def test_comando_com_bucket_le_so_do_s3_sem_gerar_por_padrao(self):
        arquivos = {
            "raw/metadados.csv": (self.raiz / "metadados.csv").read_bytes(),
            "raw/corpus/atual.md": (self.raiz / "corpus/atual.md").read_bytes(),
            "raw/corpus/anterior.md": (self.raiz / "corpus/anterior.md").read_bytes(),
        }
        saida = StringIO()
        with patch("boto3.client") as cliente, redirect_stdout(saida):
            cliente.return_value.get_object.side_effect = lambda Bucket, Key: {
                "Body": BytesIO(arquivos[Key])
            }
            with patch("sys.argv", ["consulta", "--bucket", "exemplo", "Transporte coletivo passe mensal"]):
                consulta.main()
        cliente.assert_called_once_with("s3", region_name="us-east-1")
        self.assertIn("FONTE: A |", saida.getvalue())
        self.assertEqual(len(saida.getvalue().splitlines()), 5)

    def test_confirmacao_gera_so_para_a_nova_pergunta(self):
        linhas = self.executar_terminal("sim\n")
        self.assertEqual(len(linhas), 10)
        self.assertEqual(linhas[4], "STATUS: nao_encontrado")
        nova = self.pergunta + " (Transporte coletivo)"
        self.assertEqual(linhas[5], "PERGUNTA: " + nova)
        self.assertEqual(linhas[6], "RESPOSTA: Solicite no portal.")
        self.assertIn("FONTE: A |", linhas[7])
        score = base.buscar(nova, k=1, raiz=self.raiz)[0]["score"]
        self.assertEqual(linhas[8], f"SCORE: {score:.2f}")
        self.assertEqual(linhas[9], "STATUS: encontrado")
        self.modelo.converse.assert_called_once()
        payload = self.modelo.converse.call_args.kwargs["messages"][0]["content"][0]["text"]
        self.assertIn(nova, payload)
        self.assertNotIn("oito viagens", payload)


@unittest.skipUnless(
    all((RAIZ / nome).exists() for nome in ("perguntas_gabarito.csv", "metadados.csv", "corpus")),
    "Extraia os insumos do Bootcamp",
)
class TesteConsulta(unittest.TestCase):
    def test_recusa_detalhe_ausente_mesmo_com_score_alto(self):
        for pergunta in (
            "Quando o vale-refeição vence?",
            "Quando acaba o plano de saúde?",
            "Qual a cor da cadeira ergonômica?",
            "Qual o vencimento do vale-refeição?",
            "Quando termina o plano de saúde?",
            "Qual a marca do monitor externo?",
        ):
            with self.subTest(pergunta=pergunta):
                score = base.buscar(pergunta, k=1, raiz=RAIZ)[0]["score"]
                self.assertGreaterEqual(score, base.LIMIAR_SIMILARIDADE)
                recusa = base.resposta_nao_encontrada(pergunta, score)
                self.assertEqual(base.responder(pergunta, raiz=RAIZ), recusa)
                self.assertEqual(consulta.orientar(pergunta, RAIZ), (recusa, None))

                modelo = Mock()
                resposta, uso = assistente_aws.responder(pergunta, RAIZ, modelo)
                modelo.converse.assert_not_called()
                self.assertEqual(resposta, recusa)
                self.assertEqual(uso, {"entrada": 0, "saida": 0, "chamadas": 0})

    def test_mantem_informacoes_disponiveis_sobre_os_mesmos_assuntos(self):
        casos = [
            ("Quando o vale-refeição é creditado?", "primeiro dia útil de cada mês"),
            ("Quando começa o plano de saúde?", "primeiro dia de trabalho"),
            ("Como faço o pedido da cadeira ergonômica?", "portal de TI"),
            ("Quando acabam os acessos aos sistemas no último dia de trabalho?", "18 horas"),
            ("Quando expiram os acessos aos sistemas no último dia de trabalho?", "18 horas"),
            ("Quando vence o prazo de devolução de equipamentos?", "5 dias úteis"),
            ("Quando vence o prazo para enviar uma nota fiscal de reembolso?", "15 dias corridos"),
            ("O que acontece com o saldo do orçamento de treinamento no fim do ano?",
             "não é transferido"),
        ]
        for pergunta, fato in casos:
            with self.subTest(pergunta=pergunta):
                resposta, sugestao = consulta.orientar(pergunta, RAIZ)
                self.assertIsNone(sugestao)
                self.assertEqual(resposta, base.responder(pergunta, raiz=RAIZ))
                self.assertEqual(resposta["status"], "encontrado")
                self.assertIn(fato, resposta["resposta"])

    def test_gabarito_preserva_a_resposta_original(self):
        with (RAIZ / "perguntas_gabarito.csv").open(encoding="utf-8-sig") as arquivo:
            for item in csv.DictReader(arquivo):
                with self.subTest(id=item["pergunta_id"]):
                    pergunta = item["pergunta"]
                    resposta, sugestao = consulta.orientar(pergunta, RAIZ)
                    self.assertEqual(resposta, base.responder(pergunta, raiz=RAIZ))
                    self.assertIsNone(sugestao)

    def test_nao_descarta_respostas_uteis_por_palavras_de_ligacao(self):
        for pergunta in (
            "Durante quantas semanas o buddy acompanha a integração de quem acabou de entrar?",
            "O saldo que sobrar do orçamento de treinamentos passa para o próximo ano?",
            "A quem devo comunicar um conflito de interesses?",
            "Quantos dias por semana posso trabalhar de casa?",
            "Quando acontece a avaliação de desempenho?",
            "Quanto recebo de vale-refeição por dia útil?",
            "Quantos caracteres precisa ter a senha corporativa?",
            "Posso inserir dados de clientes em uma IA externa?",
            "Qual é o valor mensal do auxílio para trabalho remoto?",
            "Qual é o valor do vale-refeição diário?",
        ):
            with self.subTest(pergunta=pergunta):
                resposta, sugestao = consulta.orientar(pergunta, RAIZ)
                self.assertEqual(resposta["status"], "encontrado")
                self.assertEqual(resposta, base.responder(pergunta, raiz=RAIZ))
                self.assertIsNone(sugestao)

    def test_variacoes_que_precisam_de_confirmacao(self):
        casos = [
            ("Qual o prazo para solicitar férias?", "POL-002", "Como solicitar"),
            ("Até quando posso mandar a nota fiscal para reembolso?", "POL-006", "Prazo para envio"),
            ("Em quanto tempo preciso devolver o notebook ao sair da empresa?",
             "POL-008", "Devolução de equipamentos"),
            ("Quanto posso gastar por ano com treinamentos?", "POL-010", "Orçamento"),
            ("Em quais dias da semana é obrigatório trabalhar presencialmente?",
             "POL-005", "Regra de trabalho remoto"),
        ]
        for pergunta, doc, secao in casos:
            with self.subTest(pergunta=pergunta):
                original = base.responder(pergunta, raiz=RAIZ)
                resposta, sugestao = consulta.orientar(pergunta, RAIZ)
                self.assertEqual(resposta, base.resposta_nao_encontrada(pergunta, original["score"]))
                self.assertIsNotNone(sugestao)
                self.assertIn(pergunta, sugestao)
                self.assertIn(secao, sugestao)
                nova = base.responder(sugestao, raiz=RAIZ)
                self.assertTrue(nova["fonte"].startswith(doc + " | "))
                self.assertIn("Seção: " + secao, nova["fonte"])
                self.assertGreaterEqual(nova["score"], base.LIMIAR_SIMILARIDADE)

    def test_nao_inventa_beneficio_nem_sugere_assunto_vizinho(self):
        for pergunta in (
            "Qual é o auxílio de estacionamento para trabalho presencial?",
            "Qual é o valor do vale-alimentação por dia?",
            "Qual o valor do auxílio-creche por mês?",
            "Quantos dias de licença-paternidade o colaborador tem direito?",
            "Quantos dias de licença paternidade o colaborador tem direito?",
            "Quando recebo o primeiro salário?",
            "Qual o valor da mensalidade do plano de saúde para o titular?",
            "Qual o valor do vale-transporte por dia?",
            "A que horas preciso devolver o notebook no dia agendado com TI?",
            "Quanto a empresa paga de auxílio para trabalho noturno por mês?",
            "Qual o valor do auxílio de creche por mês?",
            "Qual o valor do vale alimentação por dia?",
            "Qual o valor do auxílio para estacionamento no trabalho remoto?",
            "Qual a cor do notebook corporativo?",
            "politica de estacionamento?",
        ):
            with self.subTest(pergunta=pergunta):
                resposta, sugestao = consulta.orientar(pergunta, RAIZ)
                self.assertEqual(resposta["status"], "nao_encontrado")
                self.assertEqual(resposta["fonte"], "nenhuma")
                self.assertIsNone(sugestao)
