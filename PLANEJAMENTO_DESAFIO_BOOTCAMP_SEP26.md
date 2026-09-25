# Planejamento — Assistente de perguntas e respostas sobre políticas internas

Documento de apoio para construir e conferir a entrega individual do Desafio Bootcamp AI/R Fellowship SEP26. Fontes: `[AIR] [01 Fellowship] Desafio Bootcamp SEP26 (1).pdf` e `insumos_Desafio_Bootcamp_SEP26 (1).zip`. Este planejamento não substitui o código nem as evidências produzidas por sua execução.

## 1. Objetivo e escopo

Construir, em Python, um assistente local que recebe perguntas em português sobre a jornada do colaborador da empresa **fictícia** Horizonte Tech Ltda., recupera a seção relevante de uma política **vigente**, copia o texto da seção como resposta e cita a fonte. Quando a informação não está nas políticas vigentes, deve declarar que não a encontrou.

O corpus tem **12 Markdown**: 11 políticas e uma FAQ. Nos metadados, **11 documentos estão vigentes e um está revogado**. A POL-004 revogada e a POL-005 vigente tratam do trabalho remoto com regras diferentes. A FAQ resume políticas e menciona os documentos de origem. O gabarito tem **10 perguntas**: nove com resposta e a P10, sobre estacionamento, sem resposta. A inspeção dos arquivos mostra **46 seções `##`** no total, três da POL-004; o programa deve calcular e registrar suas próprias contagens.

O enunciado chama a abordagem de RAG, mas nas Partes 0 a 5 exige **recuperação local e resposta extrativa**. Geração por LLM, embeddings semânticos, banco vetorial e PySpark não são necessários. O processamento obrigatório não usa chave de API nem serviço de nuvem.

### Ênfases relatadas da reunião (relato de colega, separado do PDF)

- **Acessibilidade:** manter todas as evidências em texto. Na P4, usar exatamente os cinco rótulos do modelo acessível, na ordem exigida, sem depender de cor, emoji ou imagem.
- **Vigência:** a POL-004 integra a leitura, o chunking e a indexação de P0–P2, pois o PDF pede o corpus completo; por isso aparece nas evidências de P0 e P1. Ela não pode aparecer em `buscar`, `RESPOSTA` ou `FONTE` mostrados ao usuário.
- **Stretch:** é opcional e avaliado separadamente. Concluir P0–P5 antes de escolher LLM local ou BM25.
- **IA e autoria:** a IA pode apoiar estudo, revisão e implementação, mas o desafio é individual. Antes da entrega, o participante deve entender e revisar o código, fazer suas próprias escolhas e escrever a reflexão com sua voz; não atribuir à digitação manual um trabalho executado pela IA.
- **Feedback:** o colega relatou a expectativa de um documento comentando o código. Tratar isso como informação sobre a devolutiva, não como quarto arquivo de entrega: o PDF pede apenas código, `saidas.md` e `reflexao.md`. Para facilitar a leitura, usar funções claras e comentários curtos onde a decisão não for óbvia.

### Respostas do tira-dúvidas compartilhadas pelo participante

1. **NumPy é permitido como apoio:** por ser dependência de pandas e scikit-learn, pode manipular o `numpy.ndarray` devolvido por `cosine_similarity`, inclusive com `argsort`. Seu uso é opcional; a implementação atual ordena com `sorted` do Python. A indexação continua com `TfidfVectorizer`, a similaridade com `cosine_similarity` e a P4 com resposta extrativa. Não acrescentar conta, chave ou serviço externo.
2. **`metadados.csv` é o contrato:** iterar pelas linhas, abrir exatamente o caminho da coluna `arquivo` e determinar a vigência somente pela coluna `status`. Não exigir IDs no formato `POL-...` (existe `FAQ-001`) nem inferir revogação pelo sufixo `_REVOGADA`. Uma nova linha entra em uma nova execução sem alterar o código; se no futuro o programa ficar aberto continuamente, será preciso atualizar ou invalidar o índice em cache após mudanças no CSV.

## 2. Arquitetura e conceitos

`metadados.csv + corpus/` → DataFrame com documentos → chunk por seção → DataFrame de chunks → matriz TF-IDF → pergunta vetorizada com o mesmo vetorizador → similaridade do cosseno → apenas chunks vigentes → top-K → threshold → resposta extrativa e citação.

