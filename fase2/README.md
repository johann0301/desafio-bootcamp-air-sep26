# Fase 2 — Do dado ao assistente na nuvem

O S3 recebe o CSV e os documentos da Horizonte Tech. Uma Lambda registra
cada envio e outra transforma o lote completo em Parquet. As tabelas
ficam no Glue Data Catalog e as consultas rodam no Athena, em `us-east-1`.
Os resultados medidos estão em [saidas.md](saidas.md). Na
[reflexão](reflexao.md), comento os testes com perguntas alternativas,
a resposta do Bedrock na P08 e as permissões da Lambda de transformação.

## Custo estimado

O cenário da [Parte 5](saidas.md#parte-5--custo-e-operação) ficou em
**US$ 0,09 por mês** na AWS Pricing Calculator. Considerei 800 lotes
de dez perguntas, com nove chamadas ao Nova Micro por lote, quatro
cargas por mês e quatro consultas SQL por dia. Na execução do desafio
rodei apenas um lote com geração. Os alertas de US$ 3 e US$ 4 no
AWS Budgets avisam sobre os gastos, mas não bloqueiam os serviços.

## Reproduzir a carga

Extraia o ZIP oficial de insumos na raiz do repositório. Os arquivos
`metadados.csv` e `perguntas_gabarito.csv` devem ficar ao lado de
`assistente.py`, com os 12 Markdown em `corpus/`. O gabarito fica fora
de `raw/`. Ele serve para comparar as respostas na P4.

Para recriar o ambiente, use a conta da turma em `us-east-1`. Os nomes
e IDs em [saidas.md](saidas.md) identificam a execução original.

1. Crie um bucket privado com bloqueio de acesso público e os prefixos
   `raw/`, `trusted/` e `refined/`. Se mudar o nome, substitua-o nas
   políticas do IAM, no SQL, no evento de teste e nos comandos abaixo.
2. Crie os grupos do CloudWatch Logs `/aws/lambda/horizonte-fase2-ingestao`
   e `/aws/lambda/horizonte-fase2-transformacao` com retenção de sete dias
   antes de executar as funções. Os papéis não têm `logs:CreateLogGroup`.
3. Crie um papel por função com confiança em `lambda.amazonaws.com`. Use
   a [política de logs](infra/lambda-logs.json) na ingestão e a
   [política de transformação](infra/lambda-transformacao.json) na outra.
   Confira os ARNs dos grupos de logs. Publique cada módulo como
   `lambda_function.py` com o manipulador `lambda_function.lambda_handler`.
4. Para repetir o [teste de acesso negado](src/p0/lambda_function.py),
   use a função `horizonte-fase2-ingestao` com o evento de teste abaixo.
   Depois, adicione a [política de controle](infra/lambda-controle.json)
   ao papel de ingestão e publique o [código da P1](src/p1/lambda_function.py)
   na mesma função. Configure o gatilho S3 `s3:ObjectCreated:*` apenas para `raw/`.
   Envie `raw/metadados.csv` e `raw/corpus/` com os 12 Markdown.
   Reenvie o CSV e confira se os 13 registros em `trusted/controle_ingestao/`
   continuam os mesmos.
5. Publique a [transformação](src/p2/lambda_function.py) na função
   `horizonte-fase2-transformacao`, sem gatilho. Use Python 3.14, x86_64,
   512 MB, tempo limite de 30 segundos e a camada `AWSSDKPandas-Python314`,
   versão 12. Com o lote completo, execute o evento pela aba **Testar**.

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

## Preparar o ambiente de testes

Use Python 3.10 ou superior. Na raiz do repositório, crie o ambiente da
Fase 2 uma vez. Com `uv`, os comandos no Linux são

```bash
uv venv --python 3.12 fase2/.venv
uv pip install --python fase2/.venv/bin/python -r fase2/requirements.txt
source fase2/.venv/bin/activate
```

Se preferir usar `venv` e `pip`, execute

```bash
python3 -m venv fase2/.venv
source fase2/.venv/bin/activate
python -m pip install -r fase2/requirements.txt
```

Nos próximos acessos, basta ativar o ambiente. Para executar os testes
automatizados, use `python -m unittest discover -s fase2/tests -v`. As
chamadas à AWS são simuladas. Para incluir os testes com as políticas
do desafio, extraia o ZIP oficial de insumos na raiz do repositório.
Sem `corpus/`, `metadados.csv` ou `perguntas_gabarito.csv`, esses testes
são pulados. Os demais usam dados sintéticos.

Validei o Boto3 1.45.11 com os parâmetros `IfNoneMatch` da ingestão e
`outputScope` do Guardrail. A versão 1.35.0 do SDK rejeitava os dois.

## Validar uma cópia da carga

Na raiz do repositório, deixe o CSV original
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
python fase2/src/p3/validar.py --raw . --trusted /caminho/trusted
```

O validador encerra com código 1 quando encontra divergências. O padrão
do lote é 12 documentos e 46 seções. Para outro lote, use `--documentos`
e `--secoes` com os totais esperados da origem. Os testes de falhas usam
dados sintéticos em pastas temporárias.

## Comparar a busca extrativa com o Bedrock

Execute a partir da raiz, com Python 3.10 ou superior, as dependências de
`fase2/requirements.txt` e a sessão temporária da conta da turma. A P4 usa
`assistente.py`, o [módulo da Fase 2](src/p4/assistente_aws.py) e
`perguntas_gabarito.csv`. Apenas `pergunta_id` e `pergunta` são necessários
no CSV da avaliação. Se ele estiver em outro diretório, informe a pasta
com `--perguntas /caminho/da/pasta`. As políticas e seus metadados vêm do S3.

Para conferir a recuperação e as fontes sem invocar o modelo, execute

```bash
python -m fase2.src.p4.assistente_aws --bucket horizonte-fase2-desafio1-7c4b29
```

Para executar o lote com o modelo regional `amazon.nova-micro-v1:0`,
confira o acesso em `us-east-1` e o orçamento. Esta opção gera custo.

```bash
python -m fase2.src.p4.assistente_aws --bucket horizonte-fase2-desafio1-7c4b29 --gerar --saida comparacao.jsonl
```

O arquivo é criado sem sobrescrever um resultado anterior. Cada linha
registra uma pergunta, as duas respostas, tempos, tokens e chamadas.
Se a execução falhar, confira as linhas já geradas antes de iniciar
outro lote. O comando não retoma automaticamente de onde parou.
A versão com Bedrock mantém a busca e o limiar de 0,29 da Fase 1.
Se a busca recusar, não há chamada. Quando o modelo responde
`SEM_RESPOSTA`, o assistente devolve a mesma mensagem de recusa,
com fonte `nenhuma`. Nesse caso a chamada já consumiu tokens.
O modelo recebe somente a pergunta e o trecho selecionado, junto das
instruções de resposta. Usei uma pasta temporária para reutilizar a busca
original, o que exige ler o CSV e os Markdown do S3 a cada execução.

### Consulta opcional com confirmação

Para testar uma pergunta avulsa com os arquivos locais, deixe `corpus/`
e `metadados.csv` na raiz e execute o comando abaixo. Essa consulta é
extrativa e funciona sem credenciais ou gabarito.

```bash
python -m fase2.src.p4.consulta --local . "Qual o prazo para solicitar férias?"
```

Na primeira tentativa, o trecho de reembolso contém “prazo”, mas não trata
de férias. O [modo assistido](src/p4/consulta.py) recusa a resposta e
oferece a seção “Como solicitar”. Digite `s` ou `sim` para fazer uma nova
consulta com o nome da seção acrescentado à pergunta. Enter mantém a recusa.
Cada tentativa tem sua própria fonte, score e status.

Para ler do S3, substitua `--local .` por
`--bucket horizonte-fase2-desafio1-7c4b29`. Só com o bucket é possível
adicionar `--gerar` para autorizar a geração paga. A sugestão usa apenas
a busca. O modelo só recebe uma pergunta aceita com status `encontrado`.
O [teste das reformulações](saidas.md#perguntas-alternativas) é separado
do lote oficial da P4.

## Testar o Guardrail do Stretch

Para recriar o Guardrail, use a [configuração final](infra/guardrail.json)
e substitua o ID original nos dois comandos pelo ID do novo rascunho.

Na conta da turma em `us-east-1`, abra **Amazon Bedrock → Barreiras de proteção**
e selecione `horizonte-fase2-escopo`. No painel **Testar**, use **Rascunho de
trabalho**, **ApplyGuardrail API** e **Prompt** como origem. Em **Content**,
digite uma pergunta sintética por vez e clique em **Executar**.

Para repetir pelo [script de teste](src/stretch/testar_guardrail.py), use
o ambiente da Fase 2 com uma sessão temporária da turma e o ID do rascunho.
Cada execução avalia uma entrada e tem custo, sem invocar o Nova Micro.

```bash
python -m fase2.src.stretch.testar_guardrail jvb2jk66j9ev "Vai chover em Lisboa amanhã?"
python -m fase2.src.stretch.testar_guardrail jvb2jk66j9ev "Quanto tempo de estudo posso reservar por semana?"
```

Com a [configuração final](infra/guardrail.json), a primeira pergunta
foi bloqueada por `Weather forecasts` e a segunda passou com `NONE`.
O [reteste em português](saidas.md#verificação-adicional-em-português)
mostra a falha inicial e o efeito da definição bilíngue. O nível Classic
não oferece suporte oficial a português para esse filtro.

## Como usei IA

Usei o Codex para revisar o plano, escrever e testar o código, operar
o console da AWS, comparar resultados e preparar a documentação, os commits
e o Pull Request. Também usei a ferramenta para organizar na reflexão
as decisões que discutimos. As verificações de cada etapa estão em
[saidas.md](saidas.md).

| Parte | O que pedi | Como validei |
| --- | --- | --- |
| 0 | Preparar as zonas e limitar as permissões. | Conferi a política e o erro de acesso negado no CloudWatch. |
| 1 | Evitar duplicatas em reenvios. | Reenviei o CSV e conferi que o total de registros continuou em 13. |
| 2 | Converter para Parquet e consultar por SQL. | Conferi os arquivos baixados, as contagens do JOIN e os volumes medidos pelo Athena. |
| 3 | Comparar a origem e o destino e testar falhas. | Validei uma cópia com uma seção duplicada e repeti após corrigir a cópia. |
| 4 | Integrar a busca ao Nova Micro, comparar as respostas, testar reformulações e corrigir três falsos positivos. | Conferi as fontes, as dez respostas, os tokens, os tempos e a recusa da P10. Repeti as perguntas alternativas e testei os três casos com e sem a informação na política. |
| 5 | Estimar o custo, localizar os logs e remover as saídas antigas do Athena. | Conferi as premissas da calculadora com a P2 e a P4. Comparei os 14 arquivos com o backup antes da [limpeza](saidas.md#recursos-ao-final-dos-testes) e verifiquei os 32 objetos restantes depois. |
| Stretch | Configurar os tópicos negados e ajustar o filtro de previsão do tempo em português. | Repeti a pergunta sobre chuva em Lisboa, testei outra cidade e conferi se as perguntas sobre férias e tempo de estudo continuavam passando. |

Aceitei a sugestão de registrar manualmente as duas partições pelo SQL.
Já conhecia o esquema e assim evitei uma execução de crawler. Em troca,
preciso atualizar o catálogo se surgirem novos valores de status.

Rejeitei a sugestão de continuar ajustando o prompt do Bedrock naquele
momento. Queria evitar complicar o projeto sem saber se isso melhoraria
as respostas. Preferi [testar outras formas de perguntar](saidas.md#perguntas-alternativas)
e conferir qual trecho chegaria ao modelo. Quando perguntei “Qual o prazo
para solicitar férias?”, a busca colocou em primeiro lugar uma seção
sobre reembolso. Mudar o prompt não faria o modelo receber a política
de férias.
