-- 1. Quantos documentos existem em cada situação?
SELECT status, count(*) AS documentos
FROM horizonte_fase2.documentos
GROUP BY status
ORDER BY status;

-- 2. Quantos documentos e trechos vigentes cabem a cada área?
SELECT d.area_responsavel, count(DISTINCT d.doc_id) AS documentos,
       count(*) AS trechos
FROM horizonte_fase2.documentos d
JOIN horizonte_fase2.chunks c ON c.doc_id = d.doc_id
WHERE d.status = 'vigente' AND c.status = 'vigente'
GROUP BY d.area_responsavel
ORDER BY trechos DESC, d.area_responsavel;

-- 3. Comparar os dados lidos com e sem o filtro de partição.
SELECT count(*) AS trechos, sum(length(texto)) AS caracteres
FROM horizonte_fase2.chunks;

SELECT count(*) AS trechos, sum(length(texto)) AS caracteres
FROM horizonte_fase2.chunks
WHERE status = 'vigente';