| Conceito | Papel neste desafio |
| --- | --- |
| Corpus | Os 12 documentos que servem como fontes. |
| Metadados | ID, título, arquivo, versão e status; permitem filtrar revogados e citar a origem. |
| Chunking | Um chunk para cada seção marcada por `##`. |
| TF-IDF | Vetorização esparsa por palavras; indexa os textos de todos os chunks. |
| Similaridade do cosseno | Score entre a pergunta e cada chunk. |
| Top-K | Os K chunks vigentes com maior score; `buscar` usa `k=3` por padrão. |
| Threshold | Score mínimo para aceitar uma resposta: somente `score < threshold` resulta em `nao_encontrado`. |
| Resposta extrativa | Texto da seção copiado sem reescrita. |
| Ground truth / Hit@K | Gabarito e métricas de recuperação; Hit@1 e Hit@3 usam as nove perguntas respondíveis. |
| Embeddings semânticos | Vetores produzidos por modelo de linguagem; não são exigidos. TF-IDF já vetoriza, mas não é o embedding semântico estudado na Semana 3. |
| BM25 / LLM local | Alternativas opcionais do Stretch. |
| PySpark | Processamento distribuído para volume muito maior; fora das Partes obrigatórias e desnecessário para 12 documentos. |

## 3. Execução obrigatória, na ordem

### P0 — Setup e leitura do corpus

1. Usar Python **3.10 ou superior**, pandas e scikit-learn. `rank_bm25` é opcional. O esclarecimento do tira-dúvidas permite usar NumPy, já instalado como dependência de pandas e scikit-learn, como apoio para manipular os arrays de similaridade; não acrescentar serviços externos ou substituir as etapas centrais por ele.
2. Descompactar os insumos para desenvolvimento e conferir `corpus/` com 12 Markdown, `metadados.csv` e `perguntas_gabarito.csv`.
3. Ler `metadados.csv` com pandas; para cada linha, ler o arquivo Markdown indicado na coluna `arquivo` e guardar o conteúdo integral na coluna `texto`. O CSV é o contrato: não fixar nomes ou padrões de `doc_id` no código (a FAQ-001 já foge de `POL-...`) e não inferir vigência pelo sufixo `_REVOGADA`.
4. Confirmar 11 documentos `vigente` e um `revogada`.
5. Não alterar corpus nem gabarito. Se detectar um erro nos insumos, registrá-lo em `saidas.md` e continuar com os dados utilizáveis; se ele impedir uma etapa, explicar qual insumo faltou ou estava inválido.

**Evidência em `saidas.md`:** tabela com `doc_id`, `status` e número de palavras de **cada documento**.

### P1 — Chunking por seção

1. Separar cada Markdown nos títulos `##`. Cada seção vira um chunk com `doc_id`, título do documento, nome da seção, `status` e texto da seção.
2. Não transformar em chunk a linha de cabeçalho que começa com `Empresa:`; seus dados já constam nos metadados.
3. Guardar os chunks em um DataFrame e contar o total e a quantidade por documento. Observar também os tamanhos dos chunks, como pede a faixa exemplar da rubrica.

**Evidência:** número total de chunks, quantidade por documento e **um exemplo completo e legível** com todos os campos.

### P2 — Indexação TF-IDF

1. Usar `TfidfVectorizer` do scikit-learn nos textos de **todos** os chunks.
2. Converter para minúsculas obrigatoriamente. Decidir se remove acentos e stopwords em português; ambas são opções, não exigências. Justificar a escolha em uma frase. Ao testar stopwords, preservar palavras decisivas como `não`.
3. Registrar a forma da matriz `(quantidade de chunks, tamanho do vocabulário)`, incluindo o número de colunas.

**Evidência:** forma da matriz e frase que explica o pré-processamento. Não inventar números: os valores devem vir da execução.

### P3 — Recuperação top-K e vigência

1. Implementar `buscar(pergunta, k=3)`. Transformar a pergunta com o **mesmo vetorizador** de P2, calcular similaridade com `cosine_similarity` do scikit-learn e devolver até K chunks com `doc_id`, seção, `status` e score. O retorno pode ser ordenado com `argsort` do NumPy ou com `sorted` do Python; ambos preservam a regra de ordenar apenas os chunks vigentes.
2. Considerar por padrão apenas chunks com `status == "vigente"` **antes de selecionar o top-K**. A vigência vem exclusivamente da coluna `status` do CSV, nunca do nome do arquivo. A POL-004 não pode aparecer nos resultados de `buscar` apresentados ao usuário, nem chegar à resposta ou à citação de `responder`.
3. Testar P01, P02 e P10. P02 deve recuperar a regra vigente de trabalho remoto, sem a POL-004.

