-- Pergunta: em que mês a loja converte mais?
-- A base não tem janeiro nem abril (a fonte não traz sessões desses meses).
-- Funções de janela:
--   * participacao_pct: parte das sessões do ano que caiu no mês
--   * dif_vs_geral_pp: diferença, em pontos percentuais, para a taxa geral
--   * posicao: ranking do mês pela taxa (1 = maior conversão)
WITH mes AS (
    SELECT mes, mes_nome,
           COUNT(*)      AS sessoes,
           SUM(comprou)  AS compras
    FROM sessoes
    GROUP BY mes, mes_nome
)
SELECT
    mes,
    mes_nome,
    sessoes,
    compras,
    ROUND(100.0 * compras / sessoes, 1)                                   AS taxa_conversao,
    ROUND(100.0 * sessoes / SUM(sessoes) OVER (), 1)                      AS participacao_pct,
    ROUND(100.0 * compras / SUM(compras) OVER (), 1)                      AS pct_das_compras,
    ROUND(100.0 * compras / sessoes
          - 100.0 * SUM(compras) OVER () / SUM(sessoes) OVER (), 1)       AS dif_vs_geral_pp,
    RANK() OVER (ORDER BY 1.0 * compras / sessoes DESC)                   AS posicao
FROM mes
ORDER BY mes;
