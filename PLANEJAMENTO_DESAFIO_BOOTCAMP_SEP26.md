# Planejamento — Assistente de perguntas e respostas sobre políticas internas

Documento de apoio para construir e conferir a entrega individual do Desafio Bootcamp AI/R Fellowship SEP26. Fontes: `[AIR] [01 Fellowship] Desafio Bootcamp SEP26 (1).pdf`, `insumos_Desafio_Bootcamp_SEP26 (1).zip` e os esclarecimentos compartilhados pelo participante. Este planejamento não substitui o código nem as evidências produzidas por sua execução. **Estado em 26/09/2026: P0–P5 concluídas; revisão final, reflexão e ZIP pendentes. O roadmap operacional está na seção 8.**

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

O enunciado estima **8 a 10 horas**. Uma sequência prática é: P0–P1 e conferência dos insumos; P2 e decisão de pré-processamento; P3 e testes de vigência; P4 e inspeção dos scores para fixar o threshold; P5 e análise de erro; por fim `saidas.md`, reflexão, execução completa do código e conferência do ZIP. Antes da entrega, reforçar o tratamento de erros recuperáveis dos insumos: Markdown ausente ou ilegível é registrado por documento, e a leitura continua quando restam documentos válidos. Metadados inválidos ou ausência de todos os documentos agora geram uma mensagem em saidas.md e interrompem apenas porque não há índice possível; o CSV de perguntas inválido é registrado nas Partes dependentes, e a P3 continua quando dispõe das colunas necessárias. Os comentários curtos das decisões já implementadas foram acrescentados. A sugestão oficial reserva 24/09, das **10h às 11h30**, para tira-dúvidas, 28/09 para concluir P4–P5 e 29/09 para revisão e envio.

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

## 8. Roadmap operacional detalhado — estado verificado em 26/09/2026

Esta seção transforma as regras das seções anteriores em uma sequência de trabalho. O estado abaixo foi conferido no repositório em 26/09/2026; atualizar os marcadores após cada Parte. As mensagens da reunião e do tira-dúvidas estão identificadas na seção 1. O PDF é a referência para os requisitos de entrega, e o README dos insumos explica as armadilhas do corpus.

### 8.1 Como vamos trabalhar e comprovar cada passo

1. Fazer uma alteração pequena por vez, com um motivo claro. Explicar ao participante qual arquivo mudou, o que a função faz e em que Parte do PDF isso se encaixa.
2. Criar commits pequenos e separados para implementação, evidência e testes quando forem mudanças distintas. Testar a Parte inteira ao final dela, conforme a preferência combinada; correções pontuais podem receber um teste específico.
3. Conferir o diff, executar o programa com os insumos reais, conferir as evidências geradas e só então afirmar que a etapa passou. Enviar os commits ao repositório privado e confirmar que o Git local está limpo e sincronizado.
4. Manter o código simples e legível, com funções separadas, nomes claros e comentários curtos somente em decisões que não são evidentes. A rubrica do PDF (página 10) valoriza essa organização.
5. Preservar a autoria real: comandos de commit executados pelo assistente não equivalem a digitação manual pelo participante. O participante deve revisar, compreender e assumir as decisões do código e redigir sua reflexão. Não apresentar commits como assinados criptograficamente nem como digitados manualmente se não foram.
6. Não alterar os 12 Markdown, metadados.csv nem perguntas_gabarito.csv. No desenvolvimento, esses arquivos ficam disponíveis localmente; no ZIP final, os originais não entram.

**Base verificada nesta data:** Python 3.12.14 local (atende ao mínimo 3.10), pandas e scikit-learn em requirements.txt, 12 Markdown, 11 documentos vigentes e um revogado, 46 chunks, matriz TF-IDF de forma (46, 364), 33 testes passando com o Stretch B instalado, saída reproduzível e árvore Git limpa. O código e as evidências atuais cobrem P0–P5. A execução local não depende de conta, chave de API ou serviço externo.

