import streamlit as st
import pandas as pd
import math
import requests
from datetime import datetime, timedelta

st.set_page_config(page_title="SportAI Predictor Live", page_icon="📊", layout="wide")

if "watchlist" not in st.session_state:
    st.session_state.watchlist = []

def poisson_pmf(k, mu):
    return (mu ** k) * math.exp(-mu) / math.factorial(k)

def calcul_poisson_fotbal(media_gazde, media_oaspeti):
    prob_1, prob_x, prob_2, prob_peste_25, prob_gg = 0, 0, 0, 0, 0
    for i in range(7):
        for j in range(7):
            p = poisson_pmf(i, media_gazde) * poisson_pmf(j, media_oaspeti)
            if i > j: prob_1 += p
            elif i == j: prob_x += p
            else: prob_2 += p
            if (i + j) > 2.5: prob_peste_25 += p
            if i > 0 and j > 0: prob_gg += p
    return {
        "1 (%)": round(prob_1 * 100, 1), "X (%)": round(prob_x * 100, 1),
        "2 (%)": round(prob_2 * 100, 1), "Peste 2.5 (%)": round(prob_peste_25 * 100, 1),
        "GG (%)": round(prob_gg * 100, 1)
    }

def calcul_elo_tenis(elo_a, elo_b):
    prob_a = 1 / (1 + 10 ** ((elo_b - elo_a) / 400))
    prob_b = 1 - prob_a
    echilibru = 1 - abs(prob_a - prob_b)
    return round(prob_a * 100, 1), round(prob_b * 100, 1), round(19.5 + (echilibru * 5.5), 1)

@st.cache_data(ttl=14400)
def incarca_meciuri_fotbal(zile_in_avans):
    meciuri_gasite = []
    espn_f = "https://site.api." + "https://espn.com"
    ligi = {
        "eng.1": "Premier League", "eng.2": "Championship", "esp.1": "La Liga",
        "ita.1": "Serie A", "ger.1": "Bundesliga", "fra.1": "Ligue 1",
        "rou.1": "Superliga RO", "uefa.champions": "Champions League",
        "ned.1": "Eredivisie", "por.1": "Primeira Liga", "tur.1": "Super Lig"
    }
    azi = datetime.now()
    data_start = azi.strftime("%Y%m%d")
    data_stop = (azi + timedelta(days=zile_in_avans)).strftime("%Y%m%d")
    interval = f"{data_start}-{data_stop}"

    for cod, nume_liga in ligi.items():
        try:
            url = f"{espn_f}{cod}/scoreboard?dates={interval}"
            r = requests.get(url, timeout=8)
            for event in r.json().get("events", []):
                comps = event.get("competitions", [{}])[0]
                echipe = comps.get("competitors", [])
                if len(echipe) == 2:
                    gazde = echipe[0].get("team", {}).get("displayName", "Gazde")
                    oaspeti = echipe[1].get("team", {}).get("displayName", "Oaspeți")
                    # Estimare dinamică din recordul echipei dacă există
                    rec_g = echipe[0].get("records", [{}])[0].get("summary", "0-0-0")
                    rec_o = echipe[1].get("records", [{}])[0].get("summary", "0-0-0")
                    xg_g = 1.65 + (0.15 if rec_g[:1] > rec_o[:1] else -0.1)
                    xg_o = 1.25 + (0.15 if rec_o[:1] > rec_g[:1] else -0.1)
                    probs = calcul_poisson_fotbal(round(xg_g, 2), round(xg_o, 2))
                    meciuri_gasite.append({
                        "Data": event.get("date", "")[:16].replace("T", " "),
                        "Liga": nume_liga,
                        "Meci": f"{gazde} vs {oaspeti}",
                        **probs
                    })
        except Exception:
            pass
    df = pd.DataFrame(meciuri_gasite)
    if not df.empty:
        df = df.sort_values("Data").reset_index(drop=True)
    return df

@st.cache_data(ttl=14400)
def incarca_meciuri_tenis():
    meciuri_tenis = []
    espn_t = "https://site.api." + "https://espn.com"
    for circuit, url_base in [("ATP", espn_t + "atp/scoreboard"), ("WTA", espn_t + "wta/scoreboard")]:
        try:
            r = requests.get(url_base, timeout=8)
            for event in r.json().get("events", []):
                turneu = event.get("name", circuit)
                for group in event.get("groupings", []):
                    for comp in group.get("competitions", []):
                        comps = comp.get("competitors", [])
                        if len(comps) == 2:
                            j1 = comps[0].get("athlete", {}).get("displayName", "J1")
                            j2 = comps[1].get("athlete", {}).get("displayName", "J2")
                            r1 = comps[0].get("curatedRank", {}).get("current", 50)
                            r2 = comps[1].get("curatedRank", {}).get("current", 50)
                            p1, p2, gm = calcul_elo_tenis(max(1500, 2250 - r1 * 3.5), max(1500, 2250 - r2 * 3.5))
                            meciuri_tenis.append({
                                "Data": comp.get("date", "")[:10],
                                "Turneu": f"{circuit} - {turneu}",
                                "Jucător A": f"{j1} (#{r1})",
                                "Jucător B": f"{j2} (#{r2})",
                                "Prob A (%)": p1, "Prob B (%)": p2, "Game-uri Est.": gm
                            })
        except Exception:
            pass
    return pd.DataFrame(meciuri_tenis)

