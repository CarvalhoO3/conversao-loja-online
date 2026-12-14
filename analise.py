"""
Conversão de uma loja online: quais sessões viram compra e onde a loja perde o cliente.

Base: Online Shoppers Purchasing Intention Dataset (UCI, CC BY 4.0),
12.330 sessões de uma loja online em 1 ano (Sakar et al., 2019).

O que faz:
1. Baixa o zip da UCI para dados/ (se ainda não estiver lá), confere a base
   e grava num banco SQLite (dados/sessoes.sqlite, recriado a cada execução).
2. Roda as consultas da pasta sql/ e salva cada resultado em resultados/.
3. Faz o teste estatístico novo x recorrente (qui-quadrado e intervalo de
   confiança da diferença de proporções, com numpy).
4. Gera os gráficos em graficos/.
5. Escreve resultados/numeros.json, resultados/conclusoes.md e painel.html.

Como rodar:  python -I analise.py
"""
import html
import json
import math
import sqlite3
import sys
import urllib.request
import zipfile
from pathlib import Path
from string import Template

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from PIL import Image

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

PASTA = Path(__file__).resolve().parent
DADOS = PASTA / "dados"
SQL = PASTA / "sql"
GRAFICOS = PASTA / "graficos"
RESULTADOS = PASTA / "resultados"
BANCO = DADOS / "sessoes.sqlite"
ZIP = DADOS / "online_shoppers.zip"
URL = ("https://archive.ics.uci.edu/static/public/468/"
       "online+shoppers+purchasing+intention+dataset.zip")

