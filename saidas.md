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
doc_id: POL-001
titulo: Política de Onboarding
secao: Objetivo
status: vigente
texto:
Esta política define as etapas dos primeiros 30 dias de um novo colaborador na Horizonte Tech.

Tamanhos dos chunks: mínimo 11 e máximo 64 palavras.

# Parte 2 — Indexação com TF-IDF

Forma da matriz: (46, 350).
Tamanho do vocabulário: 350.
Pré-processamento: converti para minúsculas e mantive acentos e stopwords para preservar palavras relevantes e negações em português.