**Histórico de desenvolvimento:** o remoto é https://github.com/johann0301/desafio-bootcamp-air-sep26. No último commit conferido, o Git registrava autor e committer como johann2007 e nenhuma assinatura criptográfica. Esses metadados não demonstram quem digitou o código; o participante deve revisar o trabalho feito com apoio da IA.

### 8.2 Responsabilidade de cada arquivo

| Arquivo | Função no projeto | Estado |
| --- | --- | --- |
| assistente.py | Lê os insumos, cria chunks e índice, executa buscar e responder, avalia as dez perguntas e gera as evidências. | P0–P5 implementadas. |
| saidas.md | Evidência textual produzida pela execução, com P0–P5 e Stretch B em ordem. | Gerada e conferida; revisão final do participante pendente. |
| tests/test_assistente.py | Verifica leitura, chunking, indexação, busca, resposta, fonte, limiar, métricas e inconsistências simuladas. | 28 testes passando. |
| comparar_bm25.py e requirements-stretch.txt | Comparam BM25 com TF-IDF sem adicionar dependência ao assistente obrigatório. | Stretch B implementado e executado. |
| tests/test_stretch_bm25.py | Verifica a comparação com o corpus real e a exclusão da política revogada. | 1 teste passando com rank_bm25 instalado. |
| README.md | Explica preparo do ambiente, execução das Partes obrigatórias, Stretch e testes. | Criado. |
| requirements.txt | Declara as dependências diretas da implementação obrigatória. | pandas e scikit-learn; NumPy não precisa ser acrescentado para a solução atual. |
| PLANEJAMENTO_DESAFIO_BOOTCAMP_SEP26.md | Regras, decisões, esclarecimentos e este roadmap. | Atualizar o estado sem confundi-lo com a entrega exigida. |
| reflexao.md | Texto de 150 a 300 palavras solicitado pelo PDF. | Rascunho de 224 palavras preparado; revisão e autoria do participante pendentes. |
| Desafio_Bootcamp_SEP26_Johann.zip | Pacote único a enviar na AI/R Learning. | Criado, aberto e executado em pasta temporária; upload pendente. |

O corpus, os dois CSVs, o ZIP original e o PDF são insumos de desenvolvimento e estão fora do Git. A banca já possui os insumos. O planejamento e os testes apoiam o desenvolvimento; os três itens exigidos no ZIP são código, saidas.md e reflexao.md (PDF, página 8).

### 8.3 P0 — Setup e leitura do corpus: concluída, com robustez a revisar

**Exigência do PDF, página 5:** usar Python 3.10 ou superior; descompactar e conferir 12 Markdown e dois CSVs; ler metadados.csv com pandas; para cada linha, abrir o arquivo indicado e guardar o texto integral; confirmar 11 vigentes e um revogado. A evidência é uma tabela com doc_id, status e número de palavras de cada documento.

**Como está:** carregar_documentos lê a coluna arquivo do CSV, sem supor IDs no formato POL ou vigência pelo nome. A tabela de saidas.md contém os 12 documentos. A implementação registra contagem/status divergentes e, quando um Markdown falta ou tem codificação inválida mas restam documentos legíveis, identifica doc_id e arquivo em saidas.md e prossegue. O caso foi testado em corpus temporário. Os 15 arquivos extraídos foram comparados com o ZIP original e estavam idênticos na revisão.

**Critério de conclusão para entrega:** executar com os insumos fornecidos e conferir 12 linhas na tabela, os status esperados e nenhuma alteração nos originais. Se for detectado um erro real em algum insumo, descrevê-lo na evidência e prosseguir com os dados válidos. Metadados inválidos ou ausência de todos os documentos agora geram mensagem clara de impossibilidade em saidas.md; um CSV de perguntas inválido agora é registrado nas Partes afetadas, preservando as evidências anteriores. Isso não afeta os insumos oficiais verificados.

### 8.4 P1 — Chunking por seção: concluída

