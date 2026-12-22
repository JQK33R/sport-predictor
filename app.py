import streamlit as st
import pandas as pd
import numpy as np
from scipy.stats import poisson
from datetime import datetime, timedelta

# Configurare pagină
st.set_page_config(page_title="SportAI Predictor", page_icon="📊", layout="wide")

# Inițializare memorie pentru Watchlist (Jurnal)
if "watchlist" not in st.session_state:
    st.session_state.watchlist = []

# --- FUNCȚII MATEMATICE ---
def calcul_poisson_fotbal(media_gazde, media_oaspeti):
    max_goluri = 6
    prob_1, prob_x, prob_2 = 0, 0, 0
    prob_peste_25, prob_gg = 0, 0
    
    for i in range(max_goluri + 1):
        for j in range(max_goluri + 1):
            p = poisson.pmf(i, media_gazde) * poisson.pmf(j, media_oaspeti)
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
    # Estimare game-uri: cu cât jucătorii sunt mai apropiați ca valoare, cu atât crește media de game-uri
    echilibru = 1 - abs(prob_a - prob_b)
    gameuri_estimate = round(19.5 + (echilibru * 5.5), 1)
    return round(prob_a * 100, 1), round(prob_b * 100, 1), gameuri_estimate

# --- DATE DEMONSTRATIVE (1 - 14 ZILE) ---
# La Pasul 2 le vom înlocui cu datele live din API-ul tău
azi = datetime.now()

meciuri_fotbal = [
    {"Data": (azi + timedelta(days=1)).strftime("%Y-%m-%d"), "Liga": "Premier League", "Meci": "Arsenal vs Chelsea", "xG_G": 2.1, "xG_O": 1.1},
    {"Data": (azi + timedelta(days=3)).strftime("%Y-%m-%d"), "Liga": "La Liga", "Meci": "Real Madrid vs Sevilla", "xG_G": 2.4, "xG_O": 0.8},
    {"Data": (azi + timedelta(days=7)).strftime("%Y-%m-%d"), "Liga": "Superliga RO", "Meci": "FCSB vs CFR Cluj", "xG_G": 1.5, "xG_O": 1.3},
    {"Data": (azi + timedelta(days=12)).strftime("%Y-%m-%d"), "Liga": "Serie A", "Meci": "Inter vs Napoli", "xG_G": 1.8, "xG_O": 1.4},
]

meciuri_tenis = [
    {"Data": (azi + timedelta(days=1)).strftime("%Y-%m-%d"), "Turneu": "ATP Hard", "Suprafata": "Hard", "Jucator A": "J. Sinner", "Jucator B": "C. Alcaraz", "Elo A": 2180, "Elo B": 2165},
    {"Data": (azi + timedelta(days=4)).strftime("%Y-%m-%d"), "Turneu": "ATP Zgură", "Suprafata": "Zgură", "Jucator A": "C. Ruud", "Jucator B": "S. Tsitsipas", "Elo A": 1990, "Elo B": 1960},
    {"Data": (azi + timedelta(days=9)).strftime("%Y-%m-%d"), "Turneu": "WTA Hard", "Suprafata": "Hard", "Jucator A": "I. Swiatek", "Jucator B": "A. Sabalenka", "Elo A": 2110, "Elo B": 2130},
]

# --- INTERFAȚA APLICAȚIEI ---
st.title("📊 Aplicația Mea de Analiză Sportivă")

# Meniu lateral
st.sidebar.header("⚙️ Filtre & Navigare")
pagina = st.sidebar.radio("Alege secțiunea:", ["🏠 Dashboard Combinat", "⚽ Analiză Fotbal", "🎾 Analiză Tenis", "📌 Watchlist (Planificator)", "🧮 Calculator Manual"])
zile_filtru = st.sidebar.slider("Interval analiză (zile în avans):", min_value=1, max_value=14, value=14)
data_limita = (azi + timedelta(days=zile_filtru)).strftime("%Y-%m-%d")

# Procesare Fotbal
df_fotbal = pd.DataFrame(meciuri_fotbal)
df_fotbal = df_fotbal[df_fotbal["Data"] <= data_limita].copy()
if not df_fotbal.empty:
    rezultate_f = df_fotbal.apply(lambda r: calcul_poisson_fotbal(r["xG_G"], r["xG_O"]), axis=1)
    df_fotbal = pd.concat([df_fotbal[["Data", "Liga", "Meci"]], pd.DataFrame(list(rezultate_f))], axis=1)

