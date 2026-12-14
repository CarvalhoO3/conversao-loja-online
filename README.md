# Memorando: onde a loja online perde a venda e o que testar primeiro

[English version](README.en.md)

> Para: quem cuida do funil de uma loja online
>
> De: Luan Carvalho
>
> Assunto: em que ponto do caminho a sessão deixa de virar compra?
>
> Base: 12.330 sessões de uma loja em 1 ano, 1.908 compras (15,5%)
>
> Painel: [abrir o painel com filtro por mês e tipo de visitante](https://carvalhoo3.github.io/conversao-loja-online/painel.html)

**77,9% das sessões nunca passam por uma página com valor de compra, e só 3,9% delas compram (intervalo de 95%: 3,5% a 4,3%).** As sessões que passam por uma dessas páginas compram 56,3% das vezes (54,5% a 58,2%) e somam 80,6% das compras. O ponto onde a loja mais perde gente é antes de o cliente chegar às páginas que levam à compra, e é por ali que eu começaria.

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

Fonte: [`resultados/06_faixas_page_value.csv`](resultados/06_faixas_page_value.csv). Os intervalos de 95% das taxas sem e com page value (método de Wilson) estão em [`resultados/12_intervalos_page_value.csv`](resultados/12_intervalos_page_value.csv).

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

As outras 10 consultas estão em [`sql/`](sql/): mês com `RANK()` e participação por janela, tipo de visitante, fim de semana, fonte de tráfego, data especial, faixas de bounce e saída, páginas de produto vistas, a tabela agregada que alimenta os filtros do painel e o novo contra o recorrente mês a mês, com `SUM(...) OVER (PARTITION BY mes)`.

## Visitante novo contra recorrente

| | Sessões | Compras | Conversão |
|---|---:|---:|---:|
| Novo | 1.694 | 422 | 24,9% |
| Recorrente | 10.551 | 1.470 | 13,9% |

A diferença é de 11,0 pontos percentuais. Para saber se podia ser acaso, fiz um qui-quadrado na tabela 2x2 (tipo de visitante contra comprou ou não), calculado com numpy: 134,7, com 1 grau de liberdade e p-valor menor que 0,001. O intervalo de confiança de 95% da diferença vai de 8,8 a 13,1 pontos, todo acima de zero, então nesta base o visitante novo converte mais.

Esse teste olha a base inteira, e eu desconfiei do mês: se o visitante novo se concentrasse em novembro, a diferença poderia vir do calendário. Refiz a comparação dentro de cada mês com o método de Mantel-Haenszel, também em numpy. A razão de chances do novo ficou em 1,94 (intervalo de 95%: 1,71 a 2,20), perto da bruta de 2,05, com qui-quadrado de Cochran-Mantel-Haenszel de 112,5 (p-valor menor que 0,001). O novo converte mais em 9 dos 10 meses; a exceção é fevereiro, que teve 1 sessão de visitante novo. O mês explica pouco da diferença média, mas o tamanho dela muda de um mês para outro: o teste de Breslow-Day (com a correção de Tarone) deu 45,3 com 9 graus de liberdade e p-valor menor que 0,001. Nos 6 meses com 100 sessões ou mais de cada tipo, a razão de chances vai de 1,13 em outubro a 3,81 em maio, sempre acima de 1. Por isso leio o 1,94 como um resumo do ano, e a razão de cada mês está em [`resultados/14_razao_chances_por_mes.csv`](resultados/14_razao_chances_por_mes.csv).

O recorrente vê em média 34,1 páginas de produto, contra 18,1 do novo: navega mais e compra menos. A fonte de tráfego continua sem controle e pode explicar parte da diferença, e nenhum dos testes diz por que o novo compra mais. Resultados em [`resultados/10_teste_novo_recorrente.csv`](resultados/10_teste_novo_recorrente.csv), [`resultados/11_novo_recorrente_por_mes.csv`](resultados/11_novo_recorrente_por_mes.csv) e [`resultados/13_teste_por_mes.csv`](resultados/13_teste_por_mes.csv).

## Riscos desta leitura

O page value anda junto com a compra. Quem compra passa pelo checkout, e o checkout recebe valor; por isso as sessões com compra quase sempre têm page value. A relação é em parte circular e serve para localizar onde a sessão para, sem provar que levar alguém a uma página com valor faz a pessoa comprar.

A base tem um ano só, sem janeiro nem abril, e fevereiro tem só 184 sessões. A alta de novembro pode não se repetir.

As 1.251 sessões perto de data especial converteram 6,2%, contra 16,5% nas demais. Elas caem só em fevereiro e maio, meses que já convertem menos, então a queda pode ser do mês.

Fonte de tráfego, região, navegador e sistema vêm como códigos. Entre as 11 fontes com 100 sessões ou mais, a conversão vai de 5,8% (fonte 13) a 27,7% (fonte 8), e a base não diz qual é anúncio, busca ou e-mail.

## Decisões no código

Mantive as 125 linhas idênticas a outra (chave `linhas_duplicadas` em [`resultados/numeros.json`](resultados/numeros.json)), porque a fonte diz que cada linha é a sessão de um usuário diferente.

Fiz o `analise.py` parar com erro se a base não tiver 12.330 linhas, se aparecer mês ou tipo de visitante desconhecido, valor negativo ou vazio, ou taxa acima de 100%. Ele também para se uma premissa do texto deixar de valer: a frase "o novo converte mais" é escrita a partir do sinal do intervalo, e o script confere, por exemplo, que a conversão cresce com a faixa de page value, que os meses de data especial convertem menos que a média e que o intervalo de Mantel-Haenszel fica acima de 1.

Uma dessas conferências falhou na primeira vez que rodei. Ela compara a taxa sem page value que sai do SQLite (3,9) com a recalculada em Python para o intervalo, guardada com duas casas (3,85). O numpy arredondou 3,85 para 3,8, e o script parou. As duas contas estavam certas; o que mudava era a regra de arredondamento. Troquei a igualdade por uma tolerância de 0,05 ponto e mantive a conferência.

Usei o intervalo de Wilson nas taxas com e sem page value porque ele continua dentro de 0 a 100% mesmo com taxa baixa, como a de 3,9%.

O download do zip da UCI tem tempo limite e grava num arquivo temporário, que só vira o zip quando termina.

## O que eu faria a seguir

Uma regressão logística com tipo de visitante, mês e fonte de tráfego juntos, para ver quanto da diferença do visitante novo sobra quando a fonte também entra.

Pedir à loja o caminho de páginas de cada sessão. Esta base traz só contagens e médias por sessão, então ela mostra que a perda acontece antes das páginas com valor, sem dizer em qual página.

Repetir a análise com outro ano, para saber se novembro e a diferença entre novo e recorrente se mantêm.

## Base e licença

[Online Shoppers Purchasing Intention Dataset](https://archive.ics.uci.edu/dataset/468/online+shoppers+purchasing+intention+dataset), UCI Machine Learning Repository (DOI [10.24432/C5F88Q](https://doi.org/10.24432/C5F88Q)). Artigo de origem: Sakar, C. O.; Polat, S. O.; Katircioglu, M.; Kastro, Y. (2019). *Real-time prediction of online shoppers' purchasing intention using multilayer perceptron and LSTM recurrent neural networks*. Neural Computing and Applications, 31, 6893-6908. DOI [10.1007/s00521-018-3523-0](https://doi.org/10.1007/s00521-018-3523-0).

É uma base pública de pesquisa, baixada direto da UCI (não vem do Kaggle), e eu não gerei nem simulei nenhum dado. A UCI descreve cada linha como a sessão de um usuário diferente ao longo de 1 ano; o nome da loja e o ano não são informados. Usei páginas e tempo por tipo de página, BounceRates, ExitRates e PageValues (métricas do Google Analytics), SpecialDay, mês, fonte de tráfego (código), tipo de visitante, fim de semana e se houve compra (Revenue). A base bruta, de cerca de 1 MB, fica fora do repositório.

Licença dos dados: [Creative Commons Attribution 4.0 International (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/), conforme a página do conjunto na UCI (conferida de novo em 14/12/2026): uso livre com crédito à fonte. Licença do código: MIT, no arquivo [LICENSE](LICENSE).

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

O painel é HTML, CSS e JavaScript sem biblioteca nem fonte externa, com os gráficos desenhados a partir dos resultados das consultas. As conclusões que o script escreve ficam em [`resultados/conclusoes.md`](resultados/conclusoes.md).
