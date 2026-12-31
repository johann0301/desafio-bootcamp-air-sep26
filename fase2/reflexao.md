# Reflexão sobre a Fase 2

Se eu fizesse o desafio de novo, testaria o assistente com as minhas
próprias palavras desde o início. Olhando só para o gabarito, eu teria
achado que estava tudo certo. A busca colocou o documento esperado em
primeiro lugar nas nove perguntas que tinham resposta e o assistente
recusou a pergunta sobre estacionamento.

Aprendi a desconfiar desse tipo de resultado ainda no Bootcamp.
Quando digitei “politica de estacionamento?”, recebi uma regra
sobre o uso de ferramentas de IA. Com a pergunta completa do gabarito,
o assistente dizia corretamente que não tinha essa informação. Hoje ele
recusa as duas versões. Na Fase 2, quando testei [outras formas de
perguntar](saidas.md#perguntas-alternativas), só cinco das nove respostas
extrativas trouxeram a informação que eu procurava na primeira tentativa.
Agora eu incluiria uma versão curta de cada pergunta já nos primeiros
testes e conferiria também o que acontece quando o assunto não está nas
políticas.

Na [P08](saidas.md#p08), achei a resposta do Bedrock menos útil que a
extrativa. O modelo explicou que eu precisava da aprovação prévia da
Segurança da Informação para inserir dados de clientes em uma ferramenta
de IA externa. Gosto de respostas diretas, mas ainda teria que perguntar
como conseguir essa autorização. A resposta extrativa já explicava que o
pedido era feito por chamado no portal de TI. Como o prompt pedia uma ou
duas frases, acredito que o modelo tenha priorizado a regra e omitido o
procedimento. Eu usaria a segunda frase para explicar onde abrir o chamado.

Na Lambda de transformação, limitei a permissão `s3:PutObject` desde a
criação do papel no IAM. A função só precisava gravar três arquivos Parquet,
um de documentos e dois de seções, separados por vigência. Com esse limite,
mesmo que eu errasse o caminho de saída no código, a função não conseguiria
sobrescrever os arquivos originais nem os registros de ingestão. No
[simulador do IAM](saidas.md#simulação-de-permissões-no-iam), conferi que
a escrita era permitida nos três destinos e negada tanto em
`raw/metadados.csv` quanto no JSON de controle desse arquivo.