# Procesare Tenis
df_tenis = pd.DataFrame(meciuri_tenis)
df_tenis = df_tenis[df_tenis["Data"] <= data_limita].copy()
if not df_tenis.empty:
    rezultate_t = df_tenis.apply(lambda r: calcul_elo_tenis(r["Elo A"], r["Elo B"]), axis=1)
    df_tenis["Prob A (%)"] = [x[0] for x in rezultate_t]
    df_tenis["Prob B (%)"] = [x[1] for x in rezultate_t]
    df_tenis["Game-uri Est."] = [x[2] for x in rezultate_t]
    df_tenis = df_tenis[["Data", "Turneu", "Suprafata", "Jucator A", "Jucator B", "Prob A (%)", "Prob B (%)", "Game-uri Est."]]

# --- PAGINI ---
if pagina == "🏠 Dashboard Combinat":
    st.subheader(f"Selecții disponibile pentru următoarele {zile_filtru} zile")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("### ⚽ Fotbal (Top Probabilități)")
        st.dataframe(df_fotbal, use_container_width=True)
    with col2:
        st.markdown("### 🎾 Tenis (Rating Elo Suprafață)")
        st.dataframe(df_tenis, use_container_width=True)

elif pagina == "⚽ Analiză Fotbal":
    st.subheader("⚽ Modulul Fotbal – Distribuția Poisson")
    prob_min = st.slider("Filtrează după probabilitate minimă Peste 2.5 goluri (%):", 0, 90, 50)
    df_filtrat = df_fotbal[df_fotbal["Peste 2.5 (%)"] >= prob_min]
    st.dataframe(df_filtrat, use_container_width=True)
    
    meci_selectat = st.selectbox("Adaugă un meci în Watchlist:", df_fotbal["Meci"].tolist())
    if st.button("➕ Salvează în Watchlist"):
        st.session_state.watchlist.append({"Sport": "Fotbal", "Eveniment": meci_selectat, "Adăugat la": azi.strftime("%Y-%m-%d")})
        st.success(f"Meciul {meci_selectat} a fost salvat!")

elif pagina == "🎾 Analiză Tenis":
    st.subheader("🎾 Modulul Tenis – Rating Elo pe Suprafață")
    suprafata = st.multiselect("Alege suprafața:", ["Hard", "Zgură", "Iarbă"], default=["Hard", "Zgură", "Iarbă"])
    df_t_filtrat = df_tenis[df_tenis["Suprafata"].isin(suprafata)]
    st.dataframe(df_t_filtrat, use_container_width=True)

    meci_t = st.selectbox("Adaugă un meci de tenis în Watchlist:", (df_tenis["Jucator A"] + " vs " + df_tenis["Jucator B"]).tolist())
    if st.button("➕ Salvează meciul de tenis"):
        st.session_state.watchlist.append({"Sport": "Tenis", "Eveniment": meci_t, "Adăugat la": azi.strftime("%Y-%m-%d")})
        st.success(f"Meciul {meci_t} a fost salvat!")

elif pagina == "📌 Watchlist (Planificator)":
    st.subheader("📌 Meciurile tale salvate pe termen lung")
    if st.session_state.watchlist:
        st.table(pd.DataFrame(st.session_state.watchlist))
        if st.button("🗑️ Golește lista"):
            st.session_state.watchlist = []
            st.rerun()
    else:
        st.info("Nu ai salvat încă niciun meci. Mergi la secțiunea Fotbal sau Tenis pentru a adăuga selecții.")

elif pagina == "🧮 Calculator Manual":
    st.subheader("🧮 Simulează orice meci manual")
    tip = st.radio("Sport:", ["Fotbal", "Tenis"], horizontal=True)
    if tip == "Fotbal":
        c1, c2 = st.columns(2)
        g = c1.number_input("Media goluri / xG Echipa Gazdă:", 0.1, 5.0, 1.8)
        o = c2.number_input("Media goluri / xG Echipa Oaspete:", 0.1, 5.0, 1.2)
        rez = calcul_poisson_fotbal(g, o)
        st.json(rez)
    else:
        c1, c2 = st.columns(2)
        ea = c1.number_input("Rating Elo Jucător A:", 1200, 2400, 2050)
        eb = c2.number_input("Rating Elo Jucător B:", 1200, 2400, 1980)
        pa, pb, gm = calcul_elo_tenis(ea, eb)
        st.write(f"**Șanse Jucător A:** {pa}% | **Șanse Jucător B:** {pb}% | **Game-uri estimate:** {gm}")
