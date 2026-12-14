-- Novo contra recorrente dentro de cada mês.
-- O teste da consulta 02 compara os dois tipos na base inteira, e o visitante
-- novo pode estar concentrado nos meses que convertem mais (novembro, por exemplo).
-- Esta tabela separa as duas coisas: uma linha por mês, com as sessões e compras
-- de cada tipo, e é a entrada do teste de Mantel-Haenszel no analise.py.
-- A janela SUM(...) OVER (PARTITION BY mes) dá a parte do visitante novo nas
-- sessões do mês, para ver se o mix muda ao longo do ano.
WITH por_tipo AS (
    SELECT mes, mes_nome, visitante,
           COUNT(*)     AS sessoes,
           SUM(comprou) AS compras
    FROM sessoes
    WHERE visitante IN ('Novo', 'Recorrente')
    GROUP BY mes, mes_nome, visitante
),
com_parte AS (
    SELECT *,
           100.0 * sessoes / SUM(sessoes) OVER (PARTITION BY mes) AS pct_do_mes
    FROM por_tipo
)
SELECT
    mes,
    mes_nome,
    SUM(CASE WHEN visitante = 'Novo' THEN sessoes ELSE 0 END)        AS novo_sessoes,
    SUM(CASE WHEN visitante = 'Novo' THEN compras ELSE 0 END)        AS novo_compras,
    SUM(CASE WHEN visitante = 'Recorrente' THEN sessoes ELSE 0 END)  AS rec_sessoes,
    SUM(CASE WHEN visitante = 'Recorrente' THEN compras ELSE 0 END)  AS rec_compras,
    ROUND(MAX(CASE WHEN visitante = 'Novo' THEN pct_do_mes END), 1)  AS pct_novo_no_mes,
    ROUND(100.0 * SUM(CASE WHEN visitante = 'Novo' THEN compras END)
          / NULLIF(SUM(CASE WHEN visitante = 'Novo' THEN sessoes END), 0), 1)       AS taxa_novo,
    ROUND(100.0 * SUM(CASE WHEN visitante = 'Recorrente' THEN compras END)
          / NULLIF(SUM(CASE WHEN visitante = 'Recorrente' THEN sessoes END), 0), 1) AS taxa_rec
FROM com_parte
GROUP BY mes, mes_nome
ORDER BY mes;
