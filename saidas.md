# Parte 0 — Setup e leitura do corpus

Documentos: 12. Vigentes: 11. Revogados: 1.

Leitura dirigida pelo metadados.csv; vigência pela coluna status.

| doc_id | status | número de palavras |
| --- | --- | ---: |
| POL-001 | vigente | 160 |
| POL-002 | vigente | 131 |
| POL-003 | vigente | 128 |
| POL-004 | revogada | 89 |
| POL-005 | vigente | 118 |
| POL-006 | vigente | 112 |
| POL-007 | vigente | 109 |
| POL-008 | vigente | 114 |
| POL-009 | vigente | 139 |
| POL-010 | vigente | 89 |
| POL-011 | vigente | 100 |
| FAQ-001 | vigente | 145 |

# Parte 1 — Chunking por seção

Total de chunks: 46.

| doc_id | número de chunks |
| --- | ---: |
| POL-001 | 3 |
| POL-002 | 4 |
| POL-003 | 4 |
| POL-004 | 3 |
| POL-005 | 3 |
| POL-006 | 4 |
| POL-007 | 4 |
| POL-008 | 4 |
| POL-009 | 4 |
| POL-010 | 3 |
| POL-011 | 4 |
| FAQ-001 | 6 |

Exemplo completo de chunk:

```text
doc_id: POL-001
titulo: Política de Onboarding
secao: Objetivo
status: vigente
texto:
Esta política define as etapas dos primeiros 30 dias de um novo colaborador na Horizonte Tech.
```

Tamanhos dos chunks: mínimo 11 e máximo 64 palavras.

# Parte 2 — Indexação com TF-IDF

- Forma da matriz: (46, 364).
- Tamanho do vocabulário: 364.
- Campos indexados: nome da seção e texto do chunk, para recuperar perguntas presentes no título da seção.
- Pré-processamento: converti para minúsculas, removi acentos para aceitar perguntas sem acentuação e mantive stopwords para preservar negações em português.

# Parte 3 — Recuperação top-K e vigência

P01: Com quantos dias de antecedência devo solicitar minhas férias?

1. doc_id: POL-002 | seção: Como solicitar | score: 0.45
2. doc_id: POL-002 | seção: Venda de dias | score: 0.36
3. doc_id: POL-002 | seção: Direito a férias | score: 0.26

P02: Quantos dias por semana posso trabalhar de forma remota?

1. doc_id: POL-005 | seção: Regra de trabalho remoto | score: 0.45
2. doc_id: FAQ-001 | seção: Posso trabalhar remoto todos os dias? | score: 0.41
3. doc_id: POL-008 | seção: Entrevista de saída | score: 0.13

P10: Qual é a política de estacionamento da empresa?

1. doc_id: POL-003 | seção: Auxílio para trabalho remoto | score: 0.21
2. doc_id: POL-008 | seção: Aviso | score: 0.19
3. doc_id: POL-001 | seção: Objetivo | score: 0.17

# Parte 4 — Resposta extrativa e regra de não encontrado

Threshold: 0.29. Escolhi esse valor entre o score da P10 sem resposta (0.215) e o menor score das perguntas respondíveis (0.301). Consultas sem termos específicos suficientes nos documentos vigentes também são recusadas.

## P02

```text
PERGUNTA: Quantos dias por semana posso trabalhar de forma remota?
RESPOSTA: O colaborador pode trabalhar de forma remota em até 3 dias por semana. Os dias presenciais obrigatórios são terça-feira e quinta-feira.
FONTE: POL-005 | Política de Trabalho Híbrido (versão 2) | Seção: Regra de trabalho remoto
SCORE: 0.45
STATUS: encontrado
```

## P10

```text
PERGUNTA: Qual é a política de estacionamento da empresa?
RESPOSTA: Não encontrei essa informação nas políticas vigentes. Procure a área de Pessoas e Cultura.
FONTE: nenhuma
SCORE: 0.21
STATUS: nao_encontrado
```

# Parte 5 — Avaliação com o gabarito