MESES_EN = {"Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "June": 6,
            "Jul": 7, "Aug": 8, "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12}
MESES = "jan fev mar abr mai jun jul ago set out nov dez".split()
MESES_LONGO = ("janeiro fevereiro março abril maio junho julho agosto setembro "
               "outubro novembro dezembro").split()
VISITANTE = {"Returning_Visitor": "Recorrente", "New_Visitor": "Novo", "Other": "Outro"}
# faixas de páginas de produto vistas na sessão: limites para pd.cut (intervalos
# fechados à direita: (-1, 0] = 0 páginas, (0, 5] = 1 a 5, ...) e o rótulo de cada um
LIMITES_PAGINAS = [-1, 0, 5, 10, 20, 40, 80, float("inf")]
ROTULOS_PAGINAS = ["0", "1 a 5", "6 a 10", "11 a 20", "21 a 40", "41 a 80", "81 ou mais"]
LINHAS_ESPERADAS = 12_330

PETROLEO = "#0F6B5C"
CINZA = "#9A9385"
TEXTO = "#1F2A24"

plt.rcParams.update({
    "font.size": 11,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.edgecolor": "#bdb6a8",
    "axes.titlesize": 13,
    "axes.titleweight": "bold",
    "axes.titlelocation": "left",
    "axes.titlepad": 12,
    "text.color": TEXTO,
    "axes.labelcolor": "#444444",
    "xtick.color": "#444444",
    "ytick.color": "#444444",
})


# ---------- formatação no padrão brasileiro ----------

def br(valor, casas=1):
    texto = f"{valor:,.{casas}f}"
    return texto.replace(",", "_").replace(".", ",").replace("_", ".")


def inteiro(valor):
    return br(int(valor), 0)


def rotulos_faixas(maximos, casas, sufixo=""):
    """Faixas ordenadas sem sobreposição: 'até A', 'acima de A até B', ..., 'acima de Y'.
    Funciona porque valores iguais nunca ficam em faixas diferentes (CUME_DIST)."""
    rotulos = []
    for i, maximo in enumerate(maximos):
        if i == 0:
            rotulos.append(f"até {br(maximo, casas)}{sufixo}")
        elif i == len(maximos) - 1:
            rotulos.append(f"acima de {br(maximos[i - 1], casas)}{sufixo}")
        else:
            rotulos.append(f"acima de {br(maximos[i - 1], casas)} até {br(maximo, casas)}{sufixo}")
    return rotulos


def lista_pt(itens, juncao="e"):
    itens = list(itens)
    return itens[0] if len(itens) == 1 else ", ".join(itens[:-1]) + f" {juncao} " + itens[-1]


# ---------- 1. dados ----------

def baixar():
    DADOS.mkdir(exist_ok=True)
    if not ZIP.exists():
        print(f"Baixando {URL}")
        parcial = ZIP.with_suffix(".part")
        # grava num arquivo .part e só renomeia no fim: um download cortado não vira zip "pronto"
        with urllib.request.urlopen(URL, timeout=60) as resposta, open(parcial, "wb") as destino:
            destino.write(resposta.read())
        parcial.replace(ZIP)
    with zipfile.ZipFile(ZIP) as z:
        nome = [n for n in z.namelist() if n.lower().endswith(".csv")][0]
        with z.open(nome) as f:
            return pd.read_csv(f)


def preparar(bruto):
    """Confere a base (para com erro se algo fugir do esperado) e renomeia as colunas."""
    print("Conferência dos dados")
    print(f"  {inteiro(len(bruto))} linhas, {bruto.shape[1]} colunas, "
          f"{int(bruto.isna().sum().sum())} valores vazios")
    # linhas idênticas existem (sessões curtas com os mesmos números), mas cada linha
    # é uma sessão de um usuário diferente segundo a fonte: ficam todas
    print(f"  {int(bruto.duplicated().sum())} linhas idênticas a outra (mantidas: cada linha é uma sessão)")
    meses_fora = set(bruto["Month"]) - set(MESES_EN)
    tipos_fora = set(bruto["VisitorType"]) - set(VISITANTE)
    print(f"  Meses desconhecidos: {meses_fora or 'nenhum'}; tipos de visitante desconhecidos: {tipos_fora or 'nenhum'}")
    for col in ("BounceRates", "ExitRates"):
        print(f"  {col} entre {bruto[col].min()} e {bruto[col].max()}")
    negativos = int((bruto.select_dtypes("number") < 0).sum().sum())
    print(f"  Valores negativos: {negativos}; SpecialDay valores: {sorted(bruto['SpecialDay'].unique())}")
    assert len(bruto) == LINHAS_ESPERADAS, f"esperava {LINHAS_ESPERADAS} linhas, veio {len(bruto)}"
    assert not meses_fora, f"meses desconhecidos: {meses_fora}"
    assert not tipos_fora, f"tipos de visitante desconhecidos: {tipos_fora}"
    assert negativos == 0, "há valores negativos na base"
    assert int(bruto.isna().sum().sum()) == 0, "há valores vazios na base"
    assert bruto[["BounceRates", "ExitRates"]].max().max() <= 1, "taxa acima de 100%"

    df = pd.DataFrame({
        "paginas_admin": bruto["Administrative"],
        "tempo_admin": bruto["Administrative_Duration"],
        "paginas_info": bruto["Informational"],
        "tempo_info": bruto["Informational_Duration"],
        "paginas_produto": bruto["ProductRelated"],
        "tempo_produto": bruto["ProductRelated_Duration"],
        "bounce": bruto["BounceRates"],
        "saida": bruto["ExitRates"],
        "page_value": bruto["PageValues"],
        "data_especial": bruto["SpecialDay"],
        "mes": bruto["Month"].map(MESES_EN),
        "sistema": bruto["OperatingSystems"],
        "navegador": bruto["Browser"],
        "regiao": bruto["Region"],
        "trafego": bruto["TrafficType"],
        "visitante": bruto["VisitorType"].map(VISITANTE),
        "fim_de_semana": bruto["Weekend"].astype(int),
        "comprou": bruto["Revenue"].astype(int),
    })
    df["mes_nome"] = df["mes"].map(lambda m: MESES[m - 1])
    faixa = pd.cut(df["paginas_produto"], bins=LIMITES_PAGINAS, labels=False)
    assert faixa.notna().all(), "sessão sem faixa de páginas de produto"
    df["faixa_paginas_ordem"] = faixa.astype(int)
    df["faixa_paginas"] = df["faixa_paginas_ordem"].map(dict(enumerate(ROTULOS_PAGINAS)))
    return df, int(bruto.duplicated().sum())


def carregar_banco(df):
    BANCO.unlink(missing_ok=True)
    con = sqlite3.connect(BANCO)
    df.to_sql("sessoes", con, index=False)
    con.commit()
    return con


def rodar_consultas(con):
    RESULTADOS.mkdir(exist_ok=True)
    resultados = {}
    for arquivo in sorted(SQL.glob("*.sql")):
        df = pd.read_sql_query(arquivo.read_text(encoding="utf-8"), con)
        df.to_csv(RESULTADOS / f"{arquivo.stem}.csv", index=False, encoding="utf-8-sig")
        resultados[arquivo.stem] = df
        if arquivo.stem != "09_cubo_painel":
            print(f"\n{arquivo.name}\n{df.to_string(index=False)}")
    return resultados


# ---------- 2. teste estatístico: novo x recorrente ----------

def teste_novo_recorrente(vis):
    """Qui-quadrado 2x2 (sem correção de Yates) e IC 95% da diferença de proporções.
    p-valor com 1 grau de liberdade: P(X > q) = erfc(sqrt(q / 2))."""
    linhas = vis.set_index("visitante").loc[["Novo", "Recorrente"]]
    compras = linhas["compras"].to_numpy(dtype=float)
    sessoes = linhas["sessoes"].to_numpy(dtype=float)
    observado = np.column_stack([compras, sessoes - compras])
    esperado = observado.sum(axis=1, keepdims=True) * observado.sum(axis=0) / observado.sum()
    qui2 = float(((observado - esperado) ** 2 / esperado).sum())
    p_valor = math.erfc(math.sqrt(qui2 / 2))

    p1, p2 = compras / sessoes
    dif = p1 - p2
    erro = math.sqrt(p1 * (1 - p1) / sessoes[0] + p2 * (1 - p2) / sessoes[1])
    ic = (dif - 1.96 * erro, dif + 1.96 * erro)
    teste = pd.DataFrame([{
        "taxa_novo_pct": round(100 * p1, 2),
        "taxa_recorrente_pct": round(100 * p2, 2),
        "diferenca_pp": round(100 * dif, 2),
        "ic95_min_pp": round(100 * ic[0], 2),
        "ic95_max_pp": round(100 * ic[1], 2),
        "qui_quadrado": round(qui2, 1),
        "graus_liberdade": 1,
        "p_valor": p_valor,
        "razao_taxas": round(p1 / p2, 2),
    }])
    teste.to_csv(RESULTADOS / "10_teste_novo_recorrente.csv", index=False, encoding="utf-8-sig")
    print(f"\nTeste novo x recorrente\n{teste.to_string(index=False)}")
    return teste.iloc[0]


def wilson(compras, sessoes, z=1.96):
    """Intervalo de Wilson para uma proporção (em %). Fica dentro de 0 a 100 mesmo com taxa baixa."""
    p = compras / sessoes
    centro = (p + z * z / (2 * sessoes)) / (1 + z * z / sessoes)
    meia = z * math.sqrt(p * (1 - p) / sessoes + z * z / (4 * sessoes ** 2)) / (1 + z * z / sessoes)
    return 100 * (centro - meia), 100 * (centro + meia)


def intervalos_page_value(pv):
    """IC 95% da conversão das sessões sem e com page value (contagens da consulta 06)."""
    grupos = {"Sem page value": pv[pv["ordem"] == 0], "Com page value": pv[pv["ordem"] > 0]}
    linhas = []
    for nome, df in grupos.items():
        sessoes, compras = int(df["sessoes"].sum()), int(df["compras"].sum())
        ic = wilson(compras, sessoes)
        linhas.append({"grupo": nome, "sessoes": sessoes, "compras": compras,
                       "taxa_pct": round(100 * compras / sessoes, 2),
                       "ic95_min_pct": round(ic[0], 2), "ic95_max_pct": round(ic[1], 2)})
    tabela = pd.DataFrame(linhas)
    tabela.to_csv(RESULTADOS / "12_intervalos_page_value.csv", index=False, encoding="utf-8-sig")
    print(f"\nIntervalos de 95% (Wilson)\n{tabela.to_string(index=False)}")
    return tabela.set_index("grupo")


def qui2_cauda(x, gl):
    """P(qui-quadrado com gl graus de liberdade > x), pela função gama incompleta
    regularizada (série quando x é pequeno, fração contínua quando é grande)."""
    s, z = gl / 2, x / 2
    if z <= 0:
        return 1.0
    log_frente = s * math.log(z) - z - math.lgamma(s)
    if z < s + 1:
        termo = soma = 1 / s
        k = s
        while abs(termo) > abs(soma) * 1e-15:
            k += 1
            termo *= z / k
            soma += termo
        return 1 - soma * math.exp(log_frente)
    b, c, d = z + 1 - s, 1e300, 1 / (z + 1 - s)
    h = d
    for i in range(1, 500):
        an = -i * (i - s)
        b += 2
        d = an * d + b
        d = 1e-300 if abs(d) < 1e-300 else d
        c = b + an / c
        c = 1e-300 if abs(c) < 1e-300 else c
        d = 1 / d
        h *= d * c
        if abs(d * c - 1) < 1e-15:
            break
    return math.exp(log_frente) * h


def teste_por_mes(por_mes):
    """Novo x recorrente controlando o mês: razão de chances de Mantel-Haenszel,
    IC 95% de Robins-Breslow-Greenland e qui-quadrado de Cochran-Mantel-Haenszel
    (sem correção de continuidade). Meses sem um dos dois tipos não entram.
    Também testa se a razão de chances muda de um mês para outro (Breslow-Day)
    e grava a razão de chances de cada mês em 14_razao_chances_por_mes.csv."""
    m = por_mes[(por_mes["novo_sessoes"] > 0) & (por_mes["rec_sessoes"] > 0)]
    a = m["novo_compras"].to_numpy(dtype=float)
    b = m["novo_sessoes"].to_numpy(dtype=float) - a
    c = m["rec_compras"].to_numpy(dtype=float)
    d = m["rec_sessoes"].to_numpy(dtype=float) - c
    n = a + b + c + d
    r, s = a * d / n, b * c / n
    p, q = (a + d) / n, (b + c) / n
    razao = r.sum() / s.sum()
    var_log = ((p * r).sum() / (2 * r.sum() ** 2)
               + (p * s + q * r).sum() / (2 * r.sum() * s.sum())
               + (q * s).sum() / (2 * s.sum() ** 2))
    erro = math.sqrt(var_log)
    n1, n0, m1, m0 = a + b, c + d, a + c, b + d
    esperado = n1 * m1 / n
    variancia = n1 * n0 * m1 * m0 / (n ** 2 * (n - 1))
    qui2 = float((a - esperado).sum() ** 2 / variancia.sum())
    bruta = (a.sum() * d.sum()) / (b.sum() * c.sum())
    # Breslow-Day com a correção de Tarone: a razão de chances é a mesma em todos os meses?
    # Para cada mês, acha o número de compras do novo que daria a razão comum (raiz da
    # equação do 2º grau dentro dos limites da tabela) e compara com o observado.
    esperado_bd, var_bd = [], []
    for ai, n1i, n0i, m1i in zip(a, n1, n0, m1):
        k2, k1, k0 = 1 - razao, n0i - m1i + razao * (n1i + m1i), -razao * n1i * m1i
        raizes = [(-k1 + sinal * math.sqrt(k1 * k1 - 4 * k2 * k0)) / (2 * k2) for sinal in (1, -1)]
        x = next(v for v in raizes if max(0, m1i - n0i) - 1e-9 <= v <= min(n1i, m1i) + 1e-9)
        esperado_bd.append(x)
        var_bd.append(1 / (1 / x + 1 / (n1i - x) + 1 / (m1i - x) + 1 / (n0i - m1i + x)))
    esperado_bd, var_bd = np.array(esperado_bd), np.array(var_bd)
    bd = float(((a - esperado_bd) ** 2 / var_bd).sum() - (a - esperado_bd).sum() ** 2 / var_bd.sum())
    gl_bd = len(m) - 1
    # razão de chances de cada mês (vazia quando uma das quatro contagens é zero)
    por_mes_rc = m[["mes", "mes_nome", "novo_sessoes", "rec_sessoes"]].copy()
    com_zero = (a == 0) | (b == 0) | (c == 0) | (d == 0)
    por_mes_rc["razao_chances"] = np.where(com_zero, np.nan,
                                           np.round(a * d / np.where(com_zero, 1, b * c), 2))
    por_mes_rc.to_csv(RESULTADOS / "14_razao_chances_por_mes.csv", index=False, encoding="utf-8-sig")
    grandes = por_mes_rc[(por_mes_rc["novo_sessoes"] >= 100) & (por_mes_rc["rec_sessoes"] >= 100)]
    rc_min, rc_max = grandes.loc[grandes["razao_chances"].idxmin()], grandes.loc[grandes["razao_chances"].idxmax()]
    print(f"\nRazão de chances por mês\n{por_mes_rc.to_string(index=False)}")
    tabela = pd.DataFrame([{
        "meses_usados": len(m),
        "razao_chances_bruta": round(bruta, 2),
        "razao_chances_mh": round(razao, 2),
        "ic95_min": round(math.exp(math.log(razao) - 1.96 * erro), 2),
        "ic95_max": round(math.exp(math.log(razao) + 1.96 * erro), 2),
        "qui_quadrado_cmh": round(qui2, 1),
        "p_valor": math.erfc(math.sqrt(qui2 / 2)),
        "meses_novo_maior": int((m["taxa_novo"] > m["taxa_rec"]).sum()),
        "breslow_day_tarone": round(bd, 1),
        "breslow_day_gl": gl_bd,
        "breslow_day_p_valor": qui2_cauda(bd, gl_bd),
        "meses_100_sessoes": len(grandes),
        "rc_mes_min": rc_min["razao_chances"],
        "rc_mes_min_nome": rc_min["mes_nome"],
        "rc_mes_max": rc_max["razao_chances"],
        "rc_mes_max_nome": rc_max["mes_nome"],
    }])
    tabela.to_csv(RESULTADOS / "13_teste_por_mes.csv", index=False, encoding="utf-8-sig")
    print(f"\nNovo x recorrente dentro do mês (Mantel-Haenszel)\n{tabela.to_string(index=False)}")
    return tabela.iloc[0]


# ---------- 3. gráficos ----------

def salvar(fig, nome):
    fig.tight_layout()
    fig.savefig(GRAFICOS / nome, dpi=150, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def colunas(ax, rotulos, valores, cores, texto_valor, media=None):
    ax.bar(range(len(valores)), valores, color=cores, width=0.66)
    for x, (v, t) in enumerate(zip(valores, texto_valor)):
        ax.text(x, v + max(valores) * 0.02, t, ha="center", fontsize=9.5)
    ax.set_xticks(range(len(valores)))
    ax.set_xticklabels(rotulos)
    ax.set_ylim(0, max(valores) * 1.2)
    ax.grid(axis="y", color="#ece6da")
    ax.set_axisbelow(True)
    if media is not None:
        ax.axhline(media, color=TEXTO, linewidth=1, linestyle=(0, (3, 3)), zorder=3)
        ax.text(len(valores) - 0.5, media, f"média geral {br(media)}%", fontsize=9,
                ha="right", va="bottom")


def grafico_page_value(pv, geral):
    positivos = pv[pv["ordem"] > 0]
    rotulos = ["Zero"] + [f"{f}\n{r}" for f, r in zip(
        positivos["faixa"], rotulos_faixas(list(positivos["valor_max"]), 2))]
    cores = [CINZA] + [PETROLEO] * (len(pv) - 1)
    fig, ax = plt.subplots(figsize=(9, 4.6))
    textos = [f"{br(t)}%\n({br(p)}% das sessões)" for t, p in zip(pv["taxa_conversao"], pv["participacao_pct"])]
    colunas(ax, rotulos, pv["taxa_conversao"], cores, textos, media=geral["taxa_conversao"])
    ax.tick_params(axis="x", labelsize=9)
    ax.set_ylabel("% das sessões que compraram")
    ax.set_xlabel("Page value da sessão (zero e quartis das sessões com valor maior que zero)")
    ax.set_title("Conversão por faixa de page value")
    salvar(fig, "conversao_page_value.png")


def grafico_mes(mes, geral):
    fig, ax = plt.subplots(figsize=(9, 4.2))
    cores = [PETROLEO if t >= geral["taxa_conversao"] else CINZA for t in mes["taxa_conversao"]]
    colunas(ax, mes["mes_nome"], mes["taxa_conversao"], cores,
            [br(t) for t in mes["taxa_conversao"]], media=geral["taxa_conversao"])
    ax.set_ylabel("% das sessões que compraram")
    faltando = [MESES_LONGO[m - 1] for m in range(1, 13) if m not in set(mes["mes"])]
    ax.set_title(f"Conversão por mês (a base não tem {lista_pt(faltando, 'nem')})")
    salvar(fig, "conversao_por_mes.png")


def grafico_visitante(vis, teste):
    df = vis[vis["visitante"] != "Outro"]
    fig, ax = plt.subplots(figsize=(7, 3.6))
    # cor pelo nome: o visitante novo é o destaque
    cores = [PETROLEO if v == "Novo" else CINZA for v in df["visitante"]]
    ax.barh(range(len(df)), df["taxa_conversao"], color=cores, height=0.55)
    ax.set_yticks(range(len(df)))
    ax.set_yticklabels([f"{v}\n({inteiro(s)} sessões)" for v, s in zip(df["visitante"], df["sessoes"])])
    ax.invert_yaxis()
    for y, t in enumerate(df["taxa_conversao"]):
        ax.text(t, y, f"  {br(t)}%", va="center", fontsize=10)
    ax.set_xlim(0, df["taxa_conversao"].max() * 1.3)
    ax.xaxis.set_visible(False)
    ax.spines["bottom"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.set_title(f"Conversão por tipo de visitante\ndiferença de {br(teste['diferenca_pp'])} p.p. "
                 f"(IC 95%: {br(teste['ic95_min_pp'])} a {br(teste['ic95_max_pp'])})")
    salvar(fig, "conversao_por_visitante.png")


def grafico_profundidade(prof, geral):
    fig, ax = plt.subplots(figsize=(9, 4.2))
    cores = [PETROLEO if t >= geral["taxa_conversao"] else CINZA for t in prof["taxa_conversao"]]
    colunas(ax, prof["faixa"], prof["taxa_conversao"], cores,
            [br(t) for t in prof["taxa_conversao"]], media=geral["taxa_conversao"])
    ax.set_xlabel("Páginas de produto vistas na sessão")
    ax.set_ylabel("% das sessões que compraram")
    ax.set_title("Conversão por profundidade de navegação")
    salvar(fig, "conversao_por_profundidade.png")


def grafico_bounce_exit(be, geral):
    fig, eixos = plt.subplots(1, 2, figsize=(12, 4.4), sharey=True)
    for ax, medida in zip(eixos, ["Bounce", "Saída"]):
        df = be[be["medida"] == medida]
        rotulos = [r.replace(" até ", "\naté ") for r in rotulos_faixas(list(df["taxa_max_pct"]), 2, "%")]
        cores = [PETROLEO if t >= geral["taxa_conversao"] else CINZA for t in df["taxa_conversao"]]
        colunas(ax, rotulos, df["taxa_conversao"], cores,
                [f"{br(t)}%" for t in df["taxa_conversao"]], media=geral["taxa_conversao"])
        ax.set_title(f"Taxa de {medida.lower()} das páginas vistas", fontsize=11.5)
    eixos[0].set_ylabel("% das sessões que compraram")
    fig.suptitle("Conversão por faixa (quartis) de bounce e de saída", x=0.01, ha="left",
                 fontsize=13, fontweight="bold")
    salvar(fig, "conversao_bounce_saida.png")


def grafico_trafego(traf, geral):
    df = traf[traf["fonte_grande"] == 1].sort_values("taxa_conversao", ascending=False)
    fig, ax = plt.subplots(figsize=(9, 4.4))
    cores = [PETROLEO if t >= geral["taxa_conversao"] else CINZA for t in df["taxa_conversao"]]
    colunas(ax, [f"fonte {t}" for t in df["trafego"]], df["taxa_conversao"], cores,
            [br(t) for t in df["taxa_conversao"]], media=geral["taxa_conversao"])
    ax.tick_params(axis="x", labelrotation=45)
    ax.set_ylabel("% das sessões que compraram")
    ax.set_title("Conversão por fonte de tráfego (fontes com 100 sessões ou mais)")
    salvar(fig, "conversao_por_trafego.png")


# ---------- 4. números e conclusões ----------

def calcular_numeros(r, teste, duplicadas, ic_pv, mh):
    g = r["00_visao_geral"].iloc[0]
    mes = r["01_conversao_por_mes"]
    vis = r["02_conversao_por_visitante"].set_index("visitante")
    fds = r["03_fim_de_semana"].set_index("dia")
    traf = r["04_fonte_trafego"]
    esp = r["05_data_especial"]
    pv = r["06_faixas_page_value"].set_index("ordem")
    be = r["07_faixas_bounce_exit"]
    prof = r["08_profundidade"].set_index("ordem")

    melhor_mes = mes.loc[mes["taxa_conversao"].idxmax()]
    pior_mes = mes.loc[mes["taxa_conversao"].idxmin()]
    maior_mes = mes.loc[mes["sessoes"].idxmax()]
    grandes = traf[traf["fonte_grande"] == 1]
    tr_max = grandes.loc[grandes["taxa_conversao"].idxmax()]
    tr_min = grandes.loc[grandes["taxa_conversao"].idxmin()]
    longe = esp[esp["data_especial"] == 0].iloc[0]
    perto_sessoes = int(esp.loc[esp["data_especial"] > 0, "sessoes"].sum())
    perto_compras = int(esp.loc[esp["data_especial"] > 0, "compras"].sum())
    perto_taxa = 100 * perto_compras / perto_sessoes
    bounce = be[be["medida"] == "Bounce"].reset_index(drop=True)
    saida = be[be["medida"] == "Saída"].reset_index(drop=True)
    prof_ate5 = prof.loc[[0, 1]]
    prof_ate5_pct = prof_ate5["participacao_pct"].sum()
    prof_ate5_taxa = 100 * prof_ate5["compras"].sum() / prof_ate5["sessoes"].sum()
    prof_mais40 = prof.loc[[5, 6]]
    prof_mais40_taxa = 100 * prof_mais40["compras"].sum() / prof_mais40["sessoes"].sum()
    p_txt = "menor que 0,001" if teste["p_valor"] < 0.001 else br(teste["p_valor"], 3)
    faltando = [MESES_LONGO[m - 1] for m in range(1, 13) if m not in set(mes["mes"])]
    meses_esp = sorted({MESES.index(n) + 1 for linha in esp.loc[esp["data_especial"] > 0, "meses"]
                        for n in linha.split(",")})
    taxa_mes = mes.set_index("mes")["taxa_conversao"]
    # premissas dos textos fixos: se a base mudar, o script para em vez de escrever algo falso
    assert all(taxa_mes[m] < g["taxa_conversao"] for m in meses_esp), "meses de data especial não convertem menos"
    assert perto_taxa < longe["taxa_conversao"], "perto de data especial não converte menos"
    assert list(pv["taxa_conversao"]) == sorted(pv["taxa_conversao"]), "page value não cresce com a conversão"
    assert bounce.iloc[0]["quartil"] > 1 and g["pct_bounce_zero"] > 25, "premissa do texto de bounce mudou"
    if teste["ic95_min_pp"] > 0:
        ic_lado, resposta_vis = "acima de zero: o novo converte mais nesta base", "Sim."
    elif teste["ic95_max_pp"] < 0:
        ic_lado, resposta_vis = "abaixo de zero: o novo converte menos nesta base", "Não, compra menos."
    else:
        ic_lado, resposta_vis = "passa pelo zero: a diferença pode ser acaso", "Não dá para dizer."
    # o texto diz que o novo continua à frente dentro do mês: o script confere antes de escrever
    assert mh["ic95_min"] > 1, "dentro do mês o novo deixou de converter mais"
    assert mh["rc_mes_min"] > 1, "em algum mês grande o novo deixou de converter mais"
    # as taxas do texto (consulta 00) e as dos intervalos (consulta 06) vêm de contas diferentes
    assert abs(ic_pv.loc["Sem page value", "taxa_pct"] - g["taxa_sem_page_value"]) <= 0.05
    assert abs(ic_pv.loc["Com page value", "taxa_pct"] - g["taxa_com_page_value"]) <= 0.05

    t = {
        "sessoes": inteiro(g["sessoes"]),
        "compras": inteiro(g["compras"]),
        "taxa": br(g["taxa_conversao"]),
        "meses": inteiro(g["meses_com_dados"]),
        "pct_sem_pv": br(g["pct_sem_page_value"]),
        "taxa_sem_pv": br(g["taxa_sem_page_value"]),
        "taxa_com_pv": br(g["taxa_com_page_value"]),
        "pct_compras_com_pv": br(g["pct_compras_com_page_value"]),
        "pct_comprou": br(g["pct_comprou"]),
        "pct_valor_sem_compra": br(g["pct_valor_sem_compra"]),
        "pct_sem_valor_sem_compra": br(g["pct_sem_valor_sem_compra"]),
        "pv_q4_taxa": br(pv.loc[4, "taxa_conversao"]),
        "pv_q4_min": br(pv.loc[3, "valor_max"], 2),
        "melhor_mes": MESES_LONGO[melhor_mes["mes"] - 1],
        "melhor_mes_taxa": br(melhor_mes["taxa_conversao"]),
        "melhor_mes_pct_compras": br(melhor_mes["pct_das_compras"]),
        "pior_mes": MESES_LONGO[pior_mes["mes"] - 1],
        "melhor_mes_cap": MESES_LONGO[melhor_mes["mes"] - 1].capitalize(),
        "novo_compras": inteiro(vis.loc["Novo", "compras"]),
        "rec_compras": inteiro(vis.loc["Recorrente", "compras"]),
        "pior_mes_taxa": br(pior_mes["taxa_conversao"]),
        "maior_mes": MESES_LONGO[maior_mes["mes"] - 1],
        "maior_mes_pct": br(maior_mes["participacao_pct"]),
        "maior_mes_taxa": br(maior_mes["taxa_conversao"]),
        "novo_taxa": br(vis.loc["Novo", "taxa_conversao"]),
        "novo_sessoes": inteiro(vis.loc["Novo", "sessoes"]),
        "rec_taxa": br(vis.loc["Recorrente", "taxa_conversao"]),
        "rec_sessoes": inteiro(vis.loc["Recorrente", "sessoes"]),
        "rec_pct": br(vis.loc["Recorrente", "participacao_pct"]),
        "rec_paginas": br(vis.loc["Recorrente", "media_paginas_produto"]),
        "novo_paginas": br(vis.loc["Novo", "media_paginas_produto"]),
        "dif_pp": br(teste["diferenca_pp"]),
        "ic_min": br(teste["ic95_min_pp"]),
        "ic_max": br(teste["ic95_max_pp"]),
        "qui2": br(teste["qui_quadrado"]),
        "p_valor": p_txt,
        "fds_taxa": br(fds.loc["Fim de semana", "taxa_conversao"]),
        "util_taxa": br(fds.loc["Dia útil", "taxa_conversao"]),
        "tr_max": inteiro(tr_max["trafego"]),
        "tr_max_taxa": br(tr_max["taxa_conversao"]),
        "tr_min": inteiro(tr_min["trafego"]),
        "tr_min_taxa": br(tr_min["taxa_conversao"]),
        "tr_grandes": inteiro(len(grandes)),
        "esp_longe_taxa": br(longe["taxa_conversao"]),
        "esp_perto_taxa": br(perto_taxa),
        "esp_perto_sessoes": inteiro(perto_sessoes),
        "bounce_q_alto_taxa": br(bounce.iloc[-1]["taxa_conversao"]),
        "bounce_q_baixo_pct": br(bounce.iloc[0]["participacao_pct"]),
        "bounce_q_baixo_max": br(bounce.iloc[0]["taxa_max_pct"], 2),
        "bounce_q_alto_lim": br(bounce.iloc[-2]["taxa_max_pct"], 2),
        "pct_bounce_zero": br(g["pct_bounce_zero"]),
        "linhas_duplicadas": inteiro(duplicadas),
        "meses_faltando": lista_pt(faltando, "nem"),
        "meses_especial": lista_pt(MESES_LONGO[m - 1] for m in meses_esp),
        "ic_lado": ic_lado,
        "resposta_vis": resposta_vis,
        "saida_q_alto_taxa": br(saida.iloc[-1]["taxa_conversao"]),
        "saida_q_alto_min": br(saida.iloc[-2]["taxa_max_pct"], 2),
        "saida_q_baixo_taxa": br(saida.iloc[0]["taxa_conversao"]),
        "prof_ate5_pct": br(prof_ate5_pct),
        "prof_ate5_taxa": br(prof_ate5_taxa),
        "prof_mais40_taxa": br(prof_mais40_taxa),
        "sem_pv_ic_min": br(ic_pv.loc["Sem page value", "ic95_min_pct"]),
        "sem_pv_ic_max": br(ic_pv.loc["Sem page value", "ic95_max_pct"]),
        "com_pv_ic_min": br(ic_pv.loc["Com page value", "ic95_min_pct"]),
        "com_pv_ic_max": br(ic_pv.loc["Com page value", "ic95_max_pct"]),
        "sem_pv_sessoes": inteiro(ic_pv.loc["Sem page value", "sessoes"]),
        "sem_pv_compras": inteiro(ic_pv.loc["Sem page value", "compras"]),
        "rc_bruta": br(mh["razao_chances_bruta"], 2),
        "rc_mh": br(mh["razao_chances_mh"], 2),
        "rc_mh_ic_min": br(mh["ic95_min"], 2),
        "rc_mh_ic_max": br(mh["ic95_max"], 2),
        "qui2_cmh": br(mh["qui_quadrado_cmh"]),
        "p_valor_cmh": "menor que 0,001" if mh["p_valor"] < 0.001 else br(mh["p_valor"], 3),
        "mh_meses": inteiro(mh["meses_usados"]),
        "mh_meses_novo_maior": inteiro(mh["meses_novo_maior"]),
        "bd_qui2": br(mh["breslow_day_tarone"]),
        "bd_gl": inteiro(mh["breslow_day_gl"]),
        "bd_p_valor": "menor que 0,001" if mh["breslow_day_p_valor"] < 0.001 else br(mh["breslow_day_p_valor"], 3),
        "rc_meses_grandes": inteiro(mh["meses_100_sessoes"]),
        "rc_mes_min": br(mh["rc_mes_min"], 2),
        "rc_mes_min_nome": MESES_LONGO[MESES.index(mh["rc_mes_min_nome"])],
        "rc_mes_max": br(mh["rc_mes_max"], 2),
        "rc_mes_max_nome": MESES_LONGO[MESES.index(mh["rc_mes_max_nome"])],
    }

    conclusoes = [
        f"Conversão geral: das {t['sessoes']} sessões, {t['compras']} terminaram em compra, "
        f"uma taxa de {t['taxa']}%. A base cobre {t['meses']} meses (não tem {t['meses_faltando']}).",
        f"Onde a sessão se perde (diagnóstico): {t['pct_sem_pv']}% das sessões nunca passaram por uma página "
        f"com page value (valor ligado a compras no Google Analytics), e só {t['taxa_sem_pv']}% "
        f"delas compraram (intervalo de 95%: {t['sem_pv_ic_min']}% a {t['sem_pv_ic_max']}%). Nas sessões com "
        f"valor maior que zero a taxa é {t['taxa_com_pv']}% ({t['com_pv_ic_min']}% a {t['com_pv_ic_max']}%), e "
        f"elas concentram {t['pct_compras_com_pv']}% das compras. No quartil mais alto "
        f"(page value acima de {t['pv_q4_min']}) a conversão chega a {t['pv_q4_taxa']}%. A relação é em "
        f"parte circular: quem compra passa pelas páginas de compra, e são elas que recebem page value.",
        f"Visitante novo e recorrente: o novo converte {t['novo_taxa']}% contra {t['rec_taxa']}% do recorrente, "
        f"uma diferença de {t['dif_pp']} pontos percentuais (intervalo de confiança de 95%: "
        f"{t['ic_min']} a {t['ic_max']}, {t['ic_lado']}). O qui-quadrado deu {t['qui2']} (p-valor {t['p_valor']}). "
        f"Os recorrentes são {t['rec_pct']}% das sessões. Comparando dentro do mesmo mês (Mantel-Haenszel, "
        f"{t['mh_meses']} meses), a razão de chances do novo fica em {t['rc_mh']} (intervalo de 95%: "
        f"{t['rc_mh_ic_min']} a {t['rc_mh_ic_max']}), perto da bruta de {t['rc_bruta']}, e o novo converte mais em "
        f"{t['mh_meses_novo_maior']} dos {t['mh_meses']} meses. O mês explica pouco da diferença; a fonte de "
        f"tráfego segue sem controle, e nada disso diz por que o novo compra mais.",
        f"Mês: {t['melhor_mes']} tem a maior conversão ({t['melhor_mes_taxa']}%) e sozinho responde "
        f"por {t['melhor_mes_pct_compras']}% das compras; {t['pior_mes']} tem a menor ({t['pior_mes_taxa']}%). "
        f"{t['maior_mes'].capitalize()} é o mês com mais sessões ({t['maior_mes_pct']}%), mas converte "
        f"{t['maior_mes_taxa']}%. É um único ano de dados.",
        f"Perto de data especial a conversão é menor: {t['esp_perto_taxa']}% nas {t['esp_perto_sessoes']} sessões "
        f"perto de uma data, contra {t['esp_longe_taxa']}% nas demais; essas sessões caem só em "
        f"{t['meses_especial']}, meses que já convertem menos, então a queda pode ser efeito do mês. "
        f"Fim de semana converte "
        f"{t['fds_taxa']}% e dia útil {t['util_taxa']}%. Entre as {t['tr_grandes']} fontes de tráfego com "
        f"100 sessões ou mais, a taxa vai de {t['tr_min_taxa']}% (fonte {t['tr_min']}) a "
        f"{t['tr_max_taxa']}% (fonte {t['tr_max']}); a base não diz que canal é cada código.",
        f"Navegação: sessões que viram até 5 páginas de produto são {t['prof_ate5_pct']}% do total e "
        f"convertem {t['prof_ate5_taxa']}%; as que viram mais de 40 convertem {t['prof_mais40_taxa']}%. "
        f"Nas sessões que passam por páginas de muita saída (quartil mais alto, acima de {t['saida_q_alto_min']}%) "
        f"a conversão é {t['saida_q_alto_taxa']}%, contra {t['saida_q_baixo_taxa']}% no quartil mais baixo. "
        f"No bounce, o quartil mais alto (acima de {t['bounce_q_alto_lim']}%) converte {t['bounce_q_alto_taxa']}%. "
        f"Isso aponta onde olhar. Para saber se essas páginas afastam o cliente, só testando mudanças nelas.",
    ]
    recomendacao = [
        f"Usar o page value como diagnóstico do funil: {t['pct_sem_pv']}% das sessões não chegam a nenhuma "
        f"página com valor ({t['taxa_sem_pv']}% compram, contra {t['taxa_com_pv']}% das que chegam). A relação "
        "é em parte circular, porque quem compra passa pelo checkout; o passo útil é descobrir em que "
        "página essas sessões param e testar mudanças nela.",
        "Começar a investigação pelas páginas de maior taxa de saída e de bounce: as sessões que passam "
        f"por elas convertem pouco ({t['saida_q_alto_taxa']}% no quartil de saída mais alto). É um sinal de "
        "onde olhar; só um teste A/B mostra se mudar a página aumenta a venda.",
        f"Separar a comunicação do visitante recorrente, que converte {t['rec_taxa']}% e é a maioria das "
        "sessões, por exemplo com lembrete de carrinho e oferta de retorno, e medir o efeito com um teste A/B.",
        f"Preparar estoque e atendimento para {t['melhor_mes']}, o mês de maior conversão nesta base. "
        "É um único ano, então a alta pode não se repetir, e conversão alta não prova que mais mídia "
        "nesse mês dá retorno. Também não contar com aumento de compra só por estar perto de uma data especial.",
    ]
    # os 3 números do cartão do portfólio, das mesmas variáveis do texto
    destaques = [
        {"numero": f"{t['taxa_sem_pv']}%",
         "texto": "compram, entre as sessões que não chegam a página com valor"},
        {"numero": f"{t['dif_pp']} p.p.",
         "texto": f"a mais de conversão do visitante novo (p-valor {t['p_valor']})"},
        {"numero": f"{t['taxa']}%",
         "texto": f"das {t['sessoes']} sessões da loja viram compra"},
    ]
    assert all(len(d["texto"]) <= 70 for d in destaques), "texto de destaque longo demais"
    return t, conclusoes, recomendacao, destaques


# ---------- 5. painel ----------

def gerar_painel(t, recomendacao, r, teste):
    g = r["00_visao_geral"].iloc[0]
    pv = r["06_faixas_page_value"]
    be = r["07_faixas_bounce_exit"]
    dados = {
        "geral": {"taxa": float(g["taxa_conversao"]), "sessoes": int(g["sessoes"]),
                  "compras": int(g["compras"])},
        "faixas_pv": [{"ordem": int(f.ordem), "faixa": f.faixa, "rotulo": rot}
                      for f, rot in zip(pv.itertuples(), ["zero"] + rotulos_faixas(
                          list(pv.loc[pv["ordem"] > 0, "valor_max"]), 1))],
        "faixas_paginas": [{"ordem": o, "faixa": rot} for o, rot in enumerate(ROTULOS_PAGINAS)],
        "cubo": [[int(c.mes), c.visitante, int(c.faixa_pv), int(c.faixa_paginas),
                  int(c.sessoes), int(c.compras)] for c in r["09_cubo_painel"].itertuples()],
        "trafego": [{k: (None if pd.isna(v) else v) for k, v in linha.items()}
                    for linha in r["04_fonte_trafego"].to_dict("records")],
        "especial": r["05_data_especial"].drop(columns="meses").to_dict("records"),
        "bounce_saida": [dict(linha, rotulo=rot) for medida in ("Bounce", "Saída")
                         for linha, rot in zip(
                             be[be["medida"] == medida].to_dict("records"),
                             rotulos_faixas(list(be.loc[be["medida"] == medida, "taxa_max_pct"]), 2, "%"))],
        "fds": r["03_fim_de_semana"].to_dict("records"),
        "teste": {k: (float(v) if isinstance(v, (int, float, np.floating, np.integer)) else v)
                  for k, v in teste.items()},
    }
    valores = {chave: html.escape(str(valor)) for chave, valor in t.items()}
    for coluna in ("pct_comprou", "pct_valor_sem_compra", "pct_sem_valor_sem_compra"):
        valores[coluna + "_css"] = str(float(g[coluna]))
    valores["recomendacoes"] = "\n".join(f"<li>{html.escape(x)}</li>" for x in recomendacao)
    valores["dados_json"] = json.dumps(dados, ensure_ascii=False, allow_nan=False).replace("</", "<\\/")
    modelo = Template((PASTA / "painel_modelo.html").read_text(encoding="utf-8"))
    pagina = modelo.substitute(valores)
    # largura e altura reais de cada imagem de reserva (evita a página pular ao carregar)
    for png in GRAFICOS.glob("*.png"):
        with Image.open(png) as imagem:
            largura, altura = imagem.size
        pagina = pagina.replace(f'src="graficos/{png.name}"',
                                f'src="graficos/{png.name}" width="{largura}" height="{altura}"')
    (PASTA / "painel.html").write_text(pagina, encoding="utf-8")


def imagem_linkedin(t, pv, geral):
    """Imagem 1080x1350 para o post: número principal, gráfico que prova e assinatura."""
    papel, folha = "#F6F1E7", "#FFFDF8"
    fig = plt.figure(figsize=(7.2, 9), dpi=150, facecolor=papel)
    fig.text(0.07, 0.94, "Conversão de uma loja online · " + t["sessoes"] + " sessões",
             fontsize=11, color="#4F5A52", fontweight="bold", va="top")
    fig.text(0.07, 0.895, t["taxa_sem_pv"] + "%", fontsize=64, fontweight="bold", color=TEXTO, va="top")
    fig.text(0.07, 0.735, "das sessões que nunca chegam a uma página\ncom valor de compra terminam em compra.\n"
             f"Elas são {t['pct_sem_pv']}% do total. Com valor, a taxa vai a {t['taxa_com_pv']}%.",
             fontsize=13.5, color=TEXTO, va="top", linespacing=1.45)
    ax = fig.add_axes([0.09, 0.14, 0.84, 0.43], facecolor=folha)
    rotulos = ["Zero"] + [f"Q{int(o)}" for o in pv["ordem"] if o > 0]
    cores = [CINZA] + [PETROLEO] * (len(pv) - 1)
    ax.bar(range(len(pv)), pv["taxa_conversao"], color=cores, width=0.66)
    for x, v in enumerate(pv["taxa_conversao"]):
        ax.text(x, v + pv["taxa_conversao"].max() * 0.025, f"{br(v)}%", ha="center", fontsize=12, fontweight="bold", color=TEXTO)
    ax.axhline(geral["taxa_conversao"], color=TEXTO, linewidth=1.2, linestyle=(0, (3, 3)))
    ax.text(-0.4, geral["taxa_conversao"] + 1.5, f"média {br(geral['taxa_conversao'])}%",
            fontsize=10, ha="left", color=TEXTO)
    ax.set_xticks(range(len(pv)))
    ax.set_xticklabels(rotulos, fontsize=12)
    ax.set_ylim(0, pv["taxa_conversao"].max() * 1.18)
    ax.yaxis.set_visible(False)
    ax.spines["left"].set_visible(False)
    ax.set_title("% de sessões que compraram, por faixa de page value", fontsize=12.5, loc="left", pad=10)
    fig.text(0.09, 0.085, "Zero e quartis das sessões com valor. Dados: UCI, Sakar et al. (2019), CC BY 4.0.",
             fontsize=9, color="#4F5A52")
    fig.text(0.07, 0.035, "Luan Carvalho · github.com/CarvalhoO3/conversao-loja-online",
             fontsize=12, fontweight="bold", color=TEXTO)
    fig.savefig(PASTA / "linkedin-imagem.png", dpi=150, facecolor=papel)
    plt.close(fig)


def main():
    GRAFICOS.mkdir(exist_ok=True)
    df, duplicadas = preparar(baixar())
    con = carregar_banco(df)
    r = rodar_consultas(con)
    con.close()
    teste = teste_novo_recorrente(r["02_conversao_por_visitante"])
    ic_pv = intervalos_page_value(r["06_faixas_page_value"])
    mh = teste_por_mes(r["11_novo_recorrente_por_mes"])

    geral = r["00_visao_geral"].iloc[0]
    grafico_page_value(r["06_faixas_page_value"], geral)
    grafico_mes(r["01_conversao_por_mes"], geral)
    grafico_visitante(r["02_conversao_por_visitante"], teste)
    grafico_profundidade(r["08_profundidade"], geral)
    grafico_bounce_exit(r["07_faixas_bounce_exit"], geral)
    grafico_trafego(r["04_fonte_trafego"], geral)

    t, conclusoes, recomendacao, destaques = calcular_numeros(r, teste, duplicadas, ic_pv, mh)
    (RESULTADOS / "numeros.json").write_text(
        json.dumps({"destaques": destaques, "texto": t, "conclusoes": conclusoes,
                    "recomendacao": recomendacao},
                   ensure_ascii=False, indent=2), encoding="utf-8")
    (RESULTADOS / "conclusoes.md").write_text(
        "\n".join(f"{i}. {c}" for i, c in enumerate(conclusoes, start=1))
        + "\n\nRecomendação para a loja:\n\n"
        + "\n".join(f"- {x}" for x in recomendacao) + "\n", encoding="utf-8")
    imagem_linkedin(t, r["06_faixas_page_value"], geral)
    if (PASTA / "painel_modelo.html").exists():
        gerar_painel(t, recomendacao, r, teste)

    print("\nConclusões")
    for i, c in enumerate(conclusoes, start=1):
        print(f"  {i}. {c}")
    print("\nRecomendação")
    for x in recomendacao:
        print(f"  - {x}")
    print("\nPronto: graficos/, resultados/ e painel.html atualizados.")


if __name__ == "__main__":
    main()
