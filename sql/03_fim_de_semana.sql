-- Pergunta: a sessão de fim de semana converte diferente da de dia útil?
SELECT
    CASE fim_de_semana WHEN 1 THEN 'Fim de semana' ELSE 'Dia útil' END AS dia,
    COUNT(*)                                        AS sessoes,
    SUM(comprou)                                    AS compras,
    ROUND(100.0 * AVG(comprou), 1)                  AS taxa_conversao,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS participacao_pct
FROM sessoes
GROUP BY fim_de_semana
ORDER BY fim_de_semana;
