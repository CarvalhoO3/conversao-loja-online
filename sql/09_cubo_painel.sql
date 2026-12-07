-- Tabela agregada para o painel: sessões e compras por mês, tipo de visitante,
-- faixa de page value e faixa de páginas de produto.
-- O painel soma estas linhas conforme o filtro escolhido (mês e visitante),
-- então nenhuma linha da base bruta vai para a página.
-- As faixas de page value usam os mesmos limites da consulta 06 (base toda).
WITH positivos AS (
    SELECT rowid AS id, CUME_DIST() OVER (ORDER BY page_value) AS cd
    FROM sessoes
    WHERE page_value > 0
),
base AS (
    SELECT s.mes, s.mes_nome, s.visitante,
           CASE WHEN s.page_value = 0 THEN 0
                WHEN p.cd <= 0.25 THEN 1 WHEN p.cd <= 0.50 THEN 2
                WHEN p.cd <= 0.75 THEN 3 ELSE 4 END AS faixa_pv,
           s.faixa_paginas_ordem AS faixa_paginas,
           s.comprou
    FROM sessoes s
    LEFT JOIN positivos p ON p.id = s.rowid
)
SELECT mes, mes_nome, visitante, faixa_pv, faixa_paginas,
       COUNT(*)     AS sessoes,
       SUM(comprou) AS compras
FROM base
GROUP BY mes, mes_nome, visitante, faixa_pv, faixa_paginas
ORDER BY mes, visitante, faixa_pv, faixa_paginas;
