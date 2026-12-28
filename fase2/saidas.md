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

O papel tem uma única política em linha, [horizonte-ingestao-logs](infra/lambda-logs.json).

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
