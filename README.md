# Assistente de políticas internas

Projeto do Desafio Bootcamp SEP26. O assistente lê o corpus indicado por `metadados.csv`, divide os Markdown por seções, indexa os trechos com TF-IDF e responde copiando o melhor trecho vigente. Ele usa pandas e scikit-learn; não usa LLM, embeddings semânticos nem chave de API nas Partes 0–5.

## Preparar o ambiente

Use Python 3.10 ou superior. Na pasta do projeto, deixe `corpus/`, `metadados.csv` e `perguntas_gabarito.csv` extraídos do ZIP original. Eles são insumos locais e não estão no GitHub.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Se estiver usando a `.venv` já preparada neste projeto, basta ativá-la; não é necessário reinstalar as bibliotecas.

## Rodar o assistente obrigatório

```bash
python assistente.py
python assistente.py "Quantos dias por semana posso trabalhar de forma remota?"
python assistente.py "Quando recebo meus acessos?"
python assistente.py "Qual é a política de estacionamento da empresa?"
```

Sem pergunta, o script gera `saidas.md` com as evidências das Partes 0–5. Com uma pergunta, imprime apenas `PERGUNTA`, `RESPOSTA`, `FONTE`, `SCORE` e `STATUS`. A busca considera apenas chunks com `status == "vigente"`. O índice ignora diferenças de acento. Para evitar respostas sobre temas ausentes, `responder` também verifica se os termos específicos da pergunta têm apoio nos documentos vigentes; mesmo um score acima do limiar pode resultar em `nao_encontrado`.

## Testar várias perguntas no terminal

```bash
python assistente.py --interativo
```

Digite uma pergunta por vez e pressione Enter. Para encerrar, pressione Enter sem escrever nada. Cada resposta mantém os cinco campos exigidos pelo PDF. O modo interativo usa o índice em memória; para carregar mudanças no CSV ou nos Markdown, encerre e execute o comando novamente.

## Rodar o Stretch B (opcional)

```bash
python -m pip install -r requirements-stretch.txt
python comparar_bm25.py
```

A `.venv` atual já tem `rank_bm25`. Se precisar reinstalar o opcional nela, use `uv pip install --python .venv/bin/python -r requirements-stretch.txt`, pois essa `.venv` foi criada sem `pip`.

Esse segundo script regenera as Partes 0–5 e acrescenta ao fim de `saidas.md` a comparação TF-IDF × BM25. Rode-o por último antes de preparar a entrega, pois `python assistente.py` sem pergunta reescreve `saidas.md` apenas com as Partes 0–5. As duas buscas usam seção + texto, minúsculas sem acentos e o mesmo filtro de vigência. Os scores dos métodos têm escalas diferentes; o limiar da resposta obrigatória vale somente para a busca TF-IDF.

## Testar

```bash
python -m unittest discover -s tests -v
```

O teste do Stretch é pulado se `rank_bm25` não estiver instalado. Testes que usam os dados reais são pulados quando os insumos não estão disponíveis. Para conferir o fluxo completo, execute os comandos acima na pasta que contém os insumos originais.
