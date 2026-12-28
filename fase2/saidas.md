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
