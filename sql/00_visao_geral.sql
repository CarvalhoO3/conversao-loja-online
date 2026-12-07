-- Visão geral: quantas sessões, quantas viraram compra e a taxa de conversão.
-- Uma linha da base = uma sessão de um visitante diferente, num período de 1 ano.
-- "comprou" = 1 quando a sessão terminou em compra (coluna Revenue da base).
-- Também conta quantas sessões nunca passaram por uma página com valor
-- (page_value = 0), que é a métrica do Google Analytics ligada às compras.
SELECT
    COUNT(*)                                          AS sessoes,
    SUM(comprou)                                      AS compras,
    ROUND(100.0 * AVG(comprou), 1)                    AS taxa_conversao,
    COUNT(DISTINCT mes)                               AS meses_com_dados,
    ROUND(100.0 * AVG(page_value = 0), 1)             AS pct_sem_page_value,
    ROUND(100.0 * AVG(CASE WHEN page_value = 0 THEN comprou END), 1) AS taxa_sem_page_value,
    ROUND(100.0 * AVG(CASE WHEN page_value > 0 THEN comprou END), 1) AS taxa_com_page_value,
    -- das compras, quantas passaram por página com valor
    ROUND(100.0 * SUM(CASE WHEN page_value > 0 THEN comprou ELSE 0 END) / SUM(comprou), 1)
                                                      AS pct_compras_com_page_value,
    -- as três partes que somam 100%: comprou; passou por página com valor e não comprou;
    -- nunca passou por página com valor e não comprou
    ROUND(100.0 * AVG(comprou = 1), 1)                AS pct_comprou,
    ROUND(100.0 * AVG(comprou = 0 AND page_value > 0), 1)  AS pct_valor_sem_compra,
    ROUND(100.0 * AVG(comprou = 0 AND page_value = 0), 1)  AS pct_sem_valor_sem_compra,
    ROUND(100.0 * AVG(paginas_produto = 0), 1)        AS pct_sem_pagina_produto,
    ROUND(100.0 * AVG(bounce = 0), 1)                 AS pct_bounce_zero,
    ROUND(100.0 * AVG(fim_de_semana), 1)              AS pct_fim_de_semana
FROM sessoes;
