-- Pergunta: sessões que passam por páginas de muita rejeição (bounce) ou de
-- muita saída (exit) compram menos?
-- bounce e saida são médias do Google Analytics das páginas vistas na sessão (0 a 0,2).
-- Faixas por quartil com CUME_DIST: valores iguais ficam na mesma faixa.
-- Mais de 25% das sessões têm bounce exatamente 0 (ver 00_visao_geral), então
-- nenhuma sessão fica no quartil 1 de bounce: o primeiro grupo é o quartil 2,
-- vai de 0 até o limite do 2º quartil e junta metade das sessões
-- (a coluna participacao_pct mostra o tamanho real de cada faixa).
WITH b AS (
    SELECT 'Bounce' AS medida, bounce AS valor, comprou,
           CUME_DIST() OVER (ORDER BY bounce) AS cd
    FROM sessoes
),
e AS (
    SELECT 'Saída' AS medida, saida AS valor, comprou,
           CUME_DIST() OVER (ORDER BY saida) AS cd
    FROM sessoes
),
juntos AS (
    SELECT * FROM b UNION ALL SELECT * FROM e
)
SELECT
    medida,
    CASE WHEN cd <= 0.25 THEN 1 WHEN cd <= 0.50 THEN 2
         WHEN cd <= 0.75 THEN 3 ELSE 4 END          AS quartil,
    ROUND(100.0 * MIN(valor), 3)                    AS taxa_min_pct,
    ROUND(100.0 * MAX(valor), 3)                    AS taxa_max_pct,
    COUNT(*)                                        AS sessoes,
    SUM(comprou)                                    AS compras,
    ROUND(100.0 * AVG(comprou), 1)                  AS taxa_conversao,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (PARTITION BY medida), 1) AS participacao_pct
FROM juntos
GROUP BY medida, quartil
ORDER BY medida, quartil;