**Evidência:** para cada uma das três perguntas, listar os **três** chunks retornados com `doc_id`, seção e score com **duas casas decimais**.

### P4 — Resposta extrativa e abstenção

1. Implementar `responder(pergunta)` chamando `buscar`, escolhendo o primeiro chunk e usando o texto **integral e inalterado** da seção na `RESPOSTA`.
2. Escolher o threshold depois de observar os scores de perguntas com e sem resposta. Um valor alto pode rejeitar respostas existentes; um valor baixo pode aceitar um trecho errado para P10.
3. Se o melhor score for **menor** que o threshold, usar `STATUS: nao_encontrado`, `FONTE: nenhuma` e a mensagem literal: `Não encontrei essa informação nas políticas vigentes. Procure a área de Pessoas e Cultura.` O `SCORE` continua sendo exibido. Score igual ao threshold é encontrado.
4. Imprimir **texto puro**, exatamente os cinco campos e rótulos abaixo, nesta ordem. Em resposta encontrada, `FONTE` deve trazer `doc_id | título | Seção: nome da seção`. O exemplo numérico de score do PDF é ilustrativo.
5. Se um chunk da FAQ for usado como resposta, a citação deve apontar também a política vigente de origem, conforme o README dos insumos, mantendo os mesmos cinco campos e a resposta extrativa.

```text
PERGUNTA: <pergunta>
RESPOSTA: <texto integral do chunk ou mensagem padrão>
FONTE: <doc_id | título | Seção: nome da seção, ou nenhuma>
SCORE: <score calculado>
STATUS: <encontrado ou nao_encontrado>
```

Não usar cor, emoji nem símbolo gráfico para indicar sucesso ou falha. Os únicos valores de `STATUS` são `encontrado` e `nao_encontrado`.

**Evidência:** valor do threshold, justificativa em **uma ou duas frases** e saída completa de **P02 e P10**.

### P5 — Avaliação

1. Ler `perguntas_gabarito.csv` e executar `buscar(pergunta, k=3)` e `responder(pergunta)` para **cada uma das dez perguntas**.
2. Calcular Hit@1 e Hit@3 comparando o `doc_id` realmente retornado com `doc_esperado`; tirar a média apenas das **nove** perguntas cujo `doc_esperado` não é `nao_encontrado`.
3. Verificar separadamente se P10 recebeu `STATUS: nao_encontrado` e registrar acerto ou erro.
4. Escolher um erro real ou caso próximo do threshold e explicar, em **até cinco linhas**, uma causa plausível e uma tentativa de correção **testável**.

**Evidência:** tabela com `pergunta_id`, `doc_esperado`, `doc_retornado_1`, score, STATUS e `acerto` (`sim`/`não`); Hit@1, Hit@3, resultado de P10 e análise de erro. Se a FAQ liderar uma busca, não trocar seu `doc_id` por outro para inflar a métrica. O README dos insumos admite recuperar a FAQ desde que a citação também aponte a política de origem; documentar essa situação e calcular Hit@K conforme a definição literal do PDF.

## 4. Stretch opcional

Não entra na média da Nota Técnica; deixar para depois das Partes 0 a 5. Se for feito, adicionar uma seção ao fim de `saidas.md` com a **mesma estrutura de evidência de P5**, identificando a opção.

- **Opção A — LLM local:** substituir a resposta extrativa da Parte 4 por resposta gerada por modelo aberto rodando na máquina. O prompt recebe **apenas os chunks recuperados**, exige resposta baseada neles e mantém a citação da fonte. Não usa chave de API. Caso a máquina não suporte, não é preciso fazer essa opção.
- **Opção B — BM25:** comparar TF-IDF e BM25 nas mesmas dez perguntas, reportar Hit@1 e Hit@3 de ambos e concluir em **até cinco linhas**.

