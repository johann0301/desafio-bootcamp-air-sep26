# Assistente de políticas internas

Para a continuação na AWS, consulte a [Fase 2](fase2/README.md) e as
[evidências de execução](fase2/saidas.md). As instruções abaixo são do Bootcamp.

Projeto do Desafio Bootcamp SEP26. O assistente lê os documentos indicados por `metadados.csv`, divide os Markdown por seções, indexa os trechos com TF-IDF e responde com texto extraído de uma política vigente. As Partes 0–5 usam pandas e scikit-learn, sem LLM ou chave de API. O Stretch B compara TF-IDF com BM25.

## Preparar em outro computador

1. Instale Python 3.10 ou superior.
2. Extraia este ZIP em uma pasta.
3. Extraia o ZIP original dos insumos na **mesma pasta**. A estrutura necessária é:

```text
projeto/
├── assistente.py
├── comparar_bm25.py
├── metadados.csv
├── perguntas_gabarito.csv
└── corpus/
    └── arquivos Markdown das políticas
```

O ZIP de entrega já traz `saidas.md` e `reflexao.md` para leitura. Ele não contém a `.venv`, o `corpus/` nem os CSVs originais, conforme o PDF. Para executar o código ou reproduzir as saídas, os insumos originais são necessários. Execute os comandos abaixo dentro da pasta extraída.

### Linux ou macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-stretch.txt
```

### Windows (PowerShell)

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-stretch.txt
```

`requirements-stretch.txt` instala as dependências das Partes 0–5 e o BM25 opcional. Para rodar apenas as partes obrigatórias, instale `requirements.txt` no lugar dele. Nos exemplos seguintes, `python` é o interpretador da `.venv` ativada no Linux/macOS; no Windows, substitua `python` por `.\.venv\Scripts\python.exe`.

## Reproduzir a entrega completa

```bash
python comparar_bm25.py
python -m unittest discover -s tests -v
```

O primeiro comando regenera `saidas.md` com as Partes 0–5 e a seção Stretch B. Se também executar `python assistente.py` sem pergunta, rode `python comparar_bm25.py` depois: o primeiro reescreve `saidas.md` somente com as Partes 0–5. Os testes que usam o corpus são pulados se os insumos não estiverem presentes.

## Consultar no terminal

```bash
python assistente.py "Quantos dias por semana posso trabalhar de forma remota?"
python assistente.py "Qual é a política de estacionamento da empresa?"
python assistente.py --interativo
```

No modo interativo, digite uma pergunta por vez; pressione Enter sem texto para sair. Cada consulta imprime `PERGUNTA`, `RESPOSTA`, `FONTE`, `SCORE` e `STATUS`. Para carregar mudanças no CSV ou nos Markdown, encerre e execute o programa novamente.

A busca usa somente trechos com `status == "vigente"` e ignora diferenças de acento. O valor de corte de similaridade é 0,29, mas a resposta também exige apoio dos termos da pergunta nos documentos vigentes. Os scores BM25 têm outra escala e não usam esse corte.
