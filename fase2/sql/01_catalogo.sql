-- Execute um comando de cada vez no Athena, em us-east-1 (AwsDataCatalog).
CREATE DATABASE IF NOT EXISTS horizonte_fase2;

CREATE EXTERNAL TABLE IF NOT EXISTS horizonte_fase2.documentos (
    doc_id string,
    titulo string,
    area_responsavel string,
    vigencia_inicio string,
    versao string,
    status string,
    arquivo string
)
STORED AS PARQUET
LOCATION 's3://horizonte-fase2-desafio1-7c4b29/trusted/documentos/';

CREATE EXTERNAL TABLE IF NOT EXISTS horizonte_fase2.chunks (
    doc_id string,
    secao string,
    texto string
)
PARTITIONED BY (status string)
STORED AS PARQUET
LOCATION 's3://horizonte-fase2-desafio1-7c4b29/trusted/chunks/';

ALTER TABLE horizonte_fase2.chunks ADD IF NOT EXISTS
    PARTITION (status='vigente')
    LOCATION 's3://horizonte-fase2-desafio1-7c4b29/trusted/chunks/status=vigente/'
    PARTITION (status='revogada')
    LOCATION 's3://horizonte-fase2-desafio1-7c4b29/trusted/chunks/status=revogada/';

SHOW PARTITIONS horizonte_fase2.chunks;
