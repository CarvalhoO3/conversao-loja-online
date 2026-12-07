# Conversão de uma loja online: quais sessões viram compra e onde a loja perde o cliente

[English version](README.en.md)

**Pergunta de negócio:** quais sessões de uma loja online viram compra, e em que ponto a loja perde o cliente?

**Resultado:** 77,9% das sessões nunca chegam a uma página com valor de compra, e **só 3,9% delas compram**. Nas sessões que chegam, a conversão é 56,3%. É um diagnóstico de onde a sessão para: a relação é em parte circular, porque quem compra passa pelo checkout, que é a página que recebe valor.

**[Ver o painel interativo](https://carvalhoo3.github.io/conversao-loja-online/painel.html)**

![Conversão por faixa de page value](graficos/conversao_page_value.png)

**O que a loja faria com isso:** descobrir em que página as sessões param antes de chegar às páginas de compra, investigar as páginas de muita saída e testar uma comunicação à parte para o visitante recorrente, que é a maioria e converte menos (detalhes em [Recomendação](#recomendação-para-a-loja)).

## Perguntas

1. Qual é a taxa de conversão geral?
2. Como ela muda por mês, tipo de visitante (novo ou recorrente), fim de semana, fonte de tráfego e proximidade de data especial?
3. Quanto o page value, a taxa de bounce e a taxa de saída das páginas vistas separam quem compra (em faixas por quartil)?
4. Ver mais páginas de produto leva a comprar mais?
5. A diferença entre visitante novo e recorrente é real ou pode ser acaso? (teste estatístico)

E um painel em que dá para filtrar por mês e tipo de visitante e ver a conversão mudar.

## Dados

- **Fonte:** [Online Shoppers Purchasing Intention Dataset](https://archive.ics.uci.edu/dataset/468/online+shoppers+purchasing+intention+dataset), UCI Machine Learning Repository (DOI [10.24432/C5F88Q](https://doi.org/10.24432/C5F88Q)).
- **Artigo de origem:** Sakar, C. O.; Polat, S. O.; Katircioglu, M.; Kastro, Y. (2019). *Real-time prediction of online shoppers' purchasing intention using multilayer perceptron and LSTM recurrent neural networks*. Neural Computing and Applications, 31, 6893-6908. DOI [10.1007/s00521-018-3523-0](https://doi.org/10.1007/s00521-018-3523-0).
- **Licença:** [Creative Commons Attribution 4.0 International (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/), conforme a página do conjunto na UCI (conferida em 07/12/2026). Uso livre com crédito à fonte.
- **Período:** 12.330 sessões de uma loja online ao longo de 1 ano, cada uma de um usuário diferente (segundo a fonte). O ano não é informado, e a base só tem 10 meses: não há sessões de janeiro nem de abril.
- **Colunas usadas:** páginas e tempo por tipo de página, BounceRates, ExitRates e PageValues (métricas do Google Analytics), SpecialDay, mês, fonte de tráfego (código), tipo de visitante, fim de semana e se houve compra (Revenue).

A base bruta (cerca de 1 MB) é baixada pelo script e não vai para o repositório. Ficam só os resultados agregados.

## Teste estatístico: o visitante novo compra mesmo mais?

| | Sessões | Compras | Conversão |
|---|---:|---:|---:|
| Novo | 1.694 | 422 | 24,9% |
| Recorrente | 10.551 | 1.470 | 13,9% |

- **Hipótese nula:** novo e recorrente compram na mesma taxa, e a diferença vista é só acaso.
- **Teste:** qui-quadrado numa tabela 2x2 (tipo de visitante x comprou ou não), calculado com numpy. Deu **134,7**, com 1 grau de liberdade.
- **p-valor: menor que 0,001.** Em português simples: se as duas taxas fossem iguais de verdade, a chance de aparecer uma diferença deste tamanho ou maior só por acaso seria menor que 1 em 1.000. Por isso dá para descartar a ideia de que é acaso.
- **Intervalo de confiança de 95% da diferença: 8,8 a 13,1 pontos percentuais.** A diferença observada é 11,0 pontos, e o intervalo diz a faixa em que a diferença real deve estar. Como o intervalo fica todo acima de zero, o visitante novo converte mais nesta base (o `analise.py` escreve essa frase a partir do sinal do intervalo).
- **Limite:** o teste mostra que a diferença existe nesta base, não o porquê. Mês e fonte de tráfego podem explicar parte dela. O recorrente vê mais páginas de produto (34,1 em média, contra 18,1 do novo): navega mais e compra menos.

Resultado completo em [`resultados/10_teste_novo_recorrente.csv`](resultados/10_teste_novo_recorrente.csv).

## O que foi feito

1. **Leitura e conferência:** o `analise.py` baixa o zip da UCI (com tempo limite, gravando num arquivo temporário que só vira o zip no fim), confere vazios, linhas repetidas, meses e tipos de visitante desconhecidos, valores negativos e limites das taxas, e grava a base num banco SQLite. Se algo fugir do esperado (por exemplo, a base não ter 12.330 linhas), o script para com erro. Ele também para se uma premissa dos textos mudar, como o sinal do intervalo de confiança ou os meses com data especial.
2. **10 consultas SQL comentadas** na pasta [`sql/`](sql/):
   - `00_visao_geral.sql`: sessões, compras, conversão e a divisão "de cada 100 sessões"
   - `01_conversao_por_mes.sql`: conversão por mês, com participação, diferença para a média e ranking (funções de janela)
   - `02_conversao_por_visitante.sql`: novo, recorrente e outro, com comportamento médio
   - `03_fim_de_semana.sql`, `04_fonte_trafego.sql`, `05_data_especial.sql`
   - `06_faixas_page_value.sql`: faixa zero e quartis do page value
   - `07_faixas_bounce_exit.sql`: quartis de bounce e de saída
   - `08_profundidade.sql`: faixas de páginas de produto vistas
   - `09_cubo_painel.sql`: tabela agregada que o painel usa para os filtros
3. **Teste estatístico** em Python (numpy): qui-quadrado e intervalo de confiança da diferença de proporções.
4. **Gráficos** em [`graficos/`](graficos/), feitos com matplotlib.
5. **Painel interativo** de uma página: [`painel.html`](painel.html) ([ver online](https://carvalhoo3.github.io/conversao-loja-online/painel.html)). Filtro por mês e tipo de visitante com números e três gráficos que mudam juntos (faixas de page value, mês e páginas de produto), alternância entre bounce e saída, entre fonte de tráfego, data especial e fim de semana, e tabela ordenável. Os gráficos são desenhados no navegador a partir dos resultados das consultas, sem biblioteca externa. Sem JavaScript, a página mostra as imagens e os números. O `analise.py` monta o painel a partir do modelo `painel_modelo.html`.

Trecho da consulta `06_faixas_page_value.sql`, com CTE e função de janela (`CUME_DIST`) para montar os quartis sem separar valores iguais:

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
SELECT ordem,
       COUNT(*)                         AS sessoes,
       ROUND(100.0 * AVG(comprou), 1)   AS taxa_conversao,
       ROUND(100.0 * SUM(comprou) / SUM(SUM(comprou)) OVER (), 1) AS pct_das_compras
FROM faixas
GROUP BY ordem;
```

## Cuidados nas contas

- **Page value anda junto com a compra (relação circular).** O Google Analytics dá valor às páginas vistas antes de uma compra, e quem compra passa pelo checkout. Então sessões que compram quase sempre têm page value. O número serve de diagnóstico de onde a sessão para; não prova que levar alguém a uma página com valor faz a pessoa comprar.
- **Faixas por quartil.** 77,9% das sessões têm page value zero, então quartis na base toda não separariam nada. Por isso o page value tem uma faixa "zero" e quartis só entre as sessões com valor. No bounce, 44,8% das sessões têm bounce igual a zero (chave `pct_bounce_zero` em `numeros.json`), mais que um quartil. Como valores iguais nunca são separados, nenhuma sessão fica no primeiro quartil: o primeiro grupo vai até 0,31% e junta 50,0% das sessões (`resultados/07_faixas_bounce_exit.csv`). Os rótulos das faixas usam "até" e "acima de" para não parecer que se sobrepõem.
- **Códigos sem nome.** Fonte de tráfego, região, navegador e sistema vêm só como números. Dá para comparar as fontes, mas não dizer qual é anúncio, busca ou e-mail.
- **Meses faltando e um ano só.** Não há janeiro nem abril, e fevereiro tem só 184 sessões. É um único ano de dados, então a alta de novembro pode não se repetir. As sessões perto de data especial caem só em fevereiro e maio, meses que já convertem menos, então a conversão menor perto da data pode ser efeito do mês.
- **Linhas repetidas.** 125 linhas são idênticas a outra (chave `linhas_duplicadas` em `resultados/numeros.json`). Segundo a fonte, cada linha é uma sessão de um usuário diferente, então todas ficaram.
- **Associação, não causa.** Nenhum número aqui mede efeito de uma ação; para isso a loja precisaria de um teste A/B.

## Conclusões

Números gerados pelo `analise.py` (também em `resultados/conclusoes.md` e `resultados/numeros.json`):

1. Conversão geral: das 12.330 sessões, 1.908 terminaram em compra, uma taxa de 15,5%. A base cobre 10 meses (não tem janeiro nem abril).
2. Onde a sessão se perde (diagnóstico): 77,9% das sessões nunca passaram por uma página com page value (valor ligado a compras no Google Analytics), e só 3,9% delas compraram. Nas sessões com valor maior que zero a taxa é 56,3%, e elas concentram 80,6% das compras. No quartil mais alto (page value acima de 34,75) a conversão chega a 78,0%. A relação é em parte circular: quem compra passa pelas páginas de compra, e são elas que recebem page value.
3. Visitante novo e recorrente: o novo converte 24,9% contra 13,9% do recorrente, uma diferença de 11,0 pontos percentuais (intervalo de confiança de 95%: 8,8 a 13,1, acima de zero: o novo converte mais nesta base). O qui-quadrado deu 134,7 (p-valor menor que 0,001). Os recorrentes são 85,6% das sessões. É associação, não causa: o teste não controla mês nem fonte de tráfego.
4. Mês: novembro tem a maior conversão (25,4%) e sozinho responde por 39,8% das compras; fevereiro tem a menor (1,6%). Maio é o mês com mais sessões (27,3%), mas converte 10,9%. É um único ano de dados.
5. Perto de data especial a conversão é menor: 6,2% nas 1.251 sessões perto de uma data, contra 16,5% nas demais; essas sessões caem só em fevereiro e maio, meses que já convertem menos, então a queda pode ser efeito do mês. Fim de semana converte 17,4% e dia útil 14,9%. Entre as 11 fontes de tráfego com 100 sessões ou mais, a taxa vai de 5,8% (fonte 13) a 27,7% (fonte 8); a base não diz que canal é cada código.
6. Navegação: sessões que viram até 5 páginas de produto são 19,2% do total e convertem 4,3%; as que viram mais de 40 convertem 24,1%. Nas sessões que passam por páginas de muita saída (quartil mais alto, acima de 4,99%) a conversão é 3,0%, contra 26,7% no quartil mais baixo. No bounce, o quartil mais alto (acima de 1,68%) converte 4,7%. São sinais de onde olhar, não prova de que essas páginas afastam o cliente.

![Conversão por mês](graficos/conversao_por_mes.png)

![Conversão por faixa de bounce e de saída](graficos/conversao_bounce_saida.png)

## Recomendação para a loja

1. Usar o page value como diagnóstico do funil: 77,9% das sessões não chegam a nenhuma página com valor (3,9% compram, contra 56,3% das que chegam). A relação é em parte circular, porque quem compra passa pelo checkout; o passo útil é descobrir em que página essas sessões param e testar mudanças nela.
2. Começar a investigação pelas páginas de maior taxa de saída e de bounce: as sessões que passam por elas convertem pouco (3,0% no quartil de saída mais alto). É um sinal de onde olhar; só um teste A/B mostra se mudar a página aumenta a venda.
3. Separar a comunicação do visitante recorrente, que converte 13,9% e é a maioria das sessões, por exemplo com lembrete de carrinho e oferta de retorno, e medir o efeito com um teste A/B.
4. Preparar estoque e atendimento para novembro, o mês de maior conversão nesta base. É um único ano, então a alta pode não se repetir, e conversão alta não prova que mais mídia nesse mês dá retorno. Também não contar com aumento de compra só por estar perto de uma data especial.

## Como rodar

Foi feito com Python 3.12; as versões dos pacotes estão em [`requirements.txt`](requirements.txt):

```
python -m pip install -r requirements.txt
```

Depois, dentro da pasta do projeto:

```
python -I analise.py
```

O script baixa o zip da UCI para `dados/` na primeira vez (ou use o comando abaixo no PowerShell) e gera `resultados/`, `graficos/` e `painel.html` em poucos segundos. O `-I` faz o Python ignorar pacotes instalados só para o seu usuário; se aparecer "No module named pandas", rode sem o `-I` ou use um ambiente virtual.

```powershell
mkdir dados
curl.exe -L -o dados\online_shoppers.zip "https://archive.ics.uci.edu/static/public/468/online+shoppers+purchasing+intention+dataset.zip"
```

## Ferramentas

SQL (SQLite, com CTE e funções de janela), Python, pandas, numpy, matplotlib, Pillow, HTML/CSS/JavaScript. Testes do painel com Playwright.