Acerto: nas perguntas respondíveis, o primeiro documento deve ser o esperado; na pergunta sem resposta, STATUS deve ser nao_encontrado.

| pergunta_id | doc_esperado | doc_retornado_1 | score | STATUS | acerto |
| --- | --- | --- | ---: | --- | --- |
| P01 | POL-002 | POL-002 | 0.45 | encontrado | sim |
| P02 | POL-005 | POL-005 | 0.45 | encontrado | sim |
| P03 | POL-003 | POL-003 | 0.67 | encontrado | sim |
| P04 | POL-006 | POL-006 | 0.42 | encontrado | sim |
| P05 | POL-009 | POL-009 | 0.30 | encontrado | sim |
| P06 | POL-007 | POL-007 | 0.48 | encontrado | sim |
| P07 | POL-008 | POL-008 | 0.34 | encontrado | sim |
| P08 | POL-009 | POL-009 | 0.48 | encontrado | sim |
| P09 | POL-010 | POL-010 | 0.42 | encontrado | sim |
| P10 | nao_encontrado | POL-003 | 0.21 | nao_encontrado | sim |

- Hit@1: 9/9 = 1.00.
- Hit@3: 9/9 = 1.00.

P10: STATUS nao_encontrado; acerto.

## Análise de caso próximo do limiar

1. P05 retornou POL-009 com score 0.301, a 0.011 do limiar 0.29.
2. A pergunta usa ‘tamanho’ e ‘senha’, mas o trecho usa ‘caracteres’ e ‘senhas’; essa diferença de palavras reduz a sobreposição lexical.
3. Eu compararia o TF-IDF atual com n-gramas de caracteres do scikit-learn, mantendo a resposta extrativa, e mediria P05, P10, Hit@1, Hit@3 e o limiar.

# Stretch opcional — Opção B: TF-IDF × BM25

O BM25 usa os mesmos chunks, os campos seção + texto e minúsculas sem acentos. Ambos os métodos excluem documentos revogados antes de escolher o top-3.

| pergunta_id | doc_esperado | top-1 TF-IDF | top-1 BM25 | score BM25 | STATUS base | acerto BM25 |
| --- | --- | --- | --- | ---: | --- | --- |
| P01 | POL-002 | POL-002 | POL-002 | 10.09 | encontrado | sim |
| P02 | POL-005 | POL-005 | POL-005 | 11.96 | encontrado | sim |
| P03 | POL-003 | POL-003 | POL-003 | 14.65 | encontrado | sim |
| P04 | POL-006 | POL-006 | POL-006 | 10.60 | encontrado | sim |
| P05 | POL-009 | POL-009 | POL-009 | 6.41 | encontrado | sim |
| P06 | POL-007 | POL-007 | POL-007 | 11.34 | encontrado | sim |
| P07 | POL-008 | POL-008 | POL-008 | 8.18 | encontrado | sim |
| P08 | POL-009 | POL-009 | POL-009 | 14.41 | encontrado | sim |
| P09 | POL-010 | POL-010 | POL-010 | 10.00 | encontrado | sim |
| P10 | nao_encontrado | POL-003 | POL-003 | 4.71 | nao_encontrado | não aplicável |

- TF-IDF Hit@1: 9/9 = 1.00.
- TF-IDF Hit@3: 9/9 = 1.00.
- BM25 Hit@1: 9/9 = 1.00.
- BM25 Hit@3: 9/9 = 1.00.

P10: STATUS do assistente base nao_encontrado; fora do denominador das métricas.

Consulta extra sobre acessos: top-1 TF-IDF FAQ-001; top-1 BM25 FAQ-001.

## Conclusão

1. TF-IDF e BM25 tiveram o mesmo Hit@1 e Hit@3 neste gabarito.
2. Os scores BM25 têm escala própria; o limiar 0.29 do cosseno não pode ser reutilizado.
3. Na consulta extra, TF-IDF retornou FAQ-001 e BM25 retornou FAQ-001; ambos usam o título da seção no índice.
