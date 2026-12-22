import streamlit as st
import pandas as pd
import math, requests
from datetime import datetime, timedelta

st.set_page_config(page_title="Predictor Sportiv Pro", page_icon="📊", layout="wide")

if "jurnal" not in st.session_state:
    st.session_state.jurnal = []

HDR = {"User-Agent": "Mozilla/5.0"}

def pmf(k, mu):
    return (mu ** k) * math.exp(-mu) / math.factorial(k)

def cota_din_prob(p):
    return round((100.0 / p) * 0.95, 2) if p > 1.0 else 50.0

def repriza(mg, mo):
    pg = po = 0.0
    for i in range(6):
        for j in range(6):
            p = pmf(i, mg) * pmf(j, mo)
            if i > j: pg += p
            elif j > i: po += p
    return pg, po

def calcul_poisson(mg, mo, fc=1.0):
    p1 = px = p2 = p15 = p25 = pgg = 0.0
    scoruri = []
    for i in range(6):
        for j in range(6):
            p = pmf(i, mg) * pmf(j, mo)
            scoruri.append((f"{i} - {j}", round(p * 100, 1)))
            if i > j: p1 += p
            elif i == j: px += p
            else: p2 += p
            if i + j > 1.5: p15 += p
            if i + j > 2.5: p25 += p
            if i > 0 and j > 0: pgg += p
    scoruri.sort(key=lambda x: x[1], reverse=True)
    g1, o1 = repriza(mg * 0.45, mo * 0.45)
    g2, o2 = repriza(mg * 0.55, mo * 0.55)
    w1h = (1.0 - (1.0 - g1) * (1.0 - g2)) * 100
    w2h = (1.0 - (1.0 - o1) * (1.0 - o2)) * 100
    p1, px, p2, p15, p25, pgg = p1*100, px*100, p2*100, p15*100, p25*100, pgg*100
    return {
        "1 (%)": round(p1, 1), "Cotă 1": cota_din_prob(p1),
        "X (%)": round(px, 1), "Cotă X": cota_din_prob(px),
        "2 (%)": round(p2, 1), "Cotă 2": cota_din_prob(p2),
        "Gazde 1 Rep (%)": round(w1h, 1), "Cotă W1H": cota_din_prob(w1h),
        "Oaspeți 1 Rep (%)": round(w2h, 1), "Cotă W2H": cota_din_prob(w2h),
        "Peste 1.5 (%)": round(p15, 1), "Cotă 1.5+": cota_din_prob(p15),
        "Peste 2.5 (%)": round(p25, 1), "Cotă 2.5+": cota_din_prob(p25),
        "GG (%)": round(pgg, 1), "Cotă GG": cota_din_prob(pgg),
        "Cornere": round(6.8 + (mg + mo) * 1.15, 1),
        "Cartonașe": round((3.4 + (1.0 - min(1.0, abs(mg - mo) / 2.5)) * 1.3) * fc, 1),
        "TopScoruri": scoruri[:5]
    }

def calcul_elo(ea, eb):
    pa = (1.0 / (1.0 + 10.0 ** ((eb - ea) / 400.0))) * 100
    pb = 100.0 - pa
    return round(pa, 1), cota_din_prob(pa), round(pb, 1), cota_din_prob(pb), round(19.5 + (1.0 - abs(pa - pb)/100.0) * 5.5, 1)

def espn():
    d = chr(46)
    return f"https://site{d}api{d}espn{d}com/apis/site/v2/sports/"

def xg_rec(rec, gazda):
    baza = 1.55 if gazda else 1.20
    try:
        p = [int(x) for x in rec.split("-")]
        if len(p) >= 3 and sum(p[:3]) > 0:
            baza = (1.15 if gazda else 0.90) + (p[0] / sum(p[:3])) * 0.95
    except Exception:
        pass
    return round(max(0.5, min(3.2, baza)), 2)

