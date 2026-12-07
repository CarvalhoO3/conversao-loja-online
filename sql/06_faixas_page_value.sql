-- Pergunta: quanto o "valor da página" (PageValues do Google Analytics) separa
-- quem compra de quem não compra?
-- page_value = valor médio das páginas que a pessoa viu antes de uma compra.
-- Cerca de 3 em 4 sessões têm valor 0, então quartis na base toda não separam nada
-- (o zero ocuparia três quartis). Por isso: uma faixa "zero" e, entre as sessões
-- com valor maior que zero, quartis por CUME_DIST (empates ficam na mesma faixa).
WITH positivos AS (
    SELECT page_value, comprou,
           CUME_DIST() OVER (ORDER BY page_value) AS cd
    FROM sessoes
    WHERE page_value > 0
),
faixas AS (
    SELECT 0 AS ordem, page_value, comprou FROM sessoes WHERE page_value = 0
    UNION ALL
    SELECT CASE WHEN cd <= 0.25 THEN 1 WHEN cd <= 0.50 THEN 2
                WHEN cd <= 0.75 THEN 3 ELSE 4 END, page_value, comprou
    FROM positivos
)
SELECT
    ordem,
    CASE ordem WHEN 0 THEN 'Zero' ELSE 'Q' || ordem END AS faixa,
    ROUND(MIN(page_value), 2)                       AS valor_min,
    ROUND(MAX(page_value), 2)                       AS valor_max,
    COUNT(*)                                        AS sessoes,
    SUM(comprou)                                    AS compras,
    ROUND(100.0 * AVG(comprou), 1)                  AS taxa_conversao,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1)  AS participacao_pct,
    ROUND(100.0 * SUM(comprou) / SUM(SUM(comprou)) OVER (), 1) AS pct_das_compras
FROM faixas
GROUP BY ordem
ORDER BY ordem;
