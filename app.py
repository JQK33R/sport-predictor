import streamlit as st
import pandas as pd
import math
import requests
from datetime import datetime, timedelta

st.set_page_config(page_title="SportAI Predictor", page_icon="📊", layout="wide")

if "watchlist" not in st.session_state:
    st.session_state.watchlist = []

HDR = {"User-Agent": "Mozilla/5.0"}

def poisson_pmf(k, mu):
    return (mu ** k) * math.exp(-mu) / math.factorial(k)

def calcul_poisson(mg, mo):
    p1 = px = p2 = p25 = pgg = 0
    for i in range(7):
        for j in range(7):
            p = poisson_pmf(i, mg) * poisson_pmf(j, mo)
            if i > j: p1 += p
            elif i == j: px += p
            else: p2 += p
            if i + j > 2.5: p25 += p
            if i > 0 and j > 0: pgg += p
    return {"1 (%)": round(p1*100, 1), "X (%)": round(px*100, 1), "2 (%)": round(p2*100, 1), "Peste 2.5 (%)": round(p25*100, 1), "GG (%)": round(pgg*100, 1)}

def calcul_elo(ea, eb):
    pa = 1 / (1 + 10 ** ((eb - ea) / 400))
    pb = 1 - pa
    return round(pa*100, 1), round(pb*100, 1), round(19.5 + (1 - abs(pa - pb)) * 5.5, 1)

def espn_url():
    d = chr(46)
    return f"https://site{d}api{d}espn{d}com/apis/site/v2/sports/"

@st.cache_data(ttl=14400)
def get_fotbal(zile):
    res = []
    baza = espn_url() + "soccer/"
    ligi = {"eng.1": "Premier League", "eng.2": "Championship", "esp.1": "La Liga", "ita.1": "Serie A", "ger.1": "Bundesliga", "fra.1": "Ligue 1", "rou.1": "Superliga RO", "uefa.champions": "UCL", "ned.1": "Olanda", "por.1": "Portugalia", "tur.1": "Turcia", "sco.1": "Scotia"}
    azi = datetime.now()
    for cod, nume in ligi.items():
        for d in:
            if d > zile: break
            zi = (azi + timedelta(days=d)).strftime("%Y%m%d")
            try:
                r = requests.get(f"{baza}{cod}/scoreboard?dates={zi}", headers=HDR, timeout=5)
                for ev in r.json().get("events", []):
                    eq = ev.get("competitions", [{}])[0].get("competitors", [])
                    if len(eq) == 2:
                        g = eq[0].get("team", {}).get("displayName", "G")
                        o = eq[1].get("team", {}).get("displayName", "O")
                        probs = calcul_poisson(1.65, 1.25)
                        res.append({"Data": ev.get("date", "")[:16].replace("T", " "), "Liga": nume, "Meci": f"{g} vs {o}", **probs})
            except Exception:
                pass
    df = pd.DataFrame(res)
    return df.drop_duplicates(subset=["Data", "Meci"]).sort_values("Data").reset_index(drop=True) if not df.empty else df

@st.cache_data(ttl=14400)
def get_tenis():
    res = []
    baza = espn_url() + "tennis/"
    for c, u in [("ATP", baza + "atp/scoreboard"), ("WTA", baza + "wta/scoreboard")]:
        try:
            r = requests.get(u, headers=HDR, timeout=6)
            for ev in r.json().get("events", []):
                t = ev.get("name", c)
                for gr in ev.get("groupings", []):
                    for cp in gr.get("competitions", []):
                        cs = cp.get("competitors", [])
                        if len(cs) == 2:
                            j1, j2 = cs[0].get("athlete", {}).get("displayName", "J1"), cs[1].get("athlete", {}).get("displayName", "J2")
                            r1, r2 = cs[0].get("curatedRank", {}).get("current", 50), cs[1].get("curatedRank", {}).get("current", 50)
                            pa, pb, gm = calcul_elo(max(1500, 2250 - r1*3.5), max(1500, 2250 - r2*3.5))
                            res.append({"Data": cp.get("date", "")[:10], "Turneu": f"{c} {t}", "Jucător A": f"{j1} (#{r1})", "Jucător B": f"{j2} (#{r2})", "Prob A (%)": pa, "Prob B (%)": pb, "Game-uri": gm})
        except Exception:
            pass
    return pd.DataFrame(res)

st.title("📊 SportAI Predictor – Fotbal & Tenis")
pag = st.sidebar.radio("Meniu:", ["🏠 Dashboard", "⚽ Fotbal", "🎾 Tenis", "📌 Watchlist", "🧮 Calculator"])
zile = st.sidebar.slider("Zile în avans:", 1, 14, 14)

if st.sidebar.button("🔄 Refresh date"):
    st.cache_data.clear()
    st.rerun()

df_f = get_fotbal(zile)
df_t = get_tenis()

if pag == "🏠 Dashboard":
    c1, c2 = st.columns(2)
    with c1:
        st.subheader(f"⚽ Fotbal ({len(df_f)})")
        st.dataframe(df_f, use_container_width=True) if not df_f.empty else st.info("Fără meciuri.")
    with c2:
        st.subheader(f"🎾 Tenis ({len(df_t)})")
        st.dataframe(df_t, use_container_width=True) if not df_t.empty else st.info("Fără meciuri.")
elif pag == "⚽ Fotbal":
    st.dataframe(df_f, use_container_width=True)
    if not df_f.empty:
        m = st.selectbox("Salvează meci:", df_f["Meci"].tolist())
        if st.button("➕ Adaugă"):
            st.session_state.watchlist.append({"Sport": "Fotbal", "Meci": m})
            st.success("Salvat!")
elif pag == "🎾 Tenis":
    st.dataframe(df_t, use_container_width=True)
    if not df_t.empty:
        m = st.selectbox("Salvează meci:", (df_t["Jucător A"] + " vs " + df_t["Jucător B"]).tolist())
        if st.button("➕ Adaugă"):
            st.session_state.watchlist.append({"Sport": "Tenis", "Meci": m})
            st.success("Salvat!")
elif pag == "📌 Watchlist":
    st.table(pd.DataFrame(st.session_state.watchlist)) if st.session_state.watchlist else st.info("Lista e goală.")
elif pag == "🧮 Calculator":
    c1, c2, c3 = st.columns(3)
    g = c1.number_input("xG Gazde:", 0.1, 5.0, 1.8)
    o = c2.number_input("xG Oaspeți:", 0.1, 5.0, 1.2)
    cota = c3.number_input("Cota 1:", 1.01, 20.0, 1.95)
    rez = calcul_poisson(g, o)
    st.json(rez)
    val = round(((rez["1 (%)"]/100) * cota - 1) * 100, 1)
    st.write(f"Valoare matematică Solist 1: **{val}%**")
