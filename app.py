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

    pg_r1, po_r1 = prob_castig_repriza(mg * 0.45, mo * 0.45)
    pg_r2, po_r2 = prob_castig_repriza(mg * 0.55, mo * 0.55)
    w1h = 1.0 - ((1.0 - pg_r1) * (1.0 - pg_r2))
    w2h = 1.0 - ((1.0 - po_r1) * (1.0 - po_r2))

    return {
        "Victorie Gazde (%)": round(p1 * 100, 1),
        "Egal (%)": round(px * 100, 1),
        "Victorie Oaspeți (%)": round(p2 * 100, 1),
        "Gazde Câștigă 1 Repriză (%)": round(w1h * 100, 1),
        "Oaspeți Câștigă 1 Repriză (%)": round(w2h * 100, 1),
        "Peste 2.5 Goluri (%)": round(p25 * 100, 1),
        "Ambele Marchează (%)": round(pgg * 100, 1)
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
        "uefa.champions": ("Liga Campionilor", 1),
        "eng.1": ("Anglia - Premier League", 1),
        "esp.1": ("Spania - La Liga", 1),
        "ita.1": ("Italia - Serie A", 1),
        "ger.1": ("Germania - Bundesliga", 1),
        "fra.1": ("Franța - Ligue 1", 1),
        "rou.1": ("România - Superliga", 1),
        "ned.1": ("Olanda - Eredivisie", 2),
        "por.1": ("Portugalia - Primeira Liga", 2),
        "tur.1": ("Turcia - Super Lig", 2),
        "sco.1": ("Scoția - Premiership", 2),
        "bel.1": ("Belgia - Pro League", 2),
        "eng.2": ("Anglia 2 - Championship", 3),
        "eng.3": ("Anglia 3 - League One", 3),
        "esp.2": ("Spania 2 - La Liga 2", 3),
        "ita.2": ("Italia 2 - Serie B", 3),
        "ger.2": ("Germania 2 - 2. Bundesliga", 3)
    }
    azi = datetime.now()
    for cod, (nume, nivel) in ligi.items():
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
        df = df.sort_values(["Nivel", "Data și Ora"]).drop(columns=["Nivel"]).reset_index(drop=True)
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

st.title("📊 Aplicația Mea de Analiză Sportivă")
pag = st.sidebar.radio("Meniu:", ["🏠 Panou Principal", "⚽ Analiză Fotbal", "🎾 Analiză Tenis", "📌 Meciuri Salvate", "🧮 Calculator și Cotă Corectă"])
zile = st.sidebar.slider("Zile în avans (Fotbal):", 1, 14, 14)

if st.sidebar.button("🔄 Actualizează datele"):
    st.cache_data.clear()
    st.rerun()

with st.spinner("Se încarcă meciurile (Ligi de Top -> Medii -> Inferioare)..."):
    df_f = get_fotbal(zile)
    df_t = get_tenis()

if pag == "🏠 Panou Principal":
    c1, c2 = st.columns([3, 2])
    with c1:
        st.subheader(f"⚽ Fotbal ({len(df_f)} meciuri – ordonate după valoarea ligii)")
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

elif pag == "⚽ Analiză Fotbal":
    st.subheader("⚽ Analiză Fotbal")
    if not df_f.empty:
        cat_disp = sorted(df_f["Categorie Ligă"].unique().tolist())
        cat_sel = st.multiselect("Alege nivelul ligii:", cat_disp, default=cat_disp)
        df_filt = df_f[df_f["Categorie Ligă"].isin(cat_sel)]
        
        ligi_disp = df_filt["Campionat"].unique().tolist()
        liga_sel = st.multiselect("Alege campionatul:", ligi_disp, default=ligi_disp)
        df_filt = df_filt[df_filt["Campionat"].isin(liga_sel)]
        
        st.dataframe(df_filt, use_container_width=True)
        if not df_filt.empty:
            m = st.selectbox("Salvează un meci în lista ta:", df_filt["Meci"].tolist())
            if st.button("➕ Salvează meciul"):
                st.session_state.watchlist.append({"Sport": "Fotbal", "Meci": m, "Salvat la": datetime.now().strftime("%Y-%m-%d")})
                st.success(f"Meciul {m} a fost salvat!")

elif pag == "🎾 Analiză Tenis":
    st.subheader("🎾 Analiză Tenis")
    if not df_t.empty:
        st.dataframe(df_t, use_container_width=True)
        m = st.selectbox("Salvează un meci în lista ta:", (df_t["Jucător 1"] + " vs " + df_t["Jucător 2"]).tolist())
        if st.button("➕ Salvează meciul de tenis"):
            st.session_state.watchlist.append({"Sport": "Tenis", "Meci": m, "Salvat la": datetime.now().strftime("%Y-%m-%d")})
            st.success(f"Meciul {m} a fost salvat!")

elif pag == "📌 Meciuri Salvate":
    st.subheader("📌 Meciurile tale salvate")
    if st.session_state.watchlist:
        st.table(pd.DataFrame(st.session_state.watchlist))
        if st.button("🗑️ Șterge toată lista"):
            st.session_state.watchlist = []
            st.rerun()
    else:
        st.info("Nu ai salvat încă niciun meci.")

elif pag == "🧮 Calculator și Cotă Corectă":
    st.subheader("🧮 Simulator Meci și Verificare Cotă")
    c1, c2, c3 = st.columns(3)