@st.cache_data(ttl=14400)
def get_fotbal(zile):
    res, baza = [], espn() + "soccer/"
    ligi = {
        "uefa.champions": ("Liga Campionilor", 1, 1.0), "eng.1": ("Anglia - Premier League", 1, 0.9),
        "esp.1": ("Spania - La Liga", 1, 1.15), "ita.1": ("Italia - Serie A", 1, 1.1),
        "ger.1": ("Germania - Bundesliga", 1, 0.95), "fra.1": ("Franța - Ligue 1", 1, 1.0),
        "rou.1": ("România - Superliga", 1, 1.2), "ned.1": ("Olanda - Eredivisie", 2, 0.85),
        "por.1": ("Portugalia - Primeira Liga", 2, 1.15), "tur.1": ("Turcia - Super Lig", 2, 1.15),
        "sco.1": ("Scoția - Premiership", 2, 1.0), "bel.1": ("Belgia - Pro League", 2, 0.95),
        "eng.2": ("Anglia 2 - Championship", 3, 0.95), "eng.3": ("Anglia 3 - League One", 3, 0.95),
        "esp.2": ("Spania 2 - La Liga 2", 3, 1.15), "ita.2": ("Italia 2 - Serie B", 3, 1.15),
        "ger.2": ("Germania 2 - 2. Bundesliga", 3, 1.0)
    }
    azi = datetime.now()
    for cod, (nume, nivel, fc) in ligi.items():
        for d in range(zile):
            zi = (azi + timedelta(days=d)).strftime("%Y%m%d")
            try:
                r = requests.get(f"{baza}{cod}/scoreboard?dates={zi}", headers=HDR, timeout=6)
                if r.status_code == 200:
                    for ev in r.json().get("events", []):
                        eq = ev.get("competitions", [{}])[0].get("competitors", [])
                        if len(eq) == 2:
                            g, o = eq[0].get("team", {}).get("displayName", "G"), eq[1].get("team", {}).get("displayName", "O")
                            rg = eq[0].get("records", [{}])[0].get("summary", "0-0-0")
                            ro = eq[1].get("records", [{}])[0].get("summary", "0-0-0")
                            xgg, xgo = xg_rec(rg, True), xg_rec(ro, False)
                            probs = calcul_poisson(xgg, xgo, fc)
                            cat = "1. Ligi Top" if nivel == 1 else ("2. Ligi Medii" if nivel == 2 else "3. Ligi Inferioare")
                            res.append({"Nivel": nivel, "Categorie": cat, "Data": ev.get("date", "")[:16].replace("T", " "), "Campionat": nume, "Meci": f"{g} vs {o}", "xG_G": xgg, "xG_O": xgo, **probs})
            except Exception:
                pass
    df = pd.DataFrame(res)
    return df.drop_duplicates(subset=["Data", "Meci"]).sort_values(["Nivel", "Data"]).reset_index(drop=True) if not df.empty else df

@st.cache_data(ttl=14400)
def get_tenis():
    res, baza = [], espn() + "tennis/"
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
                                j1, j2 = cs[0].get("athlete", {}).get("displayName", "J1"), cs[1].get("athlete", {}).get("displayName", "J2")
                                r1, r2 = cs[0].get("curatedRank", {}).get("current", 50), cs[1].get("curatedRank", {}).get("current", 50)
                                pa, ca, pb, cb, gm = calcul_elo(max(1500, 2250 - r1 * 3.5), max(1500, 2250 - r2 * 3.5))
                                res.append({"Data": cp.get("date", "")[:10], "Turneu": f"{c} - {t}", "Jucător 1": f"{j1} (#{r1})", "J1 (%)": pa, "Cotă J1": ca, "Jucător 2": f"{j2} (#{r2})", "J2 (%)": pb, "Cotă J2": cb, "Game-uri": gm})
        except Exception:
            pass
    return pd.DataFrame(res)

def top10_f(df):
    if df.empty: return pd.DataFrame()
    piete = [("1 (%)", "Cotă 1", "Victorie Gazde"), ("2 (%)", "Cotă 2", "Victorie Oaspeți"), ("Gazde 1 Rep (%)", "Cotă W1H", "Gazde 1 Repriză"), ("Oaspeți 1 Rep (%)", "Cotă W2H", "Oaspeți 1 Repriză"), ("Peste 1.5 (%)", "Cotă 1.5+", "Peste 1.5 Goluri"), ("Peste 2.5 (%)", "Cotă 2.5+", "Peste 2.5 Goluri"), ("GG (%)", "Cotă GG", "Ambele Marchează")]
    sel = []
    for _, r in df.iterrows():
        best = None
        for col_p, col_c, nume in piete:
            cota, prob = r[col_c], r[col_p]
            if 1.25 <= cota <= 2.00 and (best is None or prob > best["Șansă (%)"]):
                best = {"Nivel": r["Nivel"], "Data": r["Data"], "Campionat": r["Campionat"], "Meci": r["Meci"], "Pronostic": nume, "Șansă (%)": prob, "Cotă Est.": cota}
        if best: sel.append(best)
    out = pd.DataFrame(sel)
    return out.sort_values(["Nivel", "Șansă (%)"], ascending=[True, False]).drop(columns=["Nivel"]).head(10).reset_index(drop=True) if not out.empty else out

def top10_t(df):
    if df.empty: return pd.DataFrame()
    sel = []
    for _, r in df.iterrows():
        for col_p, col_c, juc in [("J1 (%)", "Cotă J1", r["Jucător 1"]), ("J2 (%)", "Cotă J2", r["Jucător 2"])]:
            cota, prob = r[col_c], r[col_p]
            if 1.25 <= cota <= 2.00:
                sel.append({"Data": r["Data"], "Turneu": r["Turneu"], "Meci": f"{r['Jucător 1']} vs {r['Jucător 2']}", "Pronostic": f"Câștigă {juc}", "Șansă (%)": prob, "Cotă Est.": cota})
    out = pd.DataFrame(sel)
    return out.drop_duplicates(subset=["Meci"]).sort_values("Șansă (%)", ascending=False).head(10).reset_index(drop=True) if not out.empty else out

st.title("📊 Predictor Sportiv Pro – Fotbal & Tenis")
pag = st.sidebar.radio("Meniu:", ["🏆 Top 10 Cote (1.25 - 2.00)", "🎟️ Generator Bilete Automate", "🎯 Scoruri Exacte & Detalii", "🏠 Panou Principal", "📌 Jurnal & Istoric ROI"])
zile = st.sidebar.slider("Zile în avans:", 1, 14, 14)
if st.sidebar.button("🔄 Actualizează datele"):
    st.cache_data.clear()
    st.rerun()

df_f, df_t = get_fotbal(zile), get_tenis()
tf, tt = top10_f(df_f), top10_t(df_t)

if pag == "🏆 Top 10 Cote (1.25 - 2.00)":
    c1, c2 = st.columns(2)
    with c1:
        st.subheader("⚽ Top 10 Fotbal (Ligi Bune -> Inferioare)")
        st.dataframe(tf, use_container_width=True) if not tf.empty else st.info("Fără selecții.")
    with c2:
        st.subheader("🎾 Top 10 Tenis (ATP & WTA)")
        st.dataframe(tt, use_container_width=True) if not tt.empty else st.info("Fără selecții.")

elif pag == "🎟️ Generator Bilete Automate":
    st.subheader("🎟️ Bilete Generate Automat din Selecțiile de Top")
    combinat = pd.concat([tf.assign(Sport="Fotbal"), tt.assign(Sport="Tenis")], ignore_index=True) if (not tf.empty or not tt.empty) else pd.DataFrame()
    if len(combinat) >= 2:
        for titlu, nr in [("🟢 Biletul Sigur (2 selecții)", 2), ("🟡 Biletul Echilibrat (4 selecții)", 4), ("🔴 Biletul Mega Cotă (6 selecții)", 6)]:
            if len(combinat) >= nr:
                bilet = combinat.head(nr)
                cota_tot = round(bilet["Cotă Est."].prod(), 2)
                st.markdown(f"### {titlu} — **Cotă Totală: {cota_tot}**")
                st.table(bilet[["Sport", "Data", "Meci", "Pronostic", "Șansă (%)", "Cotă Est."]])
                if st.button(f"💾 Salvează {titlu} în Jurnal", key=titlu):
                    for _, row in bilet.iterrows():
st.session_state.jurnal.append({"Data": row["Data"], "Sport": row["Sport"], "Meci": row["Meci"], "Pronostic": row["Pronostic"], "Cotă": row["Cotă Est."], "Status": "⏳ În așteptare"})
st.success("Bilet salvat în Jurnal!")
else:
st.info("Nu sunt suficiente meciuri active pentru a genera bilete.")
elif pag == "🎯 Scoruri Exacte & Detalii":
st.subheader("🎯 Analiză Meci & Top 5 Scoruri Exacte Probabile")
if not df_f.empty:
meci_sel = st.selectbox("Alege un meci de fotbal:", df_f["Meci"].tolist())
row = df_f[df_f["Meci"] == meci_sel].iloc[0]
c1, c2 = st.columns(2)
with c1:
st.markdown(f"Campionat: {row['Campionat']} | Data: {row['Data']}")
st.markdown(f"Goluri așteptate (xG): Gazde {row['xG_G']} vs Oaspeți {row['xG_O']}")
st.write(f"• 1 / X / 2: {row['1 (%)']}% (Cotă {row['Cotă 1']}) | {row['X (%)']}% (Cotă {row['Cotă X']}) | {row['2 (%)']}% (Cotă {row['Cotă 2']})")
st.write(f"• Câștigă 1 Repriză: Gazde {row['Gazde 1 Rep (%)']}% (Cotă {row['Cotă W1H']}) | Oaspeți {row['Oaspeți 1 Rep (%)']}% (Cotă {row['Cotă W2H']})")
st.write(f"• Goluri: Peste 1.5 {row['Peste 1.5 (%)']}% (Cotă {row['Cotă 1.5+']}) | Peste 2.5 {row['Peste 2.5 (%)']}% (Cotă {row['Cotă 2.5+']}) | GG {row['GG (%)']}% (Cotă {row['Cotă GG']})")
st.write(f"• Cornere Estimate: {row['Cornere']} | Cartonașe Estimate: {row['Cartonașe']}")
with c2:
st.markdown("### 🔢 Top 5 Scoruri Exacte Probabile")
df_scor = pd.DataFrame(row["TopScoruri"], columns=["Scor Exact", "Probabilitate (%)"])
df_scor["Cotă Estimată"] = df_scor["Probabilitate (%)"].apply(cota_din_prob)
st.table(df_scor)
elif pag == "🏠 Panou Principal":
cols_ascunse = ["Nivel", "xG_G", "xG_O", "TopScoruri"]
st.subheader(f"⚽ Fotbal ({len(df_f)} meciuri – toate cotele și piețele)")
if not df_f.empty:
st.dataframe(df_f.drop(columns=cols_ascunse), use_container_width=True)
st.subheader(f"🎾 Tenis ({len(df_t)} meciuri)")
if not df_t.empty:
st.dataframe(df_t, use_container_width=True)
elif pag == "📌 Jurnal & Istoric ROI":
st.subheader("📌 Jurnalul Tău de Predicții & Rata de Succes")
c_up, c_dl = st.columns(2)
fisier_up = c_up.file_uploader("📂 Încarcă un jurnal salvat anterior (CSV):", type=["csv"])
if fisier_up is not None:
st.session_state.jurnal = pd.read_csv(fisier_up).to_dict("records")
st.success("Jurnal încărcat!")
if st.session_state.jurnal:
df_j = pd.DataFrame(st.session_state.jurnal)
df_editat = st.data_editor(df_j, column_config={"Status": st.column_config.SelectboxColumn("Status", options=["⏳ În așteptare", "✅ Câștigat", "❌ Pierdut"])}, use_container_width=True)
st.session_state.jurnal = df_editat.to_dict("records")
total_j = len(df_editat[df_editat["Status"] != "⏳ În așteptare"])
castigate = len(df_editat[df_editat["Status"] == "✅ Câștigat"])
if total_j > 0:
rata = round((castigate / total_j) * 100, 1)
profit = round(df_editat[df_editat["Status"] == "✅ Câștigat"]["Cotă"].sum() - total_j, 2)
st.metric("Rată de Succes", f"{rata}% ({castigate}/{total_j})", f"Profit net (1 unitate/pariu): {profit} u.")
c_dl.download_button("💾 Descarcă Jurnalul (Backup CSV)", df_editat.to_csv(index=False).encode("utf-8"), "jurnal_pariuri.csv", "text/csv")
else:
st.info("Salvează un bilet din secțiunea '🎟️ Generator Bilete Automate' sau încarcă un fișier CSV.")
