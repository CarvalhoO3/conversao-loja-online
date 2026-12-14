# Memo: where an online store loses the sale, and what to test first

[Versão em português](README.md)

> To: whoever runs an online store's funnel
>
> From: Luan Carvalho
>
> Subject: at which point does a session stop turning into a purchase?
>
> Data: 12,330 sessions over one year, 1,908 purchases (15.5%)
>
> Dashboard: [open it](https://carvalhoo3.github.io/conversao-loja-online/painel.html) (in Portuguese, filters by month and visitor type)

**77.9% of sessions never reach a page with purchase value (Google Analytics page value), and only 3.9% of them buy (95% interval: 3.5% to 4.3%).** Sessions that reach one convert at 56.3% (54.5% to 58.2%) and account for 80.6% of purchases. The store loses most people before they get to the pages that lead to checkout, and that is where I would start.

![Conversion by page value band](graficos/conversao_page_value.png)

## Proposal

1. Find the page where sessions without page value stop, and test changes there.
2. Start with high-exit and high-bounce pages: sessions in the top exit quartile convert 3.0%, against 26.7% in the bottom one.
3. Test a separate message for returning visitors (85.6% of sessions, 13.9% conversion, against 24.9% for new visitors), measured with an A/B test.
4. Prepare stock and support for November (25.4% conversion, 39.8% of purchases).

None of these has a proven effect in this data; only an A/B test in the store can show it.

## The query behind the main number

Page value is zero for most sessions, so quartiles over the whole table would put zero in three of them. [`sql/06_faixas_page_value.sql`](sql/06_faixas_page_value.sql) keeps zero as its own band and builds quartiles of the positive values with `CUME_DIST()` inside a CTE, so equal values never land in different bands. `SUM(...) OVER ()` gives each band's share of sessions and purchases. The top quartile (page value above 34.75) converts at 78.0%. The 95% intervals for the with and without page value rates use the Wilson method ([`resultados/12_intervalos_page_value.csv`](resultados/12_intervalos_page_value.csv)).

## New vs returning visitors

A chi-square test on the 2x2 table (numpy) gives 134.7 with 1 degree of freedom and a p-value below 0.001. The 95% confidence interval for the 11.0-point gap is 8.8 to 13.1 points, entirely above zero.

I suspected the month: if new visitors were concentrated in November, the calendar could explain the gap. So I repeated the comparison within each month with a Mantel-Haenszel test ([`sql/11_novo_recorrente_por_mes.sql`](sql/11_novo_recorrente_por_mes.sql) feeds it). The month-adjusted odds ratio for new visitors is 1.94 (95% interval: 1.71 to 2.20), close to the crude 2.05, and new visitors convert more in 9 of the 10 months. The size of the gap does change from month to month: the Breslow-Day test (with Tarone's correction) gives 45.3 with 9 degrees of freedom and a p-value below 0.001. In the 6 months with at least 100 sessions of each type, the odds ratio ranges from 1.13 in October to 3.81 in May, always above 1, so I read 1.94 as a summary of the year ([`resultados/14_razao_chances_por_mes.csv`](resultados/14_razao_chances_por_mes.csv)). Traffic source is still not controlled, and neither test says why new visitors buy more.

## Risks in this reading

Page value moves with the purchase itself: buyers pass through checkout, which gets the value. It locates where sessions stop and cannot show that sending someone to such a page makes them buy.

One year only, with no January or April. Sessions near special days fall only in February and May, months that already convert less.

## Decisions and what went wrong

`analise.py` checks the data (row count, known months and visitor types, no negatives or blanks) and stops if any check or text premise fails. One of those checks failed the first time I ran the new interval code: SQLite gave 3.9 for the no-page-value rate, Python stored 3.85, and numpy rounded it to 3.8. Both numbers were right, so I replaced the equality with a 0.05-point tolerance and kept the check.

## Next steps

A logistic regression with visitor type, month and traffic source together. Asking the store for the page path of each session, since this data only has per-session counts. Repeating the analysis with another year.

## Data and license

[Online Shoppers Purchasing Intention Dataset](https://archive.ics.uci.edu/dataset/468/online+shoppers+purchasing+intention+dataset), UCI Machine Learning Repository, license [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Sakar, C. O.; Polat, S. O.; Katircioglu, M.; Kastro, Y. (2019). Neural Computing and Applications, 31, 6893-6908. DOI [10.1007/s00521-018-3523-0](https://doi.org/10.1007/s00521-018-3523-0). It is a public research dataset downloaded from UCI (not from Kaggle), and I did not generate or simulate any data; the store's name and the year are not disclosed. Code license: MIT ([LICENSE](LICENSE)).

## Check the numbers

```
python -m pip install -r requirements.txt
python -I analise.py
```
