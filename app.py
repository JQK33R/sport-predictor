import streamlit as st
import pandas as pd
import math
import requests
from datetime import datetime, timedelta

st.set_page_config(page_title="Predictor Sportiv", page_icon="📊", layout="wide")

if "watchlist" not in st.session_state:
    st.session_state.watchlist = []

HDR = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

def poisson_pmf(k, mu):
    return (mu ** k) * math.exp(-mu) / math.factorial(k)

def prob_castig_repriza(mg_rep, mo_rep):
    p_g = 0.0
    p_o = 0.0
    for i in range(6):
        for j in range(6):
            p = poisson_pmf(i, mg_rep) * poisson_pmf(j, mo_rep)
            if i > j:
                p_g += p
            elif j > i:
                p_o += p
    return p_g, p_o

def calcul_poisson(mg, mo, factor_cartonase=1.0):
    p1 = px = p2 = p15 = p25 = pgg = 0.0
    for i in range(7):
        for j in range(7):
            p = poisson_pmf(i, mg) * poisson_pmf(j, mo)
            if i > j:
                p1 += p
            elif i == j:
                px += p
            else:
                p2 += p
            if (i + j) > 1.5:
                p15 += p
            if (i + j) > 2.5:
                p25 += p
            if i > 0 and j > 0:
                pgg += p

    pg_r1, po_r1 = prob_castig_repriza(mg * 0.45, mo * 0.45)
    pg_r2, po_r2 = prob_castig_repriza(mg * 0.55, mo * 0.55)
    w1h = 1.0 - ((1.0 - pg_r1) * (1.0 - pg_r2))
    w2h = 1.0 - ((1.0 - po_r1) * (1.0 - po_r2))

    total_xg = mg + mo
    cornere_est = round(6.8 + (total_xg * 1.15), 1)
    echilibru = 1.0 - min(1.0, abs(mg - mo) / 2.5)
    cartonase_est = round((3.4 + (echilibru * 1.3)) * factor_cartonase, 1)

    return {
        "Victorie Gazde (%)": round(p1 * 100, 1),
        "Egal (%)": round(px * 100, 1),
        "Victorie Oaspeți (%)": round(p2 * 100, 1),
        "Gazde Câștigă 1 Repriză (%)": round(w1h * 100, 1),
        "Oaspeți Câștigă 1 Repriză (%)": round(w2h * 100, 1),
        "Peste 1.5 Goluri (%)": round(p15 * 100, 1),
        "Peste 2.5 Goluri (%)": round(p25 * 100, 1),
        "Ambele Marchează (%)": round(pgg * 100, 1),
        "Cornere Estimate": cornere_est,
        "Cartonașe Estimate": cartonase_est
    }

def calcul_elo(ea, eb):
    pa = 1.0 / (1.0 + 10.0 ** ((eb - ea) / 400.0))
    pb = 1.0 - pa
    gameuri = round(19.5 + (1.0 - abs(pa - pb)) * 5.5, 1)
    return round(pa * 100, 1), round(pb * 100, 1), gameuri

def espn_url():
    d = chr(46)
    return f"https://site{d}api{d}espn{d}com/apis/site/v2/sports/"

def estimare_xg_din_record(record_str, este_gazda):
    baza = 1.55 if este_gazda else 1.20
    try:
        parti = [int(x) for x in record_str.split("-")]
        if len(parti) >= 3:
            total = sum(parti[:3])
            if total > 0:
                rata_victorii = parti[0] / total
                baza = (1.15 if este_gazda else 0.90) + (rata_victorii * 0.95)
    except Exception:
        pass
    return round(max(0.5, min(3.2, baza)), 2)

@st.cache_data(ttl=14400)
def get_fotbal(zile):
    res = []
    baza = espn_url() + "soccer/"
    ligi = {
        "uefa.champions": ("Liga Campionilor", 1, 1.00),
        "eng.1": ("Anglia - Premier League", 1, 0.90),
        "esp.1": ("Spania - La Liga", 1, 1.15),
        "ita.1": ("Italia - Serie A", 1, 1.10),
        "ger.1": ("Germania - Bundesliga", 1, 0.95),
        "fra.1": ("Franța - Ligue 1", 1, 1.00),
        "rou.1": ("România - Superliga", 1, 1.20),
        "ned.1": ("Olanda - Eredivisie", 2, 0.85),
        "por.1": ("Portugalia - Primeira Liga", 2, 1.15),
        "tur.1": ("Turcia - Super Lig", 2, 1.15),
        "sco.1": ("Scoția - Premiership", 2, 1.00),
        "bel.1": ("Belgia - Pro League", 2, 0.95),
        "eng.2": ("Anglia 2 - Championship", 3, 0.95),
        "eng.3": ("Anglia 3 - League One", 3, 0.95),
        "esp.2": ("Spania 2 - La Liga 2", 3, 1.15),
        "ita.2": ("Italia 2 - Serie B", 3, 1.15),
        "ger.2": ("Germania 2 - 2. Bundesliga", 3, 1.00)
    }
    azi = datetime.now()
    for cod, (nume, nivel, f_cart) in ligi.items():
        for d in range(zile):
            zi = (azi + timedelta(days=d)).strftime("%Y%m%d")
            try:
                r = requests.get(f"{baza}{cod}/scoreboard?dates={zi}", headers=HDR, timeout=6)
                if r.status_code == 200:
                    for ev in r.json().get("events", []):
                        eq = ev.get("competitions", [{}])[0].get("competitors", [])
                        if len(eq) == 2:
                            g = eq[0].get("team", {}).get("displayName", "Gazde")
                            o = eq[1].get("team", {}).get("displayName", "Oaspeți")
                            rec_g = eq[0].get("records", [{}])[0].get("summary", "0-0-0")
                            rec_o = eq[1].get("records", [{}])[0].get("summary", "0-0-0")
                            xg_g = estimare_xg_din_record(rec_g, True)
                            xg_o = estimare_xg_din_record(rec_o, False)
                            probs = calcul_poisson(xg_g, xg_o, f_cart)
                            res.append({
                                "Nivel": nivel,
                                "Categorie Ligă": "1. Ligi de Top" if nivel == 1 else ("2. Ligi Medii" if nivel == 2 else "3. Ligi Inferioare"),
                                "Data și Ora": ev.get("date", "")[:16].replace("T", " "),
                                "Campionat": nume,
                                "Meci": f"{g} vs {o}",
                                **probs
                            })
            except Exception:
                pass
    df = pd.DataFrame(res)
    if not df.empty:
        df = df.drop_duplicates(subset=["Data și Ora", "Meci"])
        df = df.sort_values(["Nivel", "Data și Ora"]).reset_index(drop=True)
    return df

