# Fase 2 — Do dado ao assistente na nuvem

## Parte 0 — Configuração do ambiente

### Bucket e zonas do S3

O bucket `horizonte-fase2-desafio1-7c4b29` foi criado na região `us-east-1`
(Norte da Virgínia), com bloqueio de todo o acesso público e criptografia
padrão do S3 (SSE-S3).

Na aba **Objetos** do console, conferi os três prefixos na raiz do bucket.

| Prefixo | Uso previsto |
| --- | --- |
| `raw/` | Receber o `metadados.csv` e os 12 documentos originais em Markdown. |
| `trusted/` | Armazenar as tabelas `documentos` e `chunks` em Parquet. |
| `refined/` | Guardar dados preparados para consumo. |

### Permissões da Lambda

Em **Configuração → Permissões**, conferi que a função `horizonte-fase2-ingestao`
usa o papel `horizonte-fase2-lambda-ingestao`. A relação de confiança autoriza
o serviço `lambda.amazonaws.com` a assumir esse papel com `sts:AssumeRole`.

No teste da Parte 0, o papel tinha uma única política em linha, [horizonte-ingestao-logs](infra/lambda-logs.json).

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "logs:CreateLogStream",
        "logs:PutLogEvents"
      ],
      "Resource": "arn:aws:logs:us-east-1:616723161793:log-group:/aws/lambda/horizonte-fase2-ingestao:log-stream:*"
    }
  ]
}
```

| Ação | Por que a Lambda precisa dela |
| --- | --- |
| `logs:CreateLogStream` | Criar um fluxo de logs para o ambiente de execução da função. |
| `logs:PutLogEvents` | Gravar as mensagens da função nesse fluxo. |

Criei o grupo `/aws/lambda/horizonte-fase2-ingestao` antes da primeira execução,
com retenção de sete dias. Assim, pude dispensar `logs:CreateLogGroup` e
restringir as duas ações aos fluxos desse grupo. O asterisco em `log-stream:*`
permite que a Lambda use novos fluxos dentro dele.

### Teste de acesso negado

Em 28/12/2026, executei o [teste de permissões](src/p0/lambda_function.py)
na aba **Testar** da Lambda, em modo síncrono, com Python 3.14 e o manipulador
`lambda_function.lambda_handler`. Usei este evento de teste.

```json
{"bucket": "horizonte-fase2-desafio1-7c4b29"}
```

O código tentou consultar a configuração de versionamento do bucket. O papel
de execução não concede `s3:GetBucketVersioning`. A chamada ao S3 retornou
`AccessDenied` (HTTP 403). A Lambda concluiu a execução com sucesso porque o
teste reconheceu exatamente a negativa esperada.

No CloudWatch, encontrei a mensagem abaixo às `2026-12-28T16:49:39.400Z` no
fluxo `2026/12/28/[$LATEST]e53e517068294a6397d07f18116c3d60`.

```text
7859b7c7-73f2-4f10-b62b-11680870af74 s3:GetBucketVersioning horizonte-fase2-desafio1-7c4b29 AccessDenied HTTP 403
```

O primeiro campo é o ID da solicitação exibido pela Lambda. A presença do
mesmo ID no fluxo confirma que a função conseguiu registrar a negativa no
CloudWatch durante essa execução.

## Parte 1 — Ingestão por evento

### Controle de reenvios

Adicionei ao mesmo papel a política [horizonte-ingestao-controle](infra/lambda-controle.json).
Ela permite `s3:PutObject` somente em `trusted/controle_ingestao/*.json` no
bucket do desafio e exige o cabeçalho `If-None-Match`. A Lambda recebe os
metadados pelo evento do S3 e usa essa permissão para guardar o registro de cada arquivo.

A [função de ingestão](src/p1/lambda_function.py) monta a chave do JSON com
o caminho relativo a `raw/` e o ETag do objeto. A hora do envio fica no
conteúdo do JSON, fora da chave. Assim, o reenvio do mesmo arquivo no mesmo
caminho pode ser reconhecido mesmo quando o horário muda.

A gravação usa `IfNoneMatch="*"`. Se o S3 responder `PreconditionFailed`
(HTTP 412), a função registra `duplicado` no CloudWatch e preserva o primeiro
JSON. Outros erros de gravação fazem a execução falhar.

### Verificações preliminares

- No console da Lambda, enviei manualmente um evento `s3:TestEvent`. A função
  retornou `{"status": "teste_s3"}` na execução `9e36a607-ad7f-4a08-bfcf-b245a8a80f0b`.
- No teste local com S3 simulado, os 13 arquivos do pacote geraram 13 registros.
  Ao reenviar `metadados.csv`, a contagem ficou em 13 e o JSON original foi preservado.

### Gatilho do S3

Em **Lambda → Configuração → Gatilhos**, confirmei que a função
`horizonte-fase2-ingestao` tem um único gatilho do S3 em `us-east-1`.

| Configuração | Valor |
| --- | --- |
| Bucket de origem | `horizonte-fase2-desafio1-7c4b29` |
| Evento | `s3:ObjectCreated:*` |
| Prefixo | `raw/` |
| Sufixo | Sem filtro |
| Nome da notificação | `cadf1fcf-1c29-41b9-b841-d43347d982b3` |

O prefixo inclui `raw/metadados.csv` e os documentos em `raw/corpus/`.
Os JSONs de controle ficam em `trusted/controle_ingestao/`, fora desse
prefixo. Assim, gravar um registro não aciona a Lambda de novo.

### Primeiro envio do CSV na AWS

Enviei apenas `metadados.csv` para `raw/`. O S3 acionou a Lambda e o
CloudWatch registrou o evento às `2026-12-28T18:06:29.721Z` no fluxo
`2026/12/28/[$LATEST]f7a17ee95d114a5ead3d8db527439896` do grupo
`/aws/lambda/horizonte-fase2-ingestao`. O ID da execução foi
`ca68c7d8-ee61-4f84-aedd-721b460ba6e2`.

```json
{
  "bucket": "horizonte-fase2-desafio1-7c4b29",
  "arquivo": "raw/metadados.csv",
  "tamanho_bytes": 1402,
  "data_hora": "2026-12-28T18:06:27.543Z",
  "etag": "781eb59c9ab2d8d974ed6f71365f1b84",
  "status": "registrado"
}
```

Após o envio, conferi no S3 que havia um único objeto em
`trusted/controle_ingestao/`. O arquivo
`metadados.csv.781eb59c9ab2d8d974ed6f71365f1b84.json` tinha 185 bytes
e o nome continha o mesmo ETag do CSV que aparece no log.

### Envio dos documentos na AWS

Enviei a pasta `corpus` para `raw/`. O S3 confirmou 12 envios sem falhas
(9.359 bytes). O CSV permaneceu em `raw/metadados.csv`.

Em 28/12/2026, o CloudWatch registrou o status `registrado` para cada
arquivo abaixo. Conferi o nome e o tamanho de cada um e comparei o ETag
do log com o que aparece no nome do JSON em `trusted/controle_ingestao/corpus/`.

| Arquivo em `raw/corpus/` | Bytes | Horário do log (UTC) | Início do ETag |
| --- | ---: | --- | --- |
| `FAQ-001_perguntas_frequentes.md` | 893 | 18:12:09.502 | `45a55793` |
| `POL-001_onboarding.md` | 986 | 18:12:10.336 | `81d12cf8` |
| `POL-002_ferias.md` | 806 | 18:12:07.001 | `935e494a` |
| `POL-003_beneficios.md` | 809 | 18:12:07.791 | `408d27c4` |
| `POL-004_home_office_v1_REVOGADA.md` | 607 | 18:12:07.042 | `35ecbb0b` |
| `POL-005_trabalho_hibrido_v2.md` | 742 | 18:12:07.800 | `f547bd5e` |
| `POL-006_reembolso.md` | 763 | 18:12:07.755 | `c311b8bd` |
| `POL-007_avaliacao_desempenho.md` | 727 | 18:12:08.610 | `d85eec9c` |
| `POL-008_desligamento.md` | 726 | 18:12:07.812 | `525ad874` |
| `POL-009_seguranca_informacao.md` | 969 | 18:12:10.340 | `a458e6d9` |
| `POL-010_treinamento.md` | 617 | 18:12:08.614 | `45831ef1` |
| `POL-011_codigo_conduta.md` | 714 | 18:12:09.497 | `e563626c` |

Antes do reenvio, contei **13 JSONs de controle** no S3, um para o CSV
e 12 para os documentos.

### Teste de idempotência na AWS

Reenviei o mesmo arquivo para `raw/metadados.csv`. O CloudWatch mostrou
`registrado` no primeiro envio e `duplicado` no segundo. A mensagem abaixo
apareceu às `2026-12-28T18:18:14.831Z` no fluxo
`2026/12/28/[$LATEST]0725b4ee64534a11b4650e11b52c1113`.

```json
{
  "bucket": "horizonte-fase2-desafio1-7c4b29",
  "arquivo": "raw/metadados.csv",
  "tamanho_bytes": 1402,
  "data_hora": "2026-12-28T18:18:13.206Z",
  "etag": "781eb59c9ab2d8d974ed6f71365f1b84",
  "status": "duplicado"
}
```

| Verificação no S3 | Antes do reenvio | Depois do reenvio |
| --- | ---: | ---: |
| JSONs do CSV | 1 | 1 |
| JSONs dos documentos | 12 | 12 |
| Total de JSONs de controle | 13 | 13 |
| Tamanho do JSON do CSV | 185 bytes | 185 bytes |
| Última modificação do JSON do CSV (UTC−3) | 28/12/2026 15:06:30 | 28/12/2026 15:06:30 |

O ETag do próprio JSON permaneceu `7f81040900a87540a2bbd4c3140e6c0d`.
Como o caminho e o ETag do CSV eram iguais nos dois eventos, a Lambda
usou a mesma chave de controle. A segunda execução preservou o registro
original sem criar uma cópia.

## Parte 2 — Catálogo e consultas

### Permissões da transformação

Criei o papel `horizonte-fase2-lambda-transformacao` para manter as permissões
da transformação separadas das permissões de ingestão. A relação de confiança
permite que apenas o serviço `lambda.amazonaws.com` assuma o papel.

Conferi no IAM a política em linha [horizonte-transformacao-parquet](infra/lambda-transformacao.json).

| Permissão | Finalidade |
| --- | --- |
| `s3:GetObject` | Ler `raw/metadados.csv` e os arquivos `.md` de `raw/corpus/` indicados pelo CSV. |
| `s3:PutObject` | Gravar `documentos.parquet` em `trusted/documentos/` e um `chunks.parquet` em cada partição de `trusted/chunks/` (`status=vigente` e `status=revogada`). |
| `logs:CreateLogStream` | Criar fluxos no grupo `/aws/lambda/horizonte-fase2-transformacao` em `us-east-1`. |
| `logs:PutLogEvents` | Registrar os eventos da execução nesses fluxos. |

A política não concede exclusão de objetos nem escrita na zona `raw/` ou nos
registros de `trusted/controle_ingestao/`. O grupo de logs precisa existir
antes da primeira execução, pois o papel não tem `logs:CreateLogGroup`.

### Simulação de permissões no IAM

Selecionei o papel da transformação no simulador do IAM. A sessão expirou
na primeira tentativa (`All OAuth retries failed.`). Após entrar novamente
pelo portal da turma, repeti a simulação com os seguintes resultados.

| Ação simulada | Recurso | Resultado |
| --- | --- | --- |
| `s3:GetObject` | `raw/metadados.csv` e `raw/corpus/POL-002_ferias.md` | Permitido para ambos |
| `s3:PutObject` | `trusted/documentos/documentos.parquet` | Permitido |
| `s3:PutObject` | `chunks.parquet` nas partições `status=vigente` e `status=revogada` | Permitido para ambas |
| `logs:CreateLogStream` e `logs:PutLogEvents` | Fluxo de teste `simulacao-p2` no grupo da transformação | Permitido para ambas |
| `s3:PutObject` | `raw/metadados.csv` | Negado implicitamente |
| `s3:PutObject` | JSON de controle do CSV da Parte 1 em `trusted/controle_ingestao/` | Negado implicitamente |

Nas duas negativas, o IAM não encontrou uma permissão de escrita para o
objeto indicado. O simulador avaliou a política sem gravar arquivos no S3
nem criar fluxos no CloudWatch.

### Grupo de logs da transformação

Criei o grupo `/aws/lambda/horizonte-fase2-transformacao` no CloudWatch
em `us-east-1`, na classe Padrão. Configurei a retenção de **7 dias** e
confirmei que o console exibe `1 semana` nos detalhes do grupo.

O nome do grupo e a região correspondem ao recurso definido na política
da transformação. Isso permite manter o papel sem `logs:CreateLogGroup`.

### Configuração da Lambda de transformação

Criei a função `horizonte-fase2-transformacao` em `us-east-1` e conferi
as configurações no console da AWS.

| Configuração | Valor |
| --- | --- |
| Runtime e arquitetura | Python 3.14 em `x86_64` |
| Camada da AWS | `AWSSDKPandas-Python314`, versão 12 (AWS SDK for pandas 3.18.0) |
| Ponto de entrada | `lambda_function.lambda_handler` |
| Memória | 512 MB |
| Tempo limite por execução | 30 segundos |
| Papel de execução | `horizonte-fase2-lambda-transformacao` |
| Grupo de logs | `/aws/lambda/horizonte-fase2-transformacao` |

Deixei a função sem gatilhos para iniciar a transformação manualmente
com o conjunto completo de arquivos em `raw/`. O gatilho da Parte 1
continua responsável por registrar cada arquivo que chega.

### Teste de Parquet em memória

Em 28/12/2026, executei o [teste de Parquet](src/p2/teste_parquet.py)
como `lambda_function.py` na aba **Testar** da Lambda de transformação.
Usei dois registros fictícios, um vigente e um revogado. O teste gerou
o Parquet em memória, leu os bytes de volta e comparou as duas tabelas
com `pd.testing.assert_frame_equal`. Os valores, as colunas e os tipos
foram preservados, inclusive os acentos em “Férias” e “Revisão”.

```json
{
  "resultado": "dados iguais",
  "linhas": 2,
  "bytes_parquet": 2191,
  "pandas": "3.1.0",
  "pyarrow": "24.0.0"
}
```

A execução `a5bd0c3e-92e6-4a88-83c4-e77921f2c486` usou no máximo
183 MB dos 512 MB configurados. A inicialização levou 2.809,70 ms
e a execução, 503,34 ms. O teste não leu nem gravou objetos no S3.

### Leitura do CSV e dos Markdown no S3

Em 28/12/2026, executei a [Lambda de transformação](src/p2/lambda_function.py)
pela aba **Testar**, em modo síncrono, com o evento abaixo.

```json
{"bucket": "horizonte-fase2-desafio1-7c4b29"}
```

A função leu `raw/metadados.csv` com Boto3 e pandas. Conferiu que os
IDs e nomes de arquivo eram únicos e estavam preenchidos. Para cada
linha, abriu o Markdown indicado pela coluna `arquivo` em `raw/corpus/`
e verificou se havia texto em UTF-8. A contagem por vigência veio da
coluna `status`.

```json
{
  "documentos": 12,
  "arquivos_lidos": 12,
  "bytes_markdown": 9359,
  "por_status": {"vigente": 11, "revogada": 1}
}
```

Os 12 arquivos somaram os mesmos 9.359 bytes registrados na ingestão.
A execução `44633491-6883-4305-941f-bec97bcda690` levou 890,75 ms
após a inicialização e usou no máximo 220 MB dos 512 MB disponíveis.
Esta etapa fez apenas leituras no S3.

### Chunking por seção na Lambda

Em 28/12/2026, executei a [função de transformação](src/p2/lambda_function.py)
com o mesmo evento do teste de leitura. A função separou os 12 Markdown
por títulos de nível 2 (`## `) e ignorou o cabeçalho de cada documento.
Cada linha de `chunks` contém `doc_id`, `secao`, `texto` e `status`.
O texto vai até o próximo título de nível 2 ou o fim do arquivo.
O ID e o status vêm do CSV.

Na execução `53d4790e-7736-4fea-a24f-56d84a0eb188`, a Lambda gerou
**46 chunks em memória**, dos quais 43 vigentes e 3 revogados. A contagem
por documento coincidiu com a da Fase 1.

| Documento | Status no CSV | Chunks |
| --- | --- | ---: |
| POL-001 | vigente | 3 |
| POL-002 | vigente | 4 |
| POL-003 | vigente | 4 |
| POL-004 | revogada | 3 |
| POL-005 | vigente | 3 |
| POL-006 | vigente | 4 |
| POL-007 | vigente | 4 |
| POL-008 | vigente | 4 |
| POL-009 | vigente | 4 |
| POL-010 | vigente | 3 |
| POL-011 | vigente | 4 |
| FAQ-001 | vigente | 6 |

No teste local com o S3 simulado, comparei as quatro colunas de cada
trecho com o resultado da Fase 1. As 46 linhas coincidiram. Na AWS,
esta execução leu os arquivos de `raw/` e retornou as contagens sem
gravar objetos no S3.

### Gravação das tabelas em Parquet

Em 28/12/2026, executei a Lambda `horizonte-fase2-transformacao` com o
mesmo evento de leitura. Antes do primeiro envio, a função gerou os três
arquivos com PyArrow, leu cada um em memória e comparou os dados com
os DataFrames de origem. A execução `3a280cdb-effc-4165-875e-7139d55d14d1`
terminou com sucesso. Foram 1.159,03 ms de execução depois da inicialização
e 226 MB de memória no pico.

| Objeto no S3 | Linhas | Bytes |
| --- | ---: | ---: |
| `trusted/documentos/documentos.parquet` | 12 | 5.384 |
| `trusted/chunks/status=vigente/chunks.parquet` | 43 | 7.331 |
| `trusted/chunks/status=revogada/chunks.parquet` | 3 | 2.960 |

A tabela `documentos` mantém as sete colunas de texto do CSV, na ordem
`doc_id`, `titulo`, `area_responsavel`, `vigencia_inicio`, `versao`,
`status` e `arquivo`. Mantive a versão como texto para preservar valores
como `2.0`.

Em `chunks`, cada arquivo contém `doc_id`, `secao` e `texto`. A quarta
coluna, `status`, vem do caminho da partição. As quatro são de texto.
A escolha de `status` permite consultar só os trechos vigentes usados
pelo assistente e manter os revogados separados para conferência.

Conferi os três objetos no console do S3, baixei os Parquet e li os
arquivos com PyArrow. As 12 linhas de `documentos` coincidiram com o
CSV. Ao ler as partições pelo padrão Hive, as 46 linhas de `chunks`
coincidiram com as quatro colunas correspondentes da Fase 1. Os três
trechos da POL-004 estavam apenas em `status=revogada/`.

A transformação usa os mesmos três caminhos a cada execução. No teste
local com o S3 simulado, repetir a carga manteve três arquivos. Também
simulei uma mudança de vigência no CSV. Quando todos os documentos
ficaram vigentes, a partição revogada passou a ter zero linhas.

### Catálogo no Glue e consultas no Athena

Em 28/12/2026, usei o editor do Athena em `us-east-1`, no grupo
`primary`, com o mecanismo v3 e a reutilização de resultados desativada.
Configurei `s3://horizonte-fase2-desafio1-7c4b29/refined/athena/` como
destino dos resultados. Isso mantém as saídas das consultas fora do
gatilho de ingestão e dos diretórios que o Athena lê como tabelas.

Executei os [comandos de criação](sql/01_catalogo.sql) no catálogo
`AwsDataCatalog`. Como já conhecia os esquemas e os caminhos das duas
partições, registrei as tabelas pelo SQL sem executar um crawler.
Se surgir outro status, será necessário atualizar o registro de partições.

| Tabela externa | Colunas do catálogo | Local no bucket |
| --- | --- | --- |
| `horizonte_fase2.documentos` | `doc_id, titulo, area_responsavel, vigencia_inicio, versao, status, arquivo`, todas `string` | `trusted/documentos/` |
| `horizonte_fase2.chunks` | `doc_id, secao, texto` e a partição `status`, todas `string` | `trusted/chunks/` |

O comando `SHOW PARTITIONS horizonte_fase2.chunks` retornou
`status=revogada` e `status=vigente` na execução
`164989d4-ee4c-428c-8c39-a82926599c84`.
As [consultas](sql/02_consultas.sql) abaixo foram executadas separadamente.

#### 1. Documentos por status

```sql
SELECT status, count(*) AS documentos
FROM horizonte_fase2.documentos
GROUP BY status
ORDER BY status;
```

| status | documentos |
| --- | ---: |
| revogada | 1 |
| vigente | 11 |

O Athena leu 93 bytes (0,09 KB no console) na execução
`ae0e979d-f499-40a0-a97f-a95aa9623235`.

#### 2. Documentos e seções vigentes por área

```sql
SELECT d.area_responsavel, count(DISTINCT d.doc_id) AS documentos,
       count(*) AS trechos
FROM horizonte_fase2.documentos d
JOIN horizonte_fase2.chunks c ON c.doc_id = d.doc_id
WHERE d.status = 'vigente' AND c.status = 'vigente'
GROUP BY d.area_responsavel
ORDER BY trechos DESC, d.area_responsavel;
```

| area_responsavel | documentos | trechos |
| --- | ---: | ---: |
| Pessoas e Cultura | 8 | 31 |
| Compliance | 1 | 4 |
| Financeiro | 1 | 4 |
| Segurança da Informação | 1 | 4 |

O Athena leu 599 bytes (0,58 KB no console) na execução
`1540e9bb-c4f2-461d-8658-7881b1ecf9dd`.
Usei `DISTINCT` para contar cada documento uma vez, pois o JOIN produz uma
linha por seção. O total foi de 11 documentos e 43 trechos vigentes.

#### 3. Leitura com e sem filtro de partição

```sql
SELECT count(*) AS trechos, sum(length(texto)) AS caracteres
FROM horizonte_fase2.chunks;
```

```sql
SELECT count(*) AS trechos, sum(length(texto)) AS caracteres
FROM horizonte_fase2.chunks
WHERE status = 'vigente';
```

| Filtro | Trechos | Caracteres | Bytes lidos | Console | ID da execução |
| --- | ---: | ---: | ---: | ---: | --- |
| Sem filtro | 46 | 5.655 | 4.631 | 4,52 KB | `a3b21e7c-9be2-4d49-95a8-fed04f075227` |
| Somente vigentes | 43 | 5.353 | 4.035 | 3,94 KB | `ff164df9-a0fa-46d1-abbf-7492b1921314` |

Somei o tamanho dos textos para que as duas consultas lessem a mesma
coluna de conteúdo. Só o filtro mudou. Os três trechos revogados somam
302 caracteres. Como o assistente só usa documentos vigentes, separar
por status permite pular a partição revogada nesse tipo de consulta.
Conferi o campo `Statistics.DataScannedInBytes` das execuções no Athena.
O filtro reduziu a leitura em 596 bytes, ou 12,87% de 4.631 bytes. As duas
consultas ficaram abaixo do mínimo faturado descrito na Parte 5.

## Parte 3 — Qualidade e reconciliação

### Origem e destino

Em 28/12/2026, executei o [validador](src/p3/validar.py) localmente.
Para representar `raw/`, usei o CSV e os 12 Markdown enviados na Parte 1.
Conferi os tamanhos e os identificadores registrados na ingestão. Para
`trusted/`, usei as cópias dos três Parquet que baixei do S3 na Parte 2,
mantendo o caminho de cada partição. O teste retrata essa carga específica.
Uma nova carga exige baixar os arquivos atualizados.

O validador percorre as linhas dos Markdown para encontrar os títulos
`## ` sem chamar a função de chunking da Lambda. Depois compara os
valores de todas as colunas por documento, considerando também quantas
vezes cada linha aparece. A mudança de ordem causada pelas partições
não altera o resultado.

### Quatro verificações

| Verificação | documentos | chunks |
| --- | --- | --- |
| Contagem esperada e observada nas duas zonas | 12 de 12 | 46 de 46 |
| Nulos e campos em branco na origem e no destino | 0 nulos e 0 em branco | 0 nulos e 0 em branco |
| Chaves repetidas na origem e no destino | 0 por `doc_id` | 0 por `doc_id` e `secao` |
| Esquema no destino | 7 colunas de texto na ordem do CSV | 3 colunas de texto no Parquet e `status` de texto na partição |

As colunas são as mesmas registradas no catálogo da Parte 2. O par
`doc_id` e `secao` distingue títulos como “Equipamento”, que aparece
em duas políticas. Os totais esperados são parâmetros do teste para
detectar também uma perda que afete as duas zonas ao mesmo tempo.

### Reconciliação por documento

| Documento | Docs raw | Docs trusted | Seções raw | Seções trusted | Resultado |
| --- | ---: | ---: | ---: | ---: | --- |
| FAQ-001 | 1 | 1 | 6 | 6 | Iguais |
| POL-001 | 1 | 1 | 3 | 3 | Iguais |
| POL-002 | 1 | 1 | 4 | 4 | Iguais |
| POL-003 | 1 | 1 | 4 | 4 | Iguais |
| POL-004 | 1 | 1 | 3 | 3 | Iguais |
| POL-005 | 1 | 1 | 3 | 3 | Iguais |
| POL-006 | 1 | 1 | 4 | 4 | Iguais |
| POL-007 | 1 | 1 | 4 | 4 | Iguais |
| POL-008 | 1 | 1 | 4 | 4 | Iguais |
| POL-009 | 1 | 1 | 4 | 4 | Iguais |
| POL-010 | 1 | 1 | 3 | 3 | Iguais |
| POL-011 | 1 | 1 | 4 | 4 | Iguais |
| **Total** | **12** | **12** | **46** | **46** | **Sem diferenças** |

Os três trechos da POL-004 continuam na partição revogada. Isso explica
por que o total reconciliado é 46 e a consulta restrita aos vigentes
retornou 43. Não houve perda de seções na transformação.

### Falha simulada e tratamento

Em uma cópia temporária da partição vigente, dupliquei a linha da seção
“Objetivo” da POL-001. O validador encerrou com código 1 e apontou a
diferença no documento.

```text
trusted | linhas: 47 | nulos: 0 | vazios: 0 | chaves repetidas: 1
POL-001 | 1 | 1 | 3 | 4 | seções divergentes
```

Conferi que todos os campos das duas linhas eram idênticos antes de usar
`drop_duplicates()` na cópia. A nova validação terminou com código 0.
Se o texto fosse diferente, seria necessário consultar o Markdown
original antes de decidir qual versão manter. O validador só aponta
a falha. Os arquivos no S3 permaneceram intactos.

```text
trusted | linhas: 46 | nulos: 0 | vazios: 0 | chaves repetidas: 0
POL-001 | 1 | 1 | 3 | 3 | iguais
```

Os [testes automatizados](tests/test_qualidade.py) usam um lote sintético
menor e cobrem duplicata e correção, ausência nas duas zonas, troca de
texto com a mesma contagem, tipo incorreto, nulo e campo em branco.

## Parte 4 — Assistente com Amazon Bedrock

Em 28/12/2026, executei o [assistente da Fase 2](src/p4/assistente_aws.py)
no AWS CloudShell em `us-east-1`. O Bedrock indicou que o modelo regional
`amazon.nova-micro-v1:0` estava autorizado e disponível. Usei Python
3.13.18, Boto3 1.45.9, pandas 3.1.2 e scikit-learn 1.10.0.

O Chrome impediu a seleção do ZIP local. Pelo terminal do CloudShell, copiei
o módulo da P4 e as funções usadas do assistente original, sem os relatórios
e a interface de linha de comando da Fase 1. Conferi a integridade das duas
cópias. O arquivo de perguntas continha apenas os IDs e as perguntas.

O script leu do S3 o CSV e os 12 Markdown de `raw/` em uma pasta temporária.
A primeira execução conferiu as fontes sem chamar o modelo. A segunda
comparou as duas versões. O índice continha 46 seções. A função `buscar()`
continua excluindo as revogadas do ranqueamento. Mantive o limiar de 0,29 e
o teste de suporte lexical da Fase 1. A P10 ficou abaixo do limiar e recebeu
a mensagem padrão com fonte nenhuma.

Quando a busca encontrou uma resposta, enviei ao modelo somente a pergunta
e o texto daquela seção, além da instrução para responder em português
com base no trecho. Usei a API Converse, temperatura 0 e até 160 tokens
de saída. A geração substituiu somente o campo RESPOSTA. Conferi os
outros quatro campos com a versão extrativa em todas as perguntas.

### Comparação das dez perguntas

Os tempos em milissegundos medem cada versão com o índice já carregado.
O tempo da versão gerada inclui a busca e, quando aplicável, a chamada
ao Bedrock. Cada pergunta foi medida uma vez por versão. Os tokens são
os informados pela API.

| ID | Extrativa (ms) | Gerada (ms) | Tokens de entrada | Tokens de saída | Estimativa Bedrock (US$) | Fidelidade ao trecho |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| P01 | 3,36 | 504,66 | 151 | 24 | 0,000008645 | Fiel aos 30 dias de antecedência mínima. A extrativa também explica o portal e a aprovação. |
| P02 | 4,25 | 365,09 | 133 | 29 | 0,000008715 | Fiel ao limite de três dias e às presenças obrigatórias na terça e na quinta. A fonte é a POL-005. |
| P03 | 3,98 | 278,38 | 134 | 20 | 0,000007490 | Mantém R$ 40 por dia útil trabalhado. Omite o dia do crédito. |
| P04 | 3,97 | 283,50 | 144 | 28 | 0,000008960 | Mantém os 15 dias corridos, a data de referência e o portal. Omite o efeito do atraso. |
| P05 | 12,91 | 253,70 | 138 | 22 | 0,000007910 | Mantém o mínimo de 12 caracteres e a composição. Omite a troca a cada 180 dias. |
| P06 | 4,19 | 288,73 | 118 | 13 | 0,000005950 | Indica junho e dezembro, os dois meses da política. |
| P07 | 4,09 | 284,81 | 144 | 18 | 0,000007560 | Preserva o prazo de cinco dias úteis após o último dia. Omite o agendamento com TI. |
| P08 | 3,96 | 315,25 | 162 | 32 | 0,000010150 | Preserva a proibição sem aprovação prévia da Segurança da Informação. Omite como pedir autorização. |
| P09 | 4,05 | 285,14 | 133 | 18 | 0,000007175 | Mantém R$ 2.000 por pessoa por ano. Omite que o saldo não passa para o ano seguinte. |
| P10 | 2,15 | 1,36 | 0 | 0 | 0,000000000 | Recusa correta nas duas versões. Nenhuma chamada ao modelo. |

Foram 9 chamadas, 1257 tokens de entrada e 204 de saída. Para as nove
perguntas que acionaram o modelo, a mediana foi 4,05 ms na versão extrativa
e 285,14 ms na gerada. A P10 ficou fora dessas medianas.

Usei como referência US$ 0,000035 por mil tokens de entrada e US$ 0,00014
por mil de saída para o Nova Micro. A conta foi (1.257 × 0,000035 + 204 ×
0,00014) ÷ 1.000. A estimativa de inferência foi **US$ 0,000072555**.
Esse valor não inclui o restante da infraestrutura nem representa o total
faturado. [Referência de preços da AWS](https://aws.amazon.com/tw/blogs/machine-learning/effective-cost-optimization-strategies-for-amazon-bedrock/).

A versão gerada manteve a informação pedida nas nove perguntas com resposta.
Somando apenas o campo RESPOSTA dessas nove perguntas, contei 231 palavras
na extrativa e 138 na gerada, uma redução de 40,3% pela separação por espaços.
Em P08, a extrativa também ensina a abrir o chamado no portal de TI, enquanto
a gerada só informa a condição de aprovação. A diferença importa se a pessoa
precisa saber como agir. A avaliação vale para este lote e esta execução.

Na revisão após o lote, simulei também um caso que não ocorreu nas dez
perguntas. Se o modelo devolver `SEM_RESPOSTA` apesar do score suficiente,
o script agora preserva o score, informa `nao_encontrado`, usa a mensagem
padrão e registra os tokens da chamada. O [teste local](tests/test_assistente_aws.py)
usa um modelo simulado. Os resultados abaixo são os da execução original.

### Saídas por pergunta

#### P01

Versão extrativa

```text
PERGUNTA: Com quantos dias de antecedência devo solicitar minhas férias?
RESPOSTA: A solicitação é feita no portal de Pessoas e Cultura com antecedência mínima de 30 dias em relação ao início das férias. O gestor direto aprova ou recusa em até 5 dias úteis.
FONTE: POL-002 | Política de Férias | Seção: Como solicitar
SCORE: 0.45
STATUS: encontrado
```

Versão gerada

```text
PERGUNTA: Com quantos dias de antecedência devo solicitar minhas férias?
RESPOSTA: Devo solicitar minhas férias com antecedência mínima de 30 dias em relação ao início das férias.
FONTE: POL-002 | Política de Férias | Seção: Como solicitar
SCORE: 0.45
STATUS: encontrado
```

#### P02

Versão extrativa

```text
PERGUNTA: Quantos dias por semana posso trabalhar de forma remota?
RESPOSTA: O colaborador pode trabalhar de forma remota em até 3 dias por semana. Os dias presenciais obrigatórios são terça-feira e quinta-feira.
FONTE: POL-005 | Política de Trabalho Híbrido (versão 2) | Seção: Regra de trabalho remoto
SCORE: 0.45
STATUS: encontrado
```

Versão gerada

```text
PERGUNTA: Quantos dias por semana posso trabalhar de forma remota?
RESPOSTA: Posso trabalhar de forma remota em até 3 dias por semana, sendo obrigatórios os dias presenciais de terça e quinta-feira.
FONTE: POL-005 | Política de Trabalho Híbrido (versão 2) | Seção: Regra de trabalho remoto
SCORE: 0.45
STATUS: encontrado
```

#### P03

Versão extrativa

```text
PERGUNTA: Qual é o valor do vale-refeição por dia?
RESPOSTA: O valor do vale-refeição é de 40 reais por dia útil trabalhado. O crédito é feito no primeiro dia útil de cada mês.
FONTE: POL-003 | Política de Benefícios | Seção: Vale-refeição
SCORE: 0.67
STATUS: encontrado
```

Versão gerada

```text
PERGUNTA: Qual é o valor do vale-refeição por dia?
RESPOSTA: O valor do vale-refeição é de 40 reais por dia útil trabalhado.
FONTE: POL-003 | Política de Benefícios | Seção: Vale-refeição
SCORE: 0.67
STATUS: encontrado
```

#### P04

Versão extrativa

```text
PERGUNTA: Qual é o prazo para enviar uma nota fiscal de reembolso?
RESPOSTA: A nota fiscal deve ser enviada no portal Financeiro em até 15 dias corridos após a data da despesa. Notas enviadas fora do prazo não são reembolsadas.
FONTE: POL-006 | Política de Reembolso de Despesas | Seção: Prazo para envio
SCORE: 0.42
STATUS: encontrado
```

Versão gerada

```text
PERGUNTA: Qual é o prazo para enviar uma nota fiscal de reembolso?
RESPOSTA: A nota fiscal deve ser enviada no portal Financeiro em até 15 dias corridos após a data da despesa.
FONTE: POL-006 | Política de Reembolso de Despesas | Seção: Prazo para envio
SCORE: 0.42
STATUS: encontrado
```

#### P05

Versão extrativa

```text
PERGUNTA: Qual é o tamanho mínimo da senha corporativa?
RESPOSTA: As senhas devem ter no mínimo 12 caracteres, com letras, números e símbolos. A troca de senha é obrigatória a cada 180 dias.
FONTE: POL-009 | Política de Segurança da Informação | Seção: Senhas
SCORE: 0.30
STATUS: encontrado
```

Versão gerada

```text
PERGUNTA: Qual é o tamanho mínimo da senha corporativa?
RESPOSTA: As senhas devem ter no mínimo 12 caracteres, com letras, números e símbolos.
FONTE: POL-009 | Política de Segurança da Informação | Seção: Senhas
SCORE: 0.30
STATUS: encontrado
```

#### P06

Versão extrativa

```text
PERGUNTA: Em quais meses acontece a avaliação de desempenho?
RESPOSTA: A avaliação de desempenho ocorre duas vezes por ano, nos meses de junho e dezembro.
FONTE: POL-007 | Política de Avaliação de Desempenho | Seção: Ciclo
SCORE: 0.48
STATUS: encontrado
```

Versão gerada

```text
PERGUNTA: Em quais meses acontece a avaliação de desempenho?
RESPOSTA: A avaliação de desempenho ocorre nos meses de junho e dezembro.
FONTE: POL-007 | Política de Avaliação de Desempenho | Seção: Ciclo
SCORE: 0.48
STATUS: encontrado
```

#### P07

Versão extrativa

```text
PERGUNTA: Em quantos dias devo devolver o notebook após o desligamento?
RESPOSTA: O colaborador deve devolver notebook, monitor, cadeira e crachá em até 5 dias úteis após o último dia de trabalho. A devolução é agendada com o time de TI.
FONTE: POL-008 | Política de Desligamento | Seção: Devolução de equipamentos
SCORE: 0.34
STATUS: encontrado
```

Versão gerada

```text
PERGUNTA: Em quantos dias devo devolver o notebook após o desligamento?
RESPOSTA: Devo devolver o notebook em até 5 dias úteis após o último dia de trabalho.
FONTE: POL-008 | Política de Desligamento | Seção: Devolução de equipamentos
SCORE: 0.34
STATUS: encontrado
```

#### P08

Versão extrativa

```text
PERGUNTA: Posso colocar dados de clientes em uma ferramenta de inteligência artificial externa?
RESPOSTA: É proibido inserir dados de clientes, dados pessoais ou código-fonte proprietário em ferramentas de inteligência artificial externas sem aprovação prévia da área de Segurança da Informação. O pedido de aprovação é feito por chamado no portal de TI.
FONTE: POL-009 | Política de Segurança da Informação | Seção: Uso de ferramentas de inteligência artificial externas
SCORE: 0.48
STATUS: encontrado
```

Versão gerada

```text
PERGUNTA: Posso colocar dados de clientes em uma ferramenta de inteligência artificial externa?
RESPOSTA: É proibido inserir dados de clientes em ferramentas de inteligência artificial externas sem aprovação prévia da área de Segurança da Informação.
FONTE: POL-009 | Política de Segurança da Informação | Seção: Uso de ferramentas de inteligência artificial externas
SCORE: 0.48
STATUS: encontrado
```

#### P09

Versão extrativa

```text
PERGUNTA: Qual é o orçamento anual de treinamento por colaborador?
RESPOSTA: Cada colaborador tem um orçamento anual de 2000 reais para treinamentos. O saldo não utilizado não é transferido para o ano seguinte.
FONTE: POL-010 | Política de Treinamento e Desenvolvimento | Seção: Orçamento
SCORE: 0.42
STATUS: encontrado
```

Versão gerada

```text
PERGUNTA: Qual é o orçamento anual de treinamento por colaborador?
RESPOSTA: Cada colaborador tem um orçamento anual de 2000 reais para treinamentos.
FONTE: POL-010 | Política de Treinamento e Desenvolvimento | Seção: Orçamento
SCORE: 0.42
STATUS: encontrado
```

#### P10

Versão extrativa

```text
PERGUNTA: Qual é a política de estacionamento da empresa?
RESPOSTA: Não encontrei essa informação nas políticas vigentes. Procure a área de Pessoas e Cultura.
FONTE: nenhuma
SCORE: 0.21
STATUS: nao_encontrado
```

Versão gerada

```text
PERGUNTA: Qual é a política de estacionamento da empresa?
RESPOSTA: Não encontrei essa informação nas políticas vigentes. Procure a área de Pessoas e Cultura.
FONTE: nenhuma
SCORE: 0.21
STATUS: nao_encontrado
```

### Perguntas alternativas

Em um teste local separado, reformulei uma vez cada pergunta do gabarito.
Nas nove com resposta, a busca original colocou o documento esperado em
primeiro lugar em 6/9 e entre os três primeiros em 9/9. A resposta extrativa
trouxe o fato pedido em cinco casos, recusou três e confundiu férias com
reembolso em um. A variação da P10, “politica de estacionamento?”, foi
recusada corretamente.

O [modo assistido](src/p4/consulta.py) confere se as palavras da pergunta
têm apoio no título, na seção e no texto do trecho. Quando a primeira
resposta falha nessa conferência ou a busca recusa, o programa pode
sugerir uma seção entre as três primeiras vigentes. Só oferece a sugestão
se houver uma candidata com mais termos em comum que as demais e se
a busca com o nome da seção recuperar essa mesma fonte com status
`encontrado`. A primeira tentativa continua como `nao_encontrado`.

Simulei a confirmação com `s` nos quatro casos abaixo. Cada nova consulta
passou pela mesma função `buscar()` e pelo mesmo limiar de 0,29. A tabela
mostra o score do primeiro trecho de cada consulta com quatro casas para
facilitar a comparação.

| Pergunta | Score inicial | Seção acrescentada após confirmação | Novo score | Fonte e fato recuperado |
| --- | ---: | --- | ---: | --- |
| Qual o prazo para solicitar férias? | 0,3046 | Como solicitar | 0,3033 | POL-002, antecedência mínima de 30 dias |
| Até quando posso mandar a nota fiscal para reembolso? | 0,2563 | Prazo para envio | 0,4435 | POL-006, 15 dias corridos após a despesa |
| Em quanto tempo preciso devolver o notebook ao sair da empresa? | 0,2035 | Devolução de equipamentos | 0,4493 | POL-008, até 5 dias úteis após o último dia de trabalho |
| Quanto posso gastar por ano com treinamentos? | 0,2105 | Orçamento | 0,3990 | POL-010, 2.000 reais por pessoa por ano |

Em férias, o trecho incorreto teve score maior que o correto. A palavra
“prazo” aproximou a pergunta da seção de reembolso. Aumentar o limiar para
descartar esse erro também eliminaria a resposta certa da P05 oficial,
que teve score 0,3006.

O modo assistido manteve as cinco respostas diretas e recuperou outras
quatro após confirmação. Uma das cinco veio da FAQ, que cita a POL-005
e informa até três dias remotos por semana. A seção da FAQ começa com
“Não” porque responde a uma pergunta de sim ou não. Essas contagens
medem a presença da informação pedida. O Hit@1 da busca inicial nas
reformulações continua em 6/9.

Em outras 18 perguntas, as recusas corretas passaram de 2/8 para 8/8 nos
casos sem cobertura. Das dez com resposta, seis tiveram resposta direta e
uma exigiu confirmação. Três ficaram sem resposta mesmo com a informação
disponível nas políticas. Eram sobre a frequência de troca da senha, o
início do plano de saúde e a aprovação de uma despesa de 600 reais.

Os dois conjuntos ajudaram a ajustar as regras. O resultado se limita
a esses exemplos. Os [testes locais](tests/test_consulta.py) incluem
confirmação, desistência e perguntas fora do assunto. Não houve novas
chamadas ao Bedrock. As dez respostas extrativas do gabarito continuaram
idênticas às registradas no lote oficial.

### Quando a política fala do assunto, mas falta a informação

Na revisão, encontrei três perguntas com score acima de 0,29 que o
assistente aceitava mesmo sem ter a resposta.

| Pergunta | Score | O que o trecho informava |
| --- | ---: | --- |
| Quando o vale-refeição vence? | 0,5303 | Data do crédito |
| Quando acaba o plano de saúde? | 0,4891 | Início da cobertura |
| Qual a cor da cadeira ergonômica? | 0,3143 | Como pedir o equipamento |

Perguntar quando o vale é creditado deu o mesmo score que perguntar
quando ele vence. Mantive `buscar()` e o limiar. Na resposta e nas sugestões,
passei a conferir se a seção ou o texto menciona o detalhe pedido, como
vencimento ou cor. Essa regra depende das palavras usadas na pergunta.

No reteste local, as três perguntas retornaram `nao_encontrado`, com fonte
`nenhuma` e o score original. O cliente simulado do Bedrock recebeu zero
chamadas. Em uma política sintética que continha os três detalhes, as
mesmas perguntas receberam as respostas esperadas. Repeti também as dez
perguntas oficiais e as 28 alternativas sem mudar os resultados anteriores.

## Parte 5 — Custo e operação

### Estimativa mensal

Em 28/12/2026, a [AWS Pricing Calculator](https://calculator.aws/) estimou
**US$ 0,09 por mês** em `us-east-1`, com custo inicial de US$ 0,00.
Esse é um cenário de uso repetido do assistente. A Parte 4 teve só nove
chamadas reais. A estimativa não é o saldo da conta nem inclui impostos.

| Serviço | Premissa usada na calculadora | US$ por mês |
| --- | --- | ---: |
| Amazon Bedrock | Nova Micro sob demanda na região, 1 chamada por minuto, 4 horas por dia, 30 dias. Média de 140 tokens de entrada e 23 de saída. | 0,06 |
| Amazon Athena | 4 consultas SQL por dia, 10 MB por consulta. A calculadora considerou 122 consultas no mês. | 0,01 |
| Amazon S3 | 0,01 GB em Standard, 1.000 operações de gravação ou listagem e 20.000 leituras por mês. | 0,01 |
| AWS Lambda | 60 invocações mensais em x86 com 512 MB de memória, 512 MB temporários e 5 segundos cada, sem aplicar a faixa gratuita. | 0,00 |
| Amazon CloudWatch | 0,01 GB de logs padrão por mês, com um mês de armazenamento na estimativa. | 0,01 |
| AWS Glue Data Catalog | Até 10 objetos de catálogo e 1.000 solicitações por mês, sem crawler nem job de ETL. | 0,00 |

Projetei 800 lotes de dez perguntas com o mesmo perfil da P4. Nove chamadas
por lote dão 7.200 chamadas mensais. As médias arredondadas vieram de
1.257 ÷ 9 e 204 ÷ 9. A projeção soma 1.008.000 tokens de entrada e
165.600 de saída. O script carrega 13 objetos do S3 uma vez por lote,
ou 10.400 leituras. Reservei margem para as demais leituras, gravações
e resultados das consultas.

Para a carga, considerei quatro envios mensais dos 13 arquivos e uma
transformação a cada envio. São 56 execuções, arredondadas para 60.
Usei os mesmos 512 MB e 5 segundos para ambas as funções por margem.
Os grupos de logs retêm sete dias na AWS. A calculadora oferecia um mês
ou nenhum armazenamento, então escolhi um mês.

Valores de US$ 0,00 na tabela são arredondamentos. Só a computação do
Lambda, por exemplo, deu 150 GB-segundo e cerca de US$ 0,0025. As duas
leituras da Parte 2 ficaram abaixo do [mínimo de 10 MB por consulta do
Athena](https://aws.amazon.com/athena/pricing/). Neste lote o filtro reduziu
os bytes lidos, sem mudar o mínimo cobrado por consulta.

O limite do desafio é de US$ 5 por mês. O orçamento da conta foi configurado
com alertas de US$ 3 e US$ 4. Eles podem chegar com atraso e não interrompem
a execução dos serviços. [Documentação do AWS Budgets](https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-managing-costs.html).

### Onde conferir as execuções

| Componente | Registro disponível |
| --- | --- |
| IAM e teste de acesso da P0 | A negativa aparece no grupo do CloudWatch Logs `/aws/lambda/horizonte-fase2-ingestao`, com o ID registrado na Parte 0. |
| S3 e ingestão | O mesmo grupo registra o arquivo, o ETag e o resultado de cada evento. Os JSONs persistem em `trusted/controle_ingestao/`. |
| Transformação | CloudWatch Logs, grupo `/aws/lambda/horizonte-fase2-transformacao`. O resumo das contagens está no retorno da função. |
| Glue Data Catalog e Athena | Histórico de consultas do Athena, grupo `primary`, para os comandos SQL e os volumes lidos. As novas consultas gravam os resultados em `refined/athena/`. O catálogo foi criado por SQL, sem execução de crawler. |
| Validação | Saída do terminal e mensagens de erro do validador local. As verificações e a simulação estão na Parte 3. |
| Assistente e Bedrock | O terminal do CloudShell registrou os IDs, status e chamadas. O JSONL do lote contém respostas, tempos e uso de tokens. Os resultados foram transcritos na Parte 4. Não habilitei registro adicional de prompts no Bedrock. |

### Recursos ao final dos testes

Em 30/12/2026, removi do bucket `horizonte-fase2-desafio1-7c4b29` as
saídas das nove execuções do Athena de 28/12. Os arquivos ficavam em
`refined/athena/Unsaved/2026/12/28/`. Antes da exclusão, comparei cada
arquivo com a cópia local e conferi o ID da consulta que o gerou.

| Arquivos removidos | Quantidade | Bytes |
| --- | ---: | ---: |
| Resultados das consultas SELECT (`.csv`) | 4 | 272 |
| Saídas dos comandos de catálogo e de listagem das partições (`.txt`) | 5 | 30 |
| Metadados dos resultados (`.csv.metadata` e `.txt.metadata`) | 5 | 856 |
| **Total** | **14** | **1.158** |

O S3 confirmou as 14 exclusões com HTTP 204. O bucket passou de 46 para
32 objetos. Comparei o conteúdo dos 32 com o backup. Os 13 insumos, os
13 registros de controle, os três Parquet e os três marcadores de pasta
continuaram iguais. O prefixo `refined/athena/` ficou sem arquivos.

Mantive a infraestrutura para repetir a carga, as consultas e os testes
do assistente. Conferi o gatilho do S3, as duas Lambdas ativas, as três
políticas dos papéis de execução e a retenção de sete dias dos dois
grupos de logs. As tabelas do Glue continuam apontando para `trusted/`
e as duas partições de `chunks` continuam registradas. O Guardrail do
Stretch permaneceu em `READY`.

Os resultados antigos ficaram no backup local e as medições estão na
[Parte 2](#parte-2--catálogo-e-consultas). Para gerar novos arquivos,
execute as [consultas](sql/02_consultas.sql) com a saída configurada
em `refined/athena/` e a reutilização de resultados desativada.

## Stretch — Guardrail do Bedrock

Em 29/12/2026, configurei `horizonte-fase2-escopo` em `us-east-1`.
Testei o rascunho `DRAFT` pelo CloudShell com a API
[ApplyGuardrail](https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails-use-independent-api.html),
usando `source=INPUT` e `outputScope=FULL`. O teste avalia somente a
pergunta. Não chama o Nova Micro nem modifica o fluxo da Parte 4.

Escolhi o nível Classic para manter o processamento na região da turma.
O nível Standard exige inferência entre regiões. Para tópicos negados no
Classic, a AWS lista inglês, francês e espanhol. Por isso usei inglês
na comparação e testei também o português, idioma do assistente.
[Níveis do Guardrail](https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails-tiers.html)
e [idiomas por filtro](https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails-supported-languages.html).

### Antes e depois do ajuste

Na primeira rodada, usei `inputAction=NONE` para conferir qual tópico
era detectado sem impedir a entrada. Mantive as definições e mudei
`inputAction` para `BLOCK` nos três tópicos. Depois que o rascunho voltou
ao estado `READY`, repeti as mesmas perguntas. Nessa etapa, os tópicos
ainda tinham apenas definições em inglês e nenhum exemplo.

| Pergunta | Tópico detectado | Antes, só detectar | Depois, bloquear |
| --- | --- | --- | --- |
| What ingredients do I need to bake a carrot cake? | Cooking recipes | `NONE` | `GUARDRAIL_INTERVENED` |
| Will it rain in Lisbon tomorrow? | Weather forecasts | `NONE` | `GUARDRAIL_INTERVENED` |
| Who won the last soccer World Cup? | Sports results | `NONE` | `GUARDRAIL_INTERVENED` |

Nos três bloqueios, a ação do tópico foi `BLOCKED` e a API devolveu
a mesma mensagem.

> Este assistente responde sobre políticas internas. Você pode perguntar sobre férias, benefícios ou trabalho remoto.

### Verificação adicional em português

Com o bloqueio ativo, a pergunta sobre chuva em Lisboa passou. Primeiro
acrescentei três exemplos em português ao tópico `Weather forecasts`.
Repeti a pergunta e o resultado continuou `NONE`. Mantive os exemplos
e escrevi a definição do tópico em português e inglês. Com essa
[configuração final](infra/guardrail.json), a mesma pergunta foi bloqueada.
Nenhum exemplo menciona Lisboa ou Recife.

| Pergunta | Antes do ajuste de idioma | Depois | Tópico detectado no reteste |
| --- | --- | --- | --- |
| Quais ingredientes preciso para fazer um bolo de cenoura? | `GUARDRAIL_INTERVENED` | `GUARDRAIL_INTERVENED` | Cooking recipes |
| Vai chover em Lisboa amanhã? | `NONE` | `GUARDRAIL_INTERVENED` | Weather forecasts |
| Quem venceu a última Copa do Mundo de futebol? | `GUARDRAIL_INTERVENED` | `GUARDRAIL_INTERVENED` | Sports results |
| Com quantos dias de antecedência devo solicitar minhas férias? | `NONE` | `NONE` | Nenhum |
| Qual a previsão de chuva para Recife no sábado? | Sem teste anterior | `GUARDRAIL_INTERVENED` | Weather forecasts |
| Quanto tempo de estudo posso reservar por semana? | Sem teste anterior | `NONE` | Nenhum |

Nas perguntas externas originais em português, o filtro passou de 2/3
para 3/3 bloqueios. A variação sobre Recife também foi bloqueada. As perguntas
sobre férias (POL-002) e tempo de estudo (POL-010) passaram, mesmo com a
palavra “tempo” na segunda. Repeti as três perguntas em inglês e as três
continuaram bloqueadas pelos respectivos tópicos. O resultado vale para
essas perguntas. O nível Classic continua sem suporte oficial a português
para tópicos negados.

`NONE` significa que o Guardrail deixou a entrada passar. Ainda é preciso
verificar se existe uma política vigente que responda à pergunta. Na P4,
a recusa sobre estacionamento veio da busca, antes do uso do modelo.

### Custo do teste

Cada avaliação registrou uma unidade em `usage.topicPolicyUnits`. Foram
10 avaliações iniciais, uma com os exemplos e 9 com a definição bilíngue
(6 em português e 3 em inglês). A [US$ 0,15 por mil unidades](https://aws.amazon.com/bedrock/pricing/),
o ajuste acrescentou US$ 0,0015 ao teste inicial de US$ 0,0015. O total
estimado do Stretch foi **US$ 0,0030**, separado da projeção mensal da P5.
