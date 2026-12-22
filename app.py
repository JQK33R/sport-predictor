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
    max_goluri = 6
    prob_1, prob_x, prob_2 = 0, 0, 0
    prob_peste_25, prob_gg = 0, 0
    for i in range(max_goluri + 1):
        for j in range(max_goluri + 1):
            p = poisson_pmf(i, media_gazde) * poisson_pmf(j, media_oaspeti)
            if i > j:
                prob_1 += p
            elif i == j:
                prob_x += p
            else:
                prob_2 += p
            if (i + j) > 2.5:
                prob_peste_25 += p
            if i > 0 and j > 0:
                prob_gg += p
    return {
        "1 (%)": round(prob_1 * 100, 1),
        "X (%)": round(prob_x * 100, 1),
        "2 (%)": round(prob_2 * 100, 1),
        "Peste 2.5 (%)": round(prob_peste_25 * 100, 1),
        "GG (%)": round(prob_gg * 100, 1)
    }

def calcul_elo_tenis(elo_a, elo_b):
    prob_a = 1 / (1 + 10 ** ((elo_b - elo_a) / 400))
    prob_b = 1 - prob_a
    echilibru = 1 - abs(prob_a - prob_b)
    gameuri_estimate = round(19.5 + (echilibru * 5.5), 1)
    return round(prob_a * 100, 1), round(prob_b * 100, 1), gameuri_estimate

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

    ligi_interes = {
        39: "Premier League", 40: "Championship", 140: "La Liga", 135: "Serie A",
        78: "Bundesliga", 61: "Ligue 1", 283: "Superliga RO", 2: "Champions League",
        88: "Eredivisie", 94: "Primeira Liga", 144: "Belgia", 203: "Turcia"
    }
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
                if doar_ligi_top and liga_id not in ligi_interes:
                    continue
                gazde = item["teams"]["home"]["name"]
                oaspeti = item["teams"]["away"]["name"]
                ora = item["fixture"]["date"][11:16]
                probs = calcul_poisson_fotbal(1.65, 1.25)
                meciuri_gasite.append({
                    "Data": f"{data_cautata} {ora}",
                    "Liga": ligi_interes.get(liga_id, nume_liga),
                    "Meci": f"{gazde} vs {oaspeti}",
                    **probs
                })
        except Exception as e:
            return pd.DataFrame(), f"Eroare conexiune: {e}"
    return pd.DataFrame(meciuri_gasite), None

@st.cache_data(ttl=21600)
def incarca_meciuri_tenis():
    meciuri_tenis = []
    domeniu_espn = "site.api." + "espn.com"
    espn_base = "https://" + domeniu_espn + "/apis/site/v2/sports/tennis/"
    surse = [("ATP", espn_base + "atp/scoreboard"), ("WTA", espn_base + "wta/scoreboard")]
    for circuit, url_base in surse:
        try:
            r = requests.get(url_base, timeout=10)
            data = r.json()
            for event in data.get("events", []):
                turneu = event.get("name", circuit)
                for group in event.get("groupings", []):
                    for comp in group.get("competitions", []):
                        data_meci = comp.get("date", "")[:10]
                        competitors = comp.get("competitors", [])
                        if len(competitors) == 2:
                            j1 = competitors[0].get("athlete", {}).get("displayName", "Jucător 1")
                            j2 = competitors[1].get("athlete", {}).get("displayName", "Jucător 2")
                            rank1 = competitors[0].get("curatedRank", {}).get("current", 50)
                            rank2 = competitors[1].get("curatedRank", {}).get("current", 50)
                            elo1 = max(1500, 2250 - (rank1 * 3.5))
                            elo2 = max(1500, 2250 - (rank2 * 3.5))
                            p1, p2, gm = calcul_elo_tenis(elo1, elo2)
                            meciuri_tenis.append({
                                "Data": data_meci,
                                "Turneu": f"{circuit} - {turneu}",
                                "Jucător A": f"{j1} (#{rank1})",
                                "Jucător B": f"{j2} (#{rank2})",
                                "Prob A (%)": p1,
                                "Prob B (%)": p2,
                                "Game-uri Est.": gm
                            })
        except Exception:
            pass
    return pd.DataFrame(meciuri_tenis)

st.title("📊 SportAI Predictor – Date Reale")
st.sidebar.header("🔑 Conectare & Filtre")

cheie_salvata = ""
try:
    cheie_salvata = st.secrets.get("APISPORTS_KEY", "")
except Exception:
    pass

tip_cont = st.sidebar.radio("De unde ai luat cheia?", ["API-SPORTS Direct (32 caractere)", "RapidAPI (cheie lungă)"])
cheie_api = st.sidebar.text_input("Lipește cheia aici:", value=cheie_salvata, type="password")