@st.cache_data(ttl=14400)
def get_tenis():
    res = []
    baza = espn_url() + "tennis/"
    for c, u in [("ATP", baza + "atp/scoreboard"), ("WTA", baza + "wta/scoreboard")]:
        try:
            r = requests.get(u, headers=HDR, timeout=6)
            if r.status_code == 200:
                for ev in r.json().get("events", []):
                    t = ev.get("name", c)
                    for gr in ev.get("groupings", []):
                        for cp in gr.get("competitions", []):
                            cs = cp.get("competitors", [])
                            if len(cs) == 2:
                                j1 = cs[0].get("athlete", {}).get("displayName", "Jucător 1")
                                j2 = cs[1].get("athlete", {}).get("displayName", "Jucător 2")
                                r1 = cs[0].get("curatedRank", {}).get("current", 50)
                                r2 = cs[1].get("curatedRank", {}).get("current", 50)
                                pa, pb, gm = calcul_elo(max(1500, 2250 - r1 * 3.5), max(1500, 2250 - r2 * 3.5))
                                res.append({
                                    "Data": cp.get("date", "")[:10],
                                    "Turneu": f"{c} - {t}",
                                    "Jucător 1": f"{j1} (Loc #{r1})",
                                    "Jucător 2": f"{j2} (Loc #{r2})",
                                    "Șanse Jucător 1 (%)": pa,
                                    "Șanse Jucător 2 (%)": pb,
                                    "Game-uri Estimate": gm
                                })
        except Exception:
            pass
    return pd.DataFrame(res)

def genereaza_top10_fotbal(df_f):
    if df_f.empty:
        return pd.DataFrame()
    piete = [
        ("Victorie Gazde (%)", "Victorie Gazde"),
        ("Victorie Oaspeți (%)", "Victorie Oaspeți"),
        ("Gazde Câștigă 1 Repriză (%)", "Gazde Câștigă 1 Repriză"),
        ("Oaspeți Câștigă 1 Repriză (%)", "Oaspeți Câștigă 1 Repriză"),
        ("Peste 1.5 Goluri (%)", "Peste 1.5 Goluri"),
        ("Peste 2.5 Goluri (%)", "Peste 2.5 Goluri"),
        ("Ambele Marchează (%)", "Ambele Marchează")
    ]
    selectii = []
    for _, row in df_f.iterrows():
        cel_mai_bun = None
        for col, nume_p in piete:
            prob = row[col]
            if prob > 0:
                cota_est = round(100.0 / prob, 2)
                if 1.25 <= cota_est <= 2.00:
                    if cel_mai_bun is None or prob > cel_mai_bun["Șansă (%)"]:
                        cel_mai_bun = {
                            "Nivel": row["Nivel"],
                            "Data și Ora": row["Data și Ora"],
                            "Campionat": row["Campionat"],
                            "Meci": row["Meci"],
                            "Pronostic Recomandat": nume_p,
                            "Șansă (%)": prob,
                            "Cotă Estimată": cota_est
                        }
        if cel_mai_bun:
            selectii.append(cel_mai_bun)
    df_top = pd.DataFrame(selectii)
    if not df_top.empty:
        df_top = df_top.sort_values(["Nivel", "Șansă (%)"], ascending=[True, False]).drop(columns=["Nivel"]).head(10).reset_index(drop=True)
    return df_top

def genereaza_top10_tenis(df_t):
    if df_t.empty:
        return pd.DataFrame()
    selectii = []
    for _, row in df_t.iterrows():
        for col, jucator in [("Șanse Jucător 1 (%)", row["Jucător 1"]), ("Șanse Jucător 2 (%)", row["Jucător 2"])]:
            prob = row[col]
            if prob > 0:
                cota_est = round(100.0 / prob, 2)
                if 1.25 <= cota_est <= 2.00:
                    selectii.append({
                        "Data": row["Data"],
                        "Turneu": row["Turneu"],
                        "Meci": f"{row['Jucător 1']} vs {row['Jucător 2']}",
                        "Pronostic Recomandat": f"Câștigă {jucator}",
                        "Șansă (%)": prob,
                        "Cotă Estimată": cota_est
                    })
    df_top = pd.DataFrame(selectii)
    if not df_top.empty:
