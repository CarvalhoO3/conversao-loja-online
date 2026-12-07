-- Pergunta: qual fonte de tráfego traz sessões que compram?
-- A base só traz o código da fonte (1 a 20), sem dizer qual é (anúncio, busca, e-mail...).
-- Fontes com menos de 100 sessões ficam marcadas: a taxa delas varia muito com poucos casos.
-- Janela: ranking pela taxa só entre as fontes com 100 sessões ou mais,
-- e a parte acumulada das compras (fontes ordenadas por volume).
WITH fonte AS (
    SELECT trafego,
           COUNT(*)     AS sessoes,
           SUM(comprou) AS compras
    FROM sessoes
    GROUP BY trafego
)
SELECT
    trafego,
    sessoes,
    compras,
    ROUND(100.0 * compras / sessoes, 1)                        AS taxa_conversao,
    ROUND(100.0 * sessoes / SUM(sessoes) OVER (), 1)           AS participacao_pct,
    sessoes >= 100                                             AS fonte_grande,
    CASE WHEN sessoes >= 100 THEN
        RANK() OVER (PARTITION BY sessoes >= 100 ORDER BY 1.0 * compras / sessoes DESC)
    END                                                        AS posicao_entre_grandes,
    ROUND(100.0 * SUM(compras) OVER (ORDER BY sessoes DESC, trafego
                                      ROWS UNBOUNDED PRECEDING)
          / SUM(compras) OVER (), 1)                           AS pct_compras_acumulado
FROM fonte
ORDER BY sessoes DESC;