**Exigência do PDF, página 5:** cada título de segundo nível, marcado por duas cerquilhas, inicia um chunk com doc_id, título, seção, status e texto. O cabeçalho Empresa: fica fora dos chunks. Registrar total, quantidade por documento e um exemplo completo.

**Como está:** criar_chunks separa 46 seções em um DataFrame, incluindo as três seções da política revogada na preparação do corpus. saidas.md registra o total, as contagens dos 12 documentos, um exemplo com todos os campos e os tamanhos mínimo e máximo, conforme a faixa exemplar da rubrica.

**Critério de conclusão para entrega:** manter um chunk por seção, texto íntegro da seção, campos preservados e cabeçalho excluído. Quando a resposta for construída na P4, copiar o texto do chunk sem reescrever.

### 8.5 P2 — Indexação TF-IDF: concluída

**Exigência do PDF, página 6:** aplicar TfidfVectorizer do scikit-learn aos textos de todos os chunks, converter para minúsculas, justificar em uma frase a decisão sobre acentos e stopwords e registrar a forma da matriz.

**Como está:** o índice inclui todos os 46 chunks, inclusive os revogados. A matriz tem 46 linhas e 364 colunas. O índice usa o nome da seção junto ao texto do chunk: a FAQ traz “Quando recebo meus acessos?” no título, mas a resposta não repete “acessos”. O texto de evidência explica esse campo adicional, o uso de minúsculas e a remoção de acentos para aceitar perguntas sem acentuação e a preservação de stopwords para manter negações em português. A pergunta é transformada com o mesmo vetorizador.

**Conceito:** TF-IDF produz vetores numéricos esparsos baseados em palavras. Não é um modelo de embedding semântico. A similaridade do cosseno compara o vetor da pergunta com os vetores dos chunks.

### 8.6 P3 — Busca top-K e vigência: concluída

**Exigência do PDF, página 6:** buscar(pergunta, k=3) devolve os chunks com maior similaridade, incluindo doc_id, seção, status e score. Apenas documentos vigentes participam do ranqueamento. A evidência lista os três resultados de P01, P02 e P10 com score em duas casas.

**Como está:** buscar calcula a similaridade do cosseno com o índice completo e ordena somente os índices cujos chunks têm status vigente. O filtro se baseia no CSV, nunca no sufixo _REVOGADA. O código usa sorted do Python; a resposta do tira-dúvidas permite NumPy/argsort como apoio, mas não obriga seu uso. P02 recupera a POL-005 vigente em primeiro lugar e não exibe a POL-004. O teste também usa um arquivo com sufixo _REVOGADA e status vigente para provar que o nome não decide a regra.

**P10 é uma distinção importante:** a busca sempre pode devolver trechos parecidos por palavras. Isso não significa que o corpus responda à pergunta sobre estacionamento. A abstenção pertence à P4 e depende do threshold. Em uma inspeção preliminar, o primeiro doc_id de P01–P09 coincidiu com o gabarito; isso ainda não substitui a avaliação formal e documentada da P5.

### 8.7 Ajustes transversais antes da entrega

- [x] Acrescentar comentários curtos no assistente.py para explicar o recorte por seção, o reaproveitamento do índice e o filtro de vigência. A escolha do threshold está comentada no código da P4.
- [x] Revisar erros recuperáveis dos insumos: Markdown ausente ou ilegível é registrado e ignorado quando restam documentos; metadados inválidos ou nenhum Markdown legível são registrados antes de interromper a execução; gabarito inválido gera aviso nas Partes afetadas. Não criar respostas fictícias para cobrir insumos que não existem.
- [ ] Se o projeto evoluir para um processo que permanece aberto, invalidar o cache e refazer o índice quando o CSV ou um Markdown mudar. Hoje, uma nova política incluída no CSV entra automaticamente ao executar o script novamente.
- [x] Revisar o Markdown de saidas.md como texto e como documento renderizado, mantendo títulos, tabelas e exemplos legíveis para leitores de tela. Nenhuma informação essencial deve depender de cor, imagem ou emoji.
- [x] Conferir que nenhuma resposta ou fonte mostrada ao usuário inclui documento revogado. Sua presença nas evidências de P0–P2 continua correta porque o PDF pede o corpus completo. Auditoria com as 10 perguntas do gabarito, uma consulta sobre a política antiga e uma consulta que recupera a FAQ: nenhum documento revogado no top-K, em RESPOSTA ou em FONTE. As evidências P3–P5 também não citam a POL-004.

