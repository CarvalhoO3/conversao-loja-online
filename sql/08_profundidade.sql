-- Pergunta: quanto mais páginas de produto a pessoa vê, mais ela compra?
-- Faixas fixas de páginas de produto vistas na sessão.
-- Janela: parte acumulada das sessões, para ver quantas param cedo.
WITH faixa AS (
    SELECT faixa_paginas_ordem AS ordem, faixa_paginas AS faixa, comprou
    FROM sessoes
)
SELECT
    ordem,
    faixa,
    COUNT(*)                                        AS sessoes,
    SUM(comprou)                                    AS compras,
    ROUND(100.0 * AVG(comprou), 1)                  AS taxa_conversao,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS participacao_pct,
    ROUND(100.0 * SUM(COUNT(*)) OVER (ORDER BY ordem) / SUM(COUNT(*)) OVER (), 1)
                                                    AS pct_sessoes_acumulado
FROM faixa
GROUP BY ordem, faixa
ORDER BY ordem;
