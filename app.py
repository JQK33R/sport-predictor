import streamlit as st
import pandas as pd
import math
import requests
from datetime import datetime, timedelta

st.set_page_config(page_title="SportAI Predictor", page_icon="📊", layout="wide")

if "watchlist" not in st.session_state:
    st.session_state.watchlist = []

HDR = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

def poisson_pmf(k, mu):
    return (mu ** k) * math.exp(-mu) / math.factorial(k)

def calcul_poisson(mg, mo):
    p1 = px = p2 = p25 = pgg = 0.0
    for i in range(7):
        for j in range(7):
            p = poisson_pmf(i, mg) * poisson_pmf(j, mo)
            if i > j:
                p1 += p
            elif i == j:
                px += p
            else:
                p2 += p
            if (i + j) > 2.5:
                p25 += p
            if i > 0 and j > 0:
                pgg += p
    return {
        "1 (%)": round(p1 * 100, 1),
        "X (%)": round(px * 100, 1),
        "2 (%)": round(p2 * 100, 1),
        "Peste 2.5 (%)": round(p25 * 100, 1),
        "GG (%)": round(pgg * 100, 1)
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
        "eng.1": "Premier League",
        "eng.2": "Championship",
        "esp.1": "La Liga",
        "ita.1": "Serie A",
        "ger.1": "Bundesliga",
        "fra.1": "Ligue 1",
        "rou.1": "Superliga RO",
        "uefa.champions": "Champions League",
        "ned.1": "Eredivisie",
        "por.1": "Primeira Liga",
        "tur.1": "Super Lig",
        "sco.1": "Premiership Scoția"
    }
    azi = datetime.now()
    for cod, nume in ligi.items():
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
                            probs = calcul_poisson(xg_g, xg_o)
                            res.append({
                                "Data": ev.get("date", "")[:16].replace("T", " "),
                                "Liga": nume,
                                "Meci": f"{g} vs {o}",
                                "xG Est": f"{xg_g} - {xg_o}",
                                **probs
                            })
            except Exception:
                pass
    df = pd.DataFrame(res)
    if not df.empty:
        df = df.drop_duplicates(subset=["Data", "Meci"]).sort_values("Data").reset_index(drop=True)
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
                                j1 = cs[0].get("athlete", {}).get("displayName", "J1")
                                j2 = cs[1].get("athlete", {}).get("displayName", "J2")
                                r1 = cs[0].get("curatedRank", {}).get("current", 50)
                                r2 = cs[1].get("curatedRank", {}).get("current", 50)
                                pa, pb, gm = calcul_elo(max(1500, 2250 - r1 * 3.5), max(1500, 2250 - r2 * 3.5))
                                res.append({
                                    "Data": cp.get("date", "")[:10],
                                    "Turneu": f"{c} {t}",
                                    "Jucător A": f"{j1} (#{r1})",
                                    "Jucător B": f"{j2} (#{r2})",
                                    "Prob A (%)": pa,
                                    "Prob B (%)": pb,
                                    "Game-uri": gm
                                })
        except Exception:
            pass
    return pd.DataFrame(res)

st.title("📊 SportAI Predictor – Fotbal & Tenis")
pag = st.sidebar.radio("Meniu:", ["🏠 Dashboard", "⚽ Fotbal", "🎾 Tenis", "📌 Watchlist", "🧮 Calculator & Value Bet"])
zile = st.sidebar.slider("Zile în avans (Fotbal):", 1, 14, 14)

if st.sidebar.button("🔄 Refresh date"):
    st.cache_data.clear()
    st.rerun()

with st.spinner("Se încarcă meciurile și statisticile..."):
    df_f = get_fotbal(zile)
    df_t = get_tenis()

if pag == "🏠 Dashboard":
    c1, c2 = st.columns(2)
    with c1:
        st.subheader(f"⚽ Fotbal ({len(df_f)} meciuri)")
        if not df_f.empty:
            st.dataframe(df_f, use_container_width=True)
        else:
            st.info("Nu s-au găsit meciuri în acest interval.")
    with c2:
        st.subheader(f"🎾 Tenis ({len(df_t)} meciuri)")
        if not df_t.empty:
            st.dataframe(df_t, use_container_width=True)
        else:
            st.info("Nu sunt meciuri ATP/WTA active acum.")

elif pag == "⚽ Fotbal":
    st.subheader("⚽ Analiză Fotbal")
    if not df_f.empty:
        ligi_disp = sorted(df_f["Liga"].unique().tolist())
        sel = st.multiselect("Filtrează campionatul:", ligi_disp, default=ligi_disp)
        df_filt = df_f[df_f["Liga"].isin(sel)]
        st.dataframe(df_filt, use_container_width=True)
        if not df_filt.empty:
            m = st.selectbox("Salvează meci în Watchlist:", df_filt["Meci"].tolist())
            if st.button("➕ Adaugă Fotbal"):
                st.session_state.watchlist.append({"Sport": "Fotbal", "Meci": m, "Data": datetime.now().strftime("%Y-%m-%d")})
                st.success(f"Meciul {m} a fost salvat!")

elif pag == "🎾 Tenis":
    st.subheader("🎾 Analiză Tenis")
    if not df_t.empty:
        st.dataframe(df_t, use_container_width=True)
        m = st.selectbox("Salvează meci în Watchlist:", (df_t["Jucător A"] + " vs " + df_t["Jucător B"]).tolist())
        if st.button("➕ Adaugă Tenis"):
            st.session_state.watchlist.append({"Sport": "Tenis", "Meci": m, "Data": datetime.now().strftime("%Y-%m-%d")})
            st.success(f"Meciul {m} a fost salvat!")

elif pag == "📌 Watchlist":
    st.subheader("📌 Meciuri salvate")
    if st.session_state.watchlist:
        st.table(pd.DataFrame(st.session_state.watchlist))
        if st.button("🗑️ Golește lista"):
            st.session_state.watchlist = []
            st.rerun()
    else:
        st.info("Lista este goală.")

elif pag == "🧮 Calculator & Value Bet":
    st.subheader("🧮 Simulator & Detector Value Bet")
    c1, c2, c3 = st.columns(3)
    g = c1.number_input("xG / Medie goluri Gazde:", 0.1, 5.0, 1.8)
    o = c2.number_input("xG / Medie goluri Oaspeți:", 0.1, 5.0, 1.2)
    cota = c3.number_input("Cota oferită de casă (ex. 1.95):", 1.01, 20.0, 1.95)
    rez = calcul_poisson(g, o)
    st.json(rez)
    prob_1 = rez["1 (%)"] / 100.0
    val = round((prob_1 * cota - 1.0) * 100.0, 1)
    if val > 0:
        st.success(f"✅ VALUE BET pe Solist 1! Avantaj matematic: +{val}% (Probabilitate {rez['1 (%)']}% vs Cota {cota})")
    else:
        st.warning(f"❌ Fără valoare matematică pe Solist 1 ({val}%). Cota minimă corectă este {round(1.0 / prob_1, 2)}.")