**Limitação investigada e corrigida fora do gabarito:** “Quando recebo meus acessos?” recuperava uma seção sobre desligamento porque o índice só continha o corpo dos chunks, e a FAQ deixava “acessos” apenas no título da seção. Ao indexar nome da seção + texto, a FAQ passou a liderar com score 0,663; a resposta permanece extrativa e cita a POL-001 vigente como origem. Um teste de regressão cobre a pergunta. Isso melhora esse caso, mas o TF-IDF continua sendo uma busca lexical, sem compreensão semântica geral.

### 8.8 P4 — Resposta extrativa e abstenção: concluída

**Exigência do PDF, páginas 4 e 7:** implementar responder(pergunta), chamar buscar, copiar integralmente o texto do melhor chunk, citar a fonte, aplicar threshold e imprimir somente PERGUNTA, RESPOSTA, FONTE, SCORE e STATUS, nessa ordem. STATUS aceita apenas encontrado e nao_encontrado.

**Sequência de microcommits proposta:**

1. Criar responder usando buscar e retornando os dados do primeiro resultado. Preservar texto, título, doc_id, nome da seção e score calculado. Não gerar resposta com LLM nem resumir o trecho.
2. Inspecionar os melhores scores das dez perguntas antes de fixar o threshold. No diagnóstico atual, P10 teve cerca de 0.215 e o menor score entre as nove perguntas respondíveis foi cerca de 0.301. O limiar escolhido para a implementação atual é **0.29**: fica entre a P10 (cerca de 0.215) e a menor pontuação respondível (cerca de 0.301). Se o índice ou o pré-processamento mudar, recalcular. O teste do PDF é estrito: score menor que o threshold indica nao_encontrado; score igual satisfaz o limiar, mas a consulta ainda pode ser recusada se não tiver apoio lexical suficiente.
3. Montar a saída acessível em texto puro com os cinco rótulos e sem campos adicionais. Para resposta encontrada, FONTE usa doc_id, título e Seção: nome da seção. Para ausência de resposta, FONTE é nenhuma, STATUS é nao_encontrado, SCORE ainda mostra o valor calculado e RESPOSTA usa literalmente: “Não encontrei essa informação nas políticas vigentes. Procure a área de Pessoas e Cultura.”
4. [Concluído] Se a FAQ liderar uma busca usada como resposta, manter a resposta extrativa e apontar também a política vigente de origem na citação, como orienta o README dos insumos. O código lê o identificador indicado em "Veja a ..." e confere o status no CSV; se a origem não estiver vigente ou faltar, abstém-se. Preservar os mesmos cinco campos. Nunca citar uma política revogada.
5. [Concluído] Acrescentar à Parte 4 de saidas.md o threshold escolhido, justificativa de uma ou duas frases baseada nos scores e as saídas completas de P02 e P10.
6. [Concluído] Ao fechar a P4, testar uma resposta encontrada, a P10 não encontrada, o caso de igualdade com o threshold, a cópia exata do chunk, a fonte, os cinco campos e a ausência de documentos revogados. O programa foi executado com o corpus real e a saída gerada foi conferida antes do commit de testes.

**Ajuste após teste livre:** a pergunta curta “politica de estacionamento?” retornava uma seção sem relação porque só “de” entrava no vetor. O índice agora remove acentos (opção permitida na P2) e `responder` recusa perguntas cujos termos específicos têm cobertura lexical insuficiente nos documentos vigentes, mesmo com score acima de 0.29. As variantes sobre estacionamento retornam `nao_encontrado`; a pergunta informal sobre férias sem acento retorna POL-002. O filtro de vigência e a resposta extrativa permanecem.

**Critério de conclusão:** P02 responde com o texto vigente da POL-005 e fonte correta; P10 não usa nenhum trecho como resposta e usa a mensagem padrão; a saída permanece acessível e extrativa.

### 8.9 P5 — Avaliação completa: concluída

**Exigência do PDF, página 7:** avaliar as dez perguntas do gabarito, calcular Hit@1 e Hit@3 nas nove perguntas respondíveis, verificar P10 separadamente e analisar um erro ou caso perto do threshold em até cinco linhas.

**Sequência de microcommits proposta:**

1. [Concluído] Ler perguntas_gabarito.csv com pandas e percorrer suas dez linhas, sem escrever perguntas ou IDs no código. Rodar buscar(pergunta, k=3) e responder(pergunta) para cada linha.
2. [Concluído] Para cada pergunta cujo doc_esperado não é nao_encontrado, contar um acerto em Hit@1 se o primeiro doc_id corresponder exatamente ao esperado e em Hit@3 se ele aparecer em qualquer um dos três primeiros. Dividir cada total pelas perguntas respondíveis; no gabarito oficial são nove, sem contar P10. Na execução atual, as duas métricas deram 9/9 (1,00).
3. [Concluído] Criar a tabela textual com pergunta_id, doc_esperado, doc_retornado_1, score, STATUS e acerto sim/não. Manter o doc_id que a busca realmente retornou. Se a FAQ aparecer, não substituí-la pela política de origem só para elevar a métrica; a citação adicional da política é um problema distinto.
4. [Concluído] Registrar se P10 recebeu STATUS nao_encontrado. Escolher um erro observado ou caso próximo do threshold, explicar em até cinco linhas uma causa plausível e uma correção que possa ser testada. A P05 ficou a 0,011 do limiar; a análise em saidas.md aponta a diferença entre “senha/tamanho” e “senhas/caracteres” e propõe comparar o TF-IDF atual com n-gramas de caracteres.
5. [Concluído] A tabela, as duas médias, o resultado de P10 e a análise constam em saidas.md. Os testes cobrem métricas, denominador nove, integridade dos IDs e caso sem resposta; a suíte e o programa completo passaram com os insumos reais.

**Critério de conclusão:** o programa percorre as dez perguntas, os números são derivados da execução, a tabela permite conferir cada caso e a análise de erro propõe uma tentativa concreta, não uma promessa genérica.

### 8.10 Conceitos estudados e alcance real do desafio

| Conceito | Onde entra ou por que fica fora |
| --- | --- |
| RAG | O assistente recupera trechos e fundamenta a resposta neles. Nas Partes 0–5, a resposta é extrativa; geração por modelo é apenas opção do Stretch. |
| Chunk | Seção de um Markdown marcada por duas cerquilhas. É a unidade indexada e copiada na resposta. |
| TF-IDF | Representação numérica por palavras exigida na P2. |
| Similaridade do cosseno | Score calculado entre pergunta e chunks na P3. |
| Top-K | Os K chunks vigentes de maior score, com K igual a 3 por padrão. |
| Threshold | Limite abaixo do qual a P4 se abstém; deve ser escolhido a partir dos scores observados. |
| Ground truth e Hit@K | Gabarito e medidas de recuperação da P5; denominador nove, com P10 avaliada separadamente. |
| Embedding semântico | Vetor de um modelo de linguagem; foi estudado, mas não é exigido e não substitui o TF-IDF obrigatório. |
| BM25 | Ranqueador alternativo permitido como comparação no Stretch B. |
| LLM local | Pode gerar resposta apenas no Stretch A, com prompt restrito aos chunks recuperados e citação preservada. |
| PySpark e banco vetorial | Ferramentas para escala maior; não são necessárias nem pedidas para este corpus de 12 documentos. |

### 8.11 Stretch opcional — só depois do núcleo

**Opção A:** modelo aberto local, sem chave de API, com prompt que recebe apenas chunks recuperados, exige fidelidade às fontes e preserva a citação. Substitui a resposta extrativa somente na seção opcional. O novo risco é gerar afirmações sem apoio nos trechos.

**Opção B — concluída:** comparar_bm25.py usa rank_bm25, os mesmos chunks (seção + texto) e a mesma normalização de minúsculas e acentos do TF-IDF, filtra revogados e avalia as dez perguntas. Os dois métodos alcançaram Hit@1 = 9/9 e Hit@3 = 9/9; P10 mantém STATUS nao_encontrado no assistente base. Os scores BM25 não usam a escala do cosseno. A evidência e uma conclusão de três linhas estão no fim de saidas.md. A consulta extra sobre acessos devolveu FAQ-001 em ambos os métodos.

A Opção B está em uma seção própria no fim de saidas.md. O Stretch recebe avaliação separada e não aumenta a média das seis dimensões técnicas obrigatórias. A Opção A continua possível, mas exige instalar e validar um modelo local; não é necessária para cumprir o Stretch.

### 8.12 Reflexão e entrega final

1. O participante revisa e adapta o rascunho de reflexao.md em português (224 palavras, dentro da faixa de 150 a 300). O texto responde: por que citar FONTE e o risco empresarial de não citar; qual foi a decisão mais difícil entre chunking, pré-processamento e threshold e como foi tomada; o que mudaria na P4 com um LLM e que risco novo apareceria. Para a faixa exemplar, conectar decisões técnicas a consequências reais. A IA pode ajudar a revisar clareza e gramática, preservando a voz do participante.
2. Executar comparar_bm25.py do início ao fim com os insumos oficiais para gerar P0–P5 e o Stretch B em saidas.md; rodar os testes e revisar P02, P10 e a pergunta sobre acessos. Confirmar que corpus e gabarito originais continuam intactos. assistente.py continua executável sozinho sem a dependência opcional.
3. O ZIP Desafio_Bootcamp_SEP26_Johann.zip contém os dois scripts, requirements, README, testes, saidas.md e o rascunho de reflexao.md. Não contém corpus/, metadados.csv, perguntas_gabarito.csv, PDF nem ZIP original. Foi extraído em uma pasta temporária com cópia dos insumos oficiais: a geração foi idêntica e os 29 testes passaram. O participante ainda precisa revisar a reflexão antes do envio.
4. Enviar pela AI/R Learning até 29/09/2026, 23h59. O PDF aceita entrega parcial, avaliada pelo que contiver, mas não oferece segundo prazo. O feedback comentando o código foi relatado por um colega; não é um arquivo a preparar para o upload.

### 8.13 Checklist de aceite final

- [x] P0 lê pelo CSV, conta o corpus oficial e gera a tabela documental.
- [x] P1 cria chunks por seção e mantém os metadados.
- [x] P2 indexa todos os chunks com TF-IDF e justifica o pré-processamento.
- [x] P3 busca top-3 vigente, exclui a POL-004 e registra P01/P02/P10.
- [x] Comentários curtos nas decisões já implementadas.
- [x] Revisão dos erros de insumo identificados no roadmap.
- [x] P4 responde em texto puro com cinco campos, fonte, trecho integral e abstenção correta para P10.
- [x] P5 avalia dez perguntas, calcula Hit@1/Hit@3 sobre nove casos e analisa um caso próximo do limiar.
- [x] saidas.md contém P0–P5 em ordem, com evidências reais e legíveis.
- [x] Stretch B compara TF-IDF e BM25 nas dez perguntas, com Hit@1/Hit@3 dos dois métodos e conclusão curta.
- [ ] Participante revisou o código e escreveu reflexao.md de 150 a 300 palavras.
- [x] ZIP foi criado, inspecionado e executado sem insumos originais dentro do pacote.
- [ ] Participante aprovou a reflexão e enviou o ZIP na AI/R Learning até o prazo.