Embeddings semânticos podem ser estudados conceitualmente como evolução posterior; não substituem o TF-IDF obrigatório de P2. PySpark e banco vetorial também são apenas possibilidades para um corpus muito maior.

## 5. Reflexão, qualidade e entrega

Escrever `reflexao.md` em português, com **150 a 300 palavras**, em texto corrido ou tópicos, respondendo às três perguntas: (1) por que citar a fonte e o risco empresarial de omiti-la; (2) a decisão mais difícil entre chunking, pré-processamento e threshold e como foi tomada; (3) o que mudaria na Parte 4 com um LLM e qual risco novo surgiria. Para a faixa exemplar, ligar as decisões técnicas a riscos reais.

O código deve ser um notebook `.ipynb` ou um ou mais `.py` com `buscar` e `responder`, rodando **do início ao fim sem intervenção**. Para a faixa exemplar da rubrica, separar funções com nomes claros, usar comentários curtos e evitar repetição. **Não alterar** corpus ou gabarito. Se detectar erro nos insumos, registrá-lo em `saidas.md` e continuar.

Todas as evidências devem estar **em texto**, mesmo se houver imagens ou capturas. Usar títulos e cabeçalhos claros nas tabelas; não depender de formatação visual para transmitir resultado. Organizar `saidas.md` com os títulos de P0 a P5, **nessa ordem**, e Stretch ao final se aplicável. A nota técnica é a média de seis dimensões: setup/código, chunking, indexação/recuperação, resposta/citação, avaliação/métricas e reflexão; o Stretch é avaliado separadamente.

Enviar **um único ZIP** pela AI/R Learning até **29/09/2026, 23h59**, chamado `Desafio_Bootcamp_SEP26_SeuNome.zip`, contendo apenas o código de entrega, `saidas.md` e `reflexao.md` (mais arquivos de código, se necessários). **Não incluir** `corpus/` nem os CSV originais. O desafio é individual; código e textos entregues devem ser seus, com IA em papel assistivo. Envios parciais são aceitos, avaliados pelo que contêm; não há segundo prazo. Para apoio ou insumos em formato alternativo, o documento orienta falar com o SM até **24/09**, sem alteração do prazo final.

## 6. Sequência de trabalho sugerida

O enunciado estima **8 a 10 horas**. Uma sequência prática é: P0–P1 e conferência dos insumos; P2 e decisão de pré-processamento; P3 e testes de vigência; P4 e inspeção dos scores para fixar o threshold; P5 e análise de erro; por fim `saidas.md`, reflexão, execução completa do código e conferência do ZIP. Antes da entrega, reforçar dois pontos observados na revisão: o tratamento de erros recuperáveis dos insumos ainda é parcial (por exemplo, Markdown ausente interrompe a leitura) e faltam comentários curtos em decisões não óbvias do código. A sugestão oficial reserva 24/09, das **10h às 11h30**, para tira-dúvidas, 28/09 para concluir P4–P5 e 29/09 para revisão e envio.

## 7. Conferência final antes do upload

- [ ] Código lê os 12 documentos, identifica 11 vigentes e um revogado e executa até o fim sem intervenção.
- [ ] Leitura usa `arquivo` e `status` do CSV; uma política adicionada ao CSV entra após nova execução, sem depender de nome ou sufixo.
- [ ] Erros detectados nos insumos são descritos em `saidas.md`; a execução prossegue quando há dados suficientes. O código tem comentários curtos nos pontos que precisam de explicação.
- [ ] P0–P5 aparecem, em ordem e com títulos, em `saidas.md`, com todas as tabelas, saídas, justificativas e métricas exigidas acima.
- [ ] `buscar` devolve top-K com status e score; nenhum documento revogado aparece nos resultados mostrados ao usuário, inclusive na P02, nem em `RESPOSTA` ou `FONTE`.
- [ ] `responder` copia o chunk sem reescrever, cita documento e seção, usa os cinco campos na ordem fixa e trata P10 como `nao_encontrado`. Se usar a FAQ, aponta também a política de origem.
- [ ] Hit@1 e Hit@3 usam denominador nove; P10 é verificada separadamente; scores e métricas são resultados reais da execução.
- [ ] `reflexao.md` tem 150–300 palavras e responde às três perguntas. O participante revisou e entende o código e escreveu a reflexão com sua própria voz.
- [ ] ZIP tem o nome exigido e não contém corpus ou CSV originais.
