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

@st.cache_data(ttl=21600)
def incarca_meciuri_fotbal(api_key, tip_cont, zile_in_avans, doar_ligi_top):
    if not api_key:
        return pd.DataFrame(), "Introdu cheia ta API în căsuța din stânga!"
    cheie_curata = api_key.strip()
    if tip_cont == "RapidAPI":
        host = "api-football-v1.p." + "rapidapi.com"
        headers = {"X-RapidAPI-Key": cheia_curata, "X-RapidAPI-Host": host}
        base_url = "https://" + host + "/v3/fixtures?date="
    else:
        host = "v3.football." + "api-sports.io"
        headers = {"x-apisports-key": cheia_curata}
        base_url = "https://" + host + "/fixtures?date="

    ligi_interes = {39: "Premier League", 40: "Championship", 140: "La Liga", 135: "Serie A", 78: "Bundesliga", 61: "Ligue 1", 283: "Superliga RO", 2: "UCL", 88: "Eredivisie", 94: "Portugalia", 144: "Belgia", 203: "Turcia"}
    azi = datetime.now()
    meciuri_gasite = []
    for d in range(zile_in_avans):
        data_cautata = (azi + timedelta(days=d)).strftime("%Y-%m-%d")
        try:
            r = requests.get(base_url + data_cautata, headers=headers, timeout=10)
            data = r.json()
            if "message" in data and "response" not in data:
                return pd.DataFrame(), f"Mesaj server: {data['message']}"
            if "errors" in data and data["errors"]:
                return pd.DataFrame(), f"Eroare API: {data['errors']}"
            for item in data.get("response", []):
                liga_id = item["league"]["id"]
                nume_liga = f"{item['league']['country']} - {item['league']['name']}"
                if doar_ligi_top and liga_id not in ligi_interes: continue
                probs = calcul_poisson_fotbal(1.65, 1.25)
                meciuri_gasite.append({
                    "Data": f"{data_cautata} {item['fixture']['date'][11:16]}",
                    "Liga": ligi_interes.get(liga_id, nume_liga),
                    "Meci": f"{item['teams']['home']['name']} vs {item['teams']['away']['name']}",
                    **probs
                })
        except Exception as e:
            return pd.DataFrame(), f"Eroare conexiune: {e}"
    return pd.DataFrame(meciuri_gasite), None

@st.cache_data(ttl=21600)
def incarca_meciuri_tenis():
    meciuri_tenis = []
    espn_base = "https://" + "https://espn.com" + "/apis/site/v2/sports/tennis/"
    for circuit, url_base in [("ATP", espn_base + "atp/scoreboard"), ("WTA", espn_base + "wta/scoreboard")]:
        try:
            r = requests.get(url_base, timeout=10)
            for event in r.json().get("events", []):
                turneu = event.get("name", circuit)
                for group in event.get("groupings", []):
                    for comp in group.get("competitions", []):
                        comps = comp.get("competitors", [])
                        if len(comps) == 2:
                            j1, j2 = comps[0].get("athlete", {}).get("displayName", "J1"), comps[1].get("athlete", {}).get("displayName", "J2")
                            r1, r2 = comps[0].get("curatedRank", {}).get("current", 50), comps[1].get("curatedRank", {}).get("current", 50)
                            p1, p2, gm = calcul_elo_tenis(max(1500, 2250 - r1 * 3.5), max(1500, 2250 - r2 * 3.5))
                            meciuri_tenis.append({"Data": comp.get("date", "")[:10], "Turneu": f"{circuit} - {turneu}", "Jucător A": f"{j1} (#{r1})", "Jucător B": f"{j2} (#{r2})", "Prob A (%)": p1, "Prob B (%)": p2, "Game-uri Est.": gm})
        except Exception: pass
    return pd.DataFrame(meciuri_tenis)

st.title("📊 SportAI Predictor – Date Reale")
st.sidebar.header("🔑 Conectare & Filtre")
cheie_salvata = st.secrets.get("APISPORTS_KEY", "") if "APISPORTS_KEY" in st.secrets else ""
tip_cont = st.sidebar.radio("De unde ai luat cheia?", ["API-SPORTS Direct (32 caractere)", "RapidAPI (cheie lungă)"])
cheie_api = st.sidebar.text_input("Lipește cheia aici:", value=cheie_salvata, type="password")
pagina = st.sidebar.radio("Secțiune:", ["🏠 Dashboard", "⚽ Fotbal", "🎾 Tenis", "📌 Watchlist", "🧮 Calculator"])
zile_filtru = st.sidebar.slider("Zile în avans:", 1, 14, 7)
doar_top = st.sidebar.checkbox("Doar ligile principale", value=False)

if st.sidebar.button("🔄 Reîmprospătează"):
    st.cache_data.clear()
    st.rerun()

df_fotbal, eroare_f = incarca_meciuri_fotbal(cheie_api, "RapidAPI" if "RapidAPI" in tip_cont else "Direct", zile_filtru, doar_top)
df_tenis = incarca_meciuri_tenis()

if eroare_f: st.error(eroare_f)

if pagina == "🏠 Dashboard":
    c1, c2 = st.columns(2)
    with c1:
        st.markdown(f"### ⚽ Fotbal ({len(df_fotbal)})")
        st.dataframe(df_fotbal, use_container_width=True) if not df_fotbal.empty else st.info("Alege tipul contului în stânga și lipește cheia.")
    with c2:
        st.markdown(f"### 🎾 Tenis ({len(df_tenis)})")
        st.dataframe(df_tenis, use_container_width=True) if not df_tenis.empty else st.info("Nu sunt meciuri active.")
elif pagina == "⚽ Fotbal":
    st.dataframe(df_fotbal, use_container_width=True)
elif pagina == "🎾 Tenis":
    st.dataframe(df_tenis, use_container_width=True)
elif pagina == "📌 Watchlist":
    st.table(pd.DataFrame(st.session_state.watchlist)) if st.session_state.watchlist else st.info("Lista e goală.")
elif pagina == "🧮 Calculator":
    g = st.number_input("xG Gazde:", 0.1, 5.0, 1.8)
    o = st.number_input("xG Oaspeți:", 0.1, 5.0, 1.2)
    st.json(calcul_poisson_fotbal(g, o))
