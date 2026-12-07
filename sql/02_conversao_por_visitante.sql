-- Pergunta: visitante novo compra mais ou menos que o recorrente?
-- "Outro" é uma categoria pequena da base, sem explicação na fonte.
-- As contagens de novo x recorrente alimentam o teste estatístico do analise.py
-- (qui-quadrado 2x2 e intervalo de confiança da diferença de proporções).
SELECT
    visitante,
    COUNT(*)                                        AS sessoes,
    SUM(comprou)                                    AS compras,
    ROUND(100.0 * AVG(comprou), 1)                  AS taxa_conversao,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS participacao_pct,
    -- comportamento médio, para ajudar a explicar a diferença
    ROUND(AVG(paginas_produto), 1)                  AS media_paginas_produto,
    ROUND(100.0 * AVG(page_value > 0), 1)           AS pct_com_page_value,
    ROUND(100.0 * AVG(bounce), 2)                   AS bounce_medio_pct
FROM sessoes
GROUP BY visitante
ORDER BY sessoes DESC;
