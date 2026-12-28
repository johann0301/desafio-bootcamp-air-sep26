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