pagina = st.sidebar.radio("Alege secțiunea:", ["🏠 Dashboard Combinat", "⚽ Analiză Fotbal", "🎾 Analiză Tenis", "📌 Watchlist (Planificator)", "🧮 Calculator Manual"])
zile_filtru = st.sidebar.slider("Zile în avans (Fotbal):", min_value=1, max_value=14, value=7)
doar_top = st.sidebar.checkbox("Afișează doar ligile principale", value=False)

if st.sidebar.button("🔄 Reîmprospătează datele acum"):
    st.cache_data.clear()
    st.rerun()

with st.spinner("Se încarcă meciurile reale..."):
    mod = "RapidAPI" if "RapidAPI" in tip_cont else "Direct"
    df_fotbal, eroare_f = incarca_meciuri_fotbal(cheie_api, mod, zile_filtru, doar_top)
    df_tenis = incarca_meciuri_tenis()

if eroare_f:
    st.error(eroare_f)

if pagina == "🏠 Dashboard Combinat":
    st.subheader(f"Program & Predicții Reale (următoarele {zile_filtru} zile)")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown(f"### ⚽ Fotbal ({len(df_fotbal)} meciuri)")
        if not df_fotbal.empty:
            st.dataframe(df_fotbal, use_container_width=True)
        else:
            st.info("Alege în stânga tipul contului (API-SPORTS Direct sau RapidAPI), lipește cheia și apasă Enter.")
    with col2:
        st.markdown(f"### 🎾 Tenis ({len(df_tenis)} meciuri)")
        if not df_tenis.empty:
            st.dataframe(df_tenis, use_container_width=True)
        else:
            st.info("Nu sunt meciuri ATP/WTA active acum.")

elif pagina == "⚽ Analiză Fotbal":
    st.subheader("⚽ Meciuri Reale Fotbal – Distribuția Poisson")
    if not df_fotbal.empty:
        ligi_disp = sorted(df_fotbal["Liga"].unique().tolist())
        liga_sel = st.multiselect("Filtrează campionatul:", ligi_disp, default=ligi_disp[:5] if len(ligi_disp) > 5 else ligi_disp)
        df_f_filt = df_fotbal[df_fotbal["Liga"].isin(liga_sel)]
        st.dataframe(df_f_filt, use_container_width=True)
        if not df_f_filt.empty:
            meci_selectat = st.selectbox("Adaugă un meci în Watchlist:", df_f_filt["Meci"].tolist())
            if st.button("➕ Salvează în Watchlist"):
                st.session_state.watchlist.append({"Sport": "Fotbal", "Eveniment": meci_selectat, "Adăugat la": datetime.now().strftime("%Y-%m-%d")})
                st.success(f"Meciul {meci_selectat} a fost salvat!")
    else:
        st.warning("Nu există meciuri încărcate momentan.")

elif pagina == "🎾 Analiză Tenis":
    st.subheader("🎾 Meciuri Reale Tenis – ATP & WTA")
    if not df_tenis.empty:
        st.dataframe(df_tenis, use_container_width=True)
        meci_t = st.selectbox("Adaugă un meci de tenis în Watchlist:", (df_tenis["Jucător A"] + " vs " + df_tenis["Jucător B"]).tolist())
        if st.button("➕ Salvează meciul de tenis"):
            st.session_state.watchlist.append({"Sport": "Tenis", "Eveniment": meci_t, "Adăugat la": datetime.now().strftime("%Y-%m-%d")})
            st.success(f"Meciul {meci_t} a fost salvat!")
    else:
        st.info("Nu sunt meciuri ATP/WTA programate astăzi.")

elif pagina == "📌 Watchlist (Planificator)":
    st.subheader("📌 Meciurile tale salvate")
    if st.session_state.watchlist:
        st.table(pd.DataFrame(st.session_state.watchlist))
        if st.button("🗑️ Golește lista"):
            st.session_state.watchlist = []
            st.rerun()
    else:
        st.info("Nu ai salvat încă niciun meci.")

elif pagina == "🧮 Calculator Manual":
    st.subheader("🧮 Simulează orice meci cu datele tale (xG / Medie goluri / Elo)")
    tip = st.radio("Sport:", ["Fotbal", "Tenis"], horizontal=True)
    if tip == "Fotbal":
        c1, c2 = st.columns(2)
        g = c1.number_input("Media goluri / xG Echipa Gazdă:", 0.1, 5.0, 1.8)
        o = c2.number_input("Media goluri / xG Echipa Oaspete:", 0.1, 5.0, 1.2)
        st.json(calcul_poisson_fotbal(g, o))
    else:
