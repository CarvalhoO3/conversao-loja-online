# Memorando: onde a loja online perde a venda e o que testar primeiro

[English version](README.en.md)

> Para: quem cuida do funil de uma loja online
>
> De: Luan Carvalho
>
> Base: 12.330 sessões de uma loja em 1 ano, 1.908 compras (15,5%)
>
> Painel: [abrir o painel com filtro por mês e tipo de visitante](https://carvalhoo3.github.io/conversao-loja-online/painel.html)

77,9% das sessões nunca passam por uma página com valor de compra, e só 3,9% delas compram. As sessões que passam por uma dessas páginas compram 56,3% das vezes e somam 80,6% das compras. O ponto onde a loja mais perde gente é antes de o cliente chegar às páginas que levam à compra, e é por ali que eu começaria.

![Conversão por faixa de page value](graficos/conversao_page_value.png)

## Proposta

1. Mapear onde param as sessões sem page value. São 77,9% do tráfego. Descobrir em que página elas param e testar mudanças nessa página.
2. Abrir a investigação pelas páginas de muita saída e de bounce. Quem passa pelas páginas do quartil de saída mais alto converte 3,0%, contra 26,7% no quartil mais baixo.
3. Testar uma comunicação própria para o visitante recorrente. Ele é 85,6% das sessões e converte 13,9%, contra 24,9% do visitante novo. Lembrete de carrinho e oferta de retorno são candidatos, medidos com teste A/B.
4. Preparar estoque e atendimento para novembro. É o mês de maior conversão (25,4%) e sozinho tem 39,8% das compras. Não contar com venda extra perto de data especial: ali a conversão foi menor.

Nenhuma dessas medidas tem efeito comprovado nesta base. Os números dizem onde olhar; o efeito de cada mudança só aparece num teste A/B da própria loja.

## Por que o page value

O page value é a métrica do Google Analytics que dá valor às páginas vistas antes de uma compra. Separei uma faixa só para o zero e dividi o resto em quartis:

| Faixa de page value | Sessões | Conversão | Parte das compras |
|---|---:|---:|---:|
| Zero | 9.600 | 3,9% | 19,4% |
| 1º quartil | 682 | 36,4% | 13,0% |
| 2º quartil | 683 | 48,6% | 17,4% |
| 3º quartil | 682 | 62,3% | 22,3% |
| 4º quartil (acima de 34,75) | 683 | 78,0% | 27,9% |

Fonte: [`resultados/06_faixas_page_value.csv`](resultados/06_faixas_page_value.csv).

Tomei essa decisão porque quartis na base inteira não separariam nada: o zero ocuparia três deles. A consulta [`sql/06_faixas_page_value.sql`](sql/06_faixas_page_value.sql) usa `CUME_DIST()` numa CTE para montar os quartis sem partir valores iguais, e `SUM(...) OVER ()` para a parte de cada faixa no total:

```sql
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
```

O mesmo cuidado vale para o bounce: 44,8% das sessões têm bounce zero, mais que um quartil inteiro, então o primeiro grupo vai até 0,31% e junta 50,0% das sessões. O quartil de bounce mais alto (acima de 1,68%) converte 4,7%.

As outras 9 consultas estão em [`sql/`](sql/): mês com `RANK()` e participação por janela, tipo de visitante, fim de semana, fonte de tráfego, data especial, faixas de bounce e saída, páginas de produto vistas e a tabela agregada que alimenta os filtros do painel.

## Visitante novo contra recorrente

| | Sessões | Compras | Conversão |
|---|---:|---:|---:|
| Novo | 1.694 | 422 | 24,9% |
| Recorrente | 10.551 | 1.470 | 13,9% |

A diferença é de 11,0 pontos percentuais. Para saber se podia ser acaso, fiz um qui-quadrado na tabela 2x2 (tipo de visitante contra comprou ou não), calculado com numpy: 134,7, com 1 grau de liberdade e p-valor menor que 0,001. O intervalo de confiança de 95% da diferença vai de 8,8 a 13,1 pontos, todo acima de zero, então nesta base o visitante novo converte mais.

O recorrente vê em média 34,1 páginas de produto, contra 18,1 do novo: navega mais e compra menos. O teste não controla mês nem fonte de tráfego, que podem explicar parte da diferença. Resultado completo em [`resultados/10_teste_novo_recorrente.csv`](resultados/10_teste_novo_recorrente.csv).

## Riscos desta leitura

O page value anda junto com a compra. Quem compra passa pelo checkout, e o checkout recebe valor; por isso as sessões com compra quase sempre têm page value. A relação é em parte circular e serve para localizar onde a sessão para, sem provar que levar alguém a uma página com valor faz a pessoa comprar.

A base tem um ano só, sem janeiro nem abril, e fevereiro tem só 184 sessões. A alta de novembro pode não se repetir.

As 1.251 sessões perto de data especial converteram 6,2%, contra 16,5% nas demais. Elas caem só em fevereiro e maio, meses que já convertem menos, então a queda pode ser do mês.

Fonte de tráfego, região, navegador e sistema vêm como códigos. Entre as 11 fontes com 100 sessões ou mais, a conversão vai de 5,8% (fonte 13) a 27,7% (fonte 8), e a base não diz qual é anúncio, busca ou e-mail.

## Decisões no código

Mantive as 125 linhas idênticas a outra (chave `linhas_duplicadas` em [`resultados/numeros.json`](resultados/numeros.json)), porque a fonte diz que cada linha é a sessão de um usuário diferente.

Fiz o `analise.py` parar com erro se a base não tiver 12.330 linhas, se aparecer mês ou tipo de visitante desconhecido, valor negativo ou vazio, ou taxa acima de 100%. Ele também para se uma premissa do texto deixar de valer: a frase "o novo converte mais" é escrita a partir do sinal do intervalo, e o script confere, por exemplo, que a conversão cresce com a faixa de page value e que os meses de data especial convertem menos que a média.

O download do zip da UCI tem tempo limite e grava num arquivo temporário, que só vira o zip quando termina.

## Base e licença

[Online Shoppers Purchasing Intention Dataset](https://archive.ics.uci.edu/dataset/468/online+shoppers+purchasing+intention+dataset), UCI Machine Learning Repository (DOI [10.24432/C5F88Q](https://doi.org/10.24432/C5F88Q)). Artigo de origem: Sakar, C. O.; Polat, S. O.; Katircioglu, M.; Kastro, Y. (2019). *Real-time prediction of online shoppers' purchasing intention using multilayer perceptron and LSTM recurrent neural networks*. Neural Computing and Applications, 31, 6893-6908. DOI [10.1007/s00521-018-3523-0](https://doi.org/10.1007/s00521-018-3523-0).

Licença [Creative Commons Attribution 4.0 International (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/), conforme a página do conjunto na UCI (conferida em 07/12/2026): uso livre com crédito à fonte.

São 12.330 sessões de uma loja ao longo de 1 ano, cada uma de um usuário diferente, segundo a fonte. O ano não é informado. Usei páginas e tempo por tipo de página, BounceRates, ExitRates e PageValues (métricas do Google Analytics), SpecialDay, mês, fonte de tráfego (código), tipo de visitante, fim de semana e se houve compra (Revenue). A base bruta, de cerca de 1 MB, fica fora do repositório.

## Para conferir os números

Feito com Python 3.12; as versões estão em [`requirements.txt`](requirements.txt).

```
python -m pip install -r requirements.txt
python -I analise.py
```

O script baixa o zip da UCI para `dados/` na primeira vez e refaz `resultados/`, `graficos/` e o `painel.html` (a partir de `painel_modelo.html`) em poucos segundos. Para baixar à mão no PowerShell:

```powershell
mkdir dados
curl.exe -L -o dados\online_shoppers.zip "https://archive.ics.uci.edu/static/public/468/online+shoppers+purchasing+intention+dataset.zip"
```

O painel é HTML, CSS e JavaScript sem biblioteca externa, com os gráficos desenhados a partir dos resultados das consultas. As conclusões que o script escreve ficam em [`resultados/conclusoes.md`](resultados/conclusoes.md).
