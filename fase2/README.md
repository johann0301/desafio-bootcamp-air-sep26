# Fase 2 — Do dado ao assistente na nuvem

O S3 recebe o CSV e os documentos da Horizonte Tech. Uma Lambda registra
cada envio e outra transforma o lote completo em Parquet. As tabelas
ficam no Glue Data Catalog e as consultas rodam no Athena, em `us-east-1`.
Os resultados medidos estão em [saidas.md](saidas.md).

## Reproduzir a carga

1. Use a conta da turma e o bucket do projeto. O bucket tem os prefixos
   `raw/`, `trusted/` e `refined/`. Os exemplos de IAM e SQL apontam
   para o bucket original. Se usar um ambiente diferente, ajuste os
   identificadores antes de executar.
2. Confira os [papéis e grupos de logs](saidas.md#parte-0--configuração-do-ambiente).
   Os grupos já existem e retêm os eventos por sete dias. A Lambda da
   [Parte 0](src/p0/lambda_function.py) é o teste inicial de acesso negado.
   O código atual de ingestão está na [Parte 1](src/p1/lambda_function.py).
3. Configure a notificação `s3:ObjectCreated:*` apenas para `raw/`.
   Envie `raw/metadados.csv` e `raw/corpus/` com os 12 Markdown.
   Verifique os 13 registros em `trusted/controle_ingestao/`.
4. Depois de conferir o lote, execute a [transformação](src/p2/lambda_function.py)
   pela aba **Testar** da Lambda com o evento abaixo. A função usa a camada
   `AWSSDKPandas-Python314`, versão 12, em Python 3.14 e arquitetura x86_64.

```json
{"bucket": "horizonte-fase2-desafio1-7c4b29"}
```

As três gravações usam caminhos fixos. Se uma delas falhar, corrija a
causa, execute a transformação completa de novo e valide os três arquivos
antes de consultar o lote.

## Consultar no Athena

No editor, selecione `AwsDataCatalog` e configure a saída em
`s3://horizonte-fase2-desafio1-7c4b29/refined/athena/`. Execute um comando
de cada vez, primeiro o [catálogo](sql/01_catalogo.sql) e depois as
[consultas](sql/02_consultas.sql). Para medir o volume lido, desmarque
a reutilização de resultados. O catálogo usa os caminhos conhecidos das
duas partições. Se o esquema mudar, revise o SQL de criação.

## Validar uma cópia da carga

Use Python 3.10 ou superior. Na raiz do repositório, deixe o CSV original
e a pasta `corpus/` do lote enviado. Baixe do S3 os três Parquet para
uma pasta local, preservando esta estrutura.

```text
trusted/
  documentos/documentos.parquet
  chunks/status=vigente/chunks.parquet
  chunks/status=revogada/chunks.parquet
```

Execute na raiz, com o ambiente virtual ativado. Substitua `/caminho/trusted`
pelo caminho da cópia local.

```bash
python -m pip install -r fase2/requirements.txt
python fase2/src/p3/validar.py --raw . --trusted /caminho/trusted
python -m unittest discover -s fase2/tests -v
```

O validador encerra com código 1 quando encontra divergências. O padrão
do lote é 12 documentos e 46 seções. Para outro lote, use `--documentos`
e `--secoes` com os totais esperados da origem. Os testes de falhas usam
dados sintéticos em pastas temporárias.

## Como usei IA

Usei o Codex para revisar o plano, escrever e testar o código e operar
o console da AWS comigo. As verificações de cada etapa estão em
[saidas.md](saidas.md).

| Parte | O que pedi | Como validei |
| --- | --- | --- |
| 0 | Preparar as zonas e limitar as permissões. | Conferi a política e o erro de acesso negado no CloudWatch. |
| 1 | Evitar duplicatas em reenvios. | Reenviei o CSV e conferi que o total de registros continuou em 13. |
| 2 | Converter para Parquet e consultar por SQL. | Conferi os arquivos baixados, as contagens do JOIN e os volumes medidos pelo Athena. |
| 3 | Comparar a origem e o destino e testar falhas. | Validei uma cópia com uma seção duplicada e repeti após corrigir a cópia. |

Aceitei a sugestão de registrar manualmente as duas partições pelo SQL.
Já conhecia o esquema e assim evitei uma execução de crawler. Em troca,
preciso atualizar o catálogo se surgirem novos valores de status.