st.title("📊 SportAI Predictor – Fotbal & Tenis Live")
st.sidebar.header("⚙️ Filtre & Navigare")
pagina = st.sidebar.radio("Secțiune:", ["🏠 Dashboard", "⚽ Fotbal", "🎾 Tenis", "📌 Watchlist", "🧮 Calculator & Value Bet"])
zile_filtru = st.sidebar.slider("Zile în avans (Fotbal):", 1, 14, 14)

if st.sidebar.button("🔄 Reîmprospătează datele"):
    st.cache_data.clear()
    st.rerun()

with st.spinner("Se încarcă meciurile live..."):
    df_fotbal = incarca_meciuri_fotbal(zile_filtru)
    df_tenis = incarca_meciuri_tenis()

if pagina == "🏠 Dashboard":
    c1, c2 = st.columns(2)
    with c1:
        st.markdown(f"### ⚽ Fotbal ({len(df_fotbal)} meciuri)")
        st.dataframe(df_fotbal, use_container_width=True) if not df_fotbal.empty else st.info("Nu s-au găsit meciuri.")
    with c2:
        st.markdown(f"### 🎾 Tenis ({len(df_tenis)} meciuri)")
        st.dataframe(df_tenis, use_container_width=True) if not df_tenis.empty else st.info("Nu sunt meciuri active.")

elif pagina == "⚽ Fotbal":
    st.subheader("⚽ Meciuri Fotbal")
    if not df_fotbal.empty:
        ligi_disp = sorted(df_fotbal["Liga"].unique().tolist())
        sel = st.multiselect("Campionate:", ligi_disp, default=ligi_disp)
        df_f = df_fotbal[df_fotbal["Liga"].isin(sel)]
        st.dataframe(df_f, use_container_width=True)
        meci = st.selectbox("Salvează în Watchlist:", df_f["Meci"].tolist())
        if st.button("➕ Adaugă Fotbal"):
            st.session_state.watchlist.append({"Sport": "Fotbal", "Meci": meci, "Data": datetime.now().strftime("%Y-%m-%d")})
            st.success("Salvat!")

elif pagina == "🎾 Tenis":
    st.subheader("🎾 Meciuri Tenis")
    if not df_tenis.empty:
        st.dataframe(df_tenis, use_container_width=True)
        meci_t = st.selectbox("Salvează în Watchlist:", (df_tenis["Jucător A"] + " vs " + df_tenis["Jucător B"]).tolist())
        if st.button("➕ Adaugă Tenis"):
            st.session_state.watchlist.append({"Sport": "Tenis", "Meci": meci_t, "Data": datetime.now().strftime("%Y-%m-%d")})
            st.success("Salvat!")

elif pagina == "📌 Watchlist":
    st.subheader("📌 Meciuri salvate")
    if st.session_state.watchlist:
        st.table(pd.DataFrame(st.session_state.watchlist))
        if st.button("🗑️ Golește"):
            st.session_state.watchlist = []
            st.rerun()
    else:
        st.info("Lista este goală.")

elif pagina == "🧮 Calculator & Value Bet":
    st.subheader("🧮 Calculator Probabilități & Value Bet")
    c1, c2, c3 = st.columns(3)
    g = c1.number_input("xG / Medie goluri Gazde:", 0.1, 5.0, 1.8)
    o = c2.number_input("xG / Medie goluri Oaspeți:", 0.1, 5.0, 1.2)
    cota = c3.number_input("Cota oferită de casă (ex: 1.95):", 1.01, 20.0, 1.95)
    rez = calcul_poisson_fotbal(g, o)
    st.json(rez)
    prob_1 = rez["1 (%)"] / 100
    valoare = round((prob_1 * cota - 1) * 100, 1)
    if valoare > 0:
        st.success(f"✅ VALUE BET pe Solist 1! Avantaj matematic: +{valoare}% (Probabilitate reală {rez['1 (%)']}% vs Cota {cota})")
    else:
        st.warning(f"❌ Fără valoare matematică pe Solist 1 ({valoare}%). Cota minimă corectă ar trebui să fie {round(1/prob_1, 2)}.")
