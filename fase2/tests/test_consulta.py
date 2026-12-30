import csv
import unittest
from pathlib import Path

import assistente as base
from fase2.src.p4 import consulta


RAIZ = Path(__file__).resolve().parents[2]


@unittest.skipUnless(
    all((RAIZ / nome).exists() for nome in ("perguntas_gabarito.csv", "metadados.csv", "corpus")),
    "Extraia os insumos do Bootcamp",
)
class TesteConsulta(unittest.TestCase):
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
            "Qual o valor da mensalidade do plano de saúde para o titular?",
            "Qual o valor do vale-transporte por dia?",
            "A que horas preciso devolver o notebook no dia agendado com TI?",
            "Quanto a empresa paga de auxílio para trabalho noturno por mês?",
            "Qual o valor do auxílio de creche por mês?",
            "Qual o valor do vale alimentação por dia?",
            "Qual o valor do auxílio para estacionamento no trabalho remoto?",
            "politica de estacionamento?",
        ):
            with self.subTest(pergunta=pergunta):
                resposta, sugestao = consulta.orientar(pergunta, RAIZ)
                self.assertEqual(resposta["status"], "nao_encontrado")
                self.assertEqual(resposta["fonte"], "nenhuma")
                self.assertIsNone(sugestao)
