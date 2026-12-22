import streamlit as st
import pandas as pd
import math, requests, json, os
from datetime import datetime, timedelta

st.set_page_config(page_title="Predictor Sportiv Pro", page_icon="📊", layout="wide")

FISIER_JURNAL = "jurnal_salvat.json"
if "jurnal" not in st.session_state:
    if os.path.exists(FISIER_JURNAL):
        with open(FISIER_JURNAL, "r", encoding="utf-8") as f:
            st.session_state.jurnal = json.load(f)
    else:
        st.session_state.jurnal = []

HDR = {"User-Agent": "Mozilla/5.0"}

def salveaza_jurnal_local():
    with open(FISIER_JURNAL, "w", encoding="utf-8") as f:
        json.dump(st.session_state.jurnal, f, indent=4, ensure_ascii=False)

def pmf(k, mu):
    return (mu ** k) * math.exp(-mu) / math.factorial(k)

def cota(p):
    return round((100.0 / p) * 0.95, 2) if p > 1.0 else 50.0

def espn():
    return f"https://site{chr(46)}api{chr(46)}espn{chr(46)}com/apis/site/v2/sports/"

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
        "1 (%)": round(p1, 1), "Cotă 1": cota(p1), "X (%)": round(px, 1), "Cotă X": cota(px),
        "2 (%)": round(p2, 1), "Cotă 2": cota(p2), "Gazde 1 Rep (%)": round(w1h, 1), "Cotă W1H": cota(w1h),
        "Oaspeți 1 Rep (%)": round(w2h, 1), "Cotă W2H": cota(w2h), "Peste 1.5 (%)": round(p15, 1), "Cotă 1.5+": cota(p15),
        "Peste 2.5 (%)": round(p25, 1), "Cotă 2.5+": cota(p25), "GG (%)": round(pgg, 1), "Cotă GG": cota(pgg),
        "Cornere": round(6.8 + (mg + mo) * 1.15, 1), "Cartonașe": round((3.4 + (1.0 - min(1.0, abs(mg - mo) / 2.5)) * 1.3) * fc, 1),
        "TopScoruri": scoruri[:5]
    }

def xg_rec(rec, gazda):
    baza = 1.55 if gazda else 1.20
    try:
        p = [int(x) for x in rec.split("-")]
        if len(p) >= 3 and sum(p[:3]) > 0:
            baza = (1.15 if gazda else 0.90) + (p[0] / sum(p[:3])) * 0.95
    except Exception:
        pass
    return round(max(0.5, min(3.2, baza)), 2)

@st.cache_data(ttl=86400)
def get_fotbal(zile, data_curenta):
    res, baza = [], espn() + "soccer/"
    ligi = {
        "fifa.world": ("Cupa Mondială", 1, 1.05),
        "uefa.euro": ("Campionatul European (EURO)", 1, 1.05),
        "uefa.nations": ("Liga Națiunilor (Nations League)", 1, 1.00),
        "uefa.champions": ("Champions League", 1, 1.00),
        "uefa.europa": ("Europa League", 1, 1.05),
        "uefa.europa.conf": ("Conference League", 1, 1.05),
        "eng.1": ("Anglia - Premier League", 1, 0.90),
        "esp.1": ("Spania - La Liga", 1, 1.15),
        "ita.1": ("Italia - Serie A", 1, 1.10),
        "fra.1": ("Franța - Ligue 1", 1, 1.00),
        "rou.1": ("România - Superliga", 1, 1.20),
        "ned.1": ("Olanda - Eredivisie", 2, 0.85),
        "por.1": ("Portugalia - Primeira Liga", 2, 1.15),
        "tur.1": ("Turcia - Super Lig", 2, 1.15),
        "bel.1": ("Belgia - Pro League", 2, 0.95),
        "sco.1": ("Scoția - Premiership", 2, 1.00),
        "sui.1": ("Elveția - Super League", 2, 1.00),
        "cze.1": ("Cehia - First League", 2, 1.05),
        "eng.2": ("Anglia 2 - Championship", 3, 0.95),
        "eng.3": ("Anglia 3 - League One", 3, 0.95),
        "eng.4": ("Anglia 4 - League Two", 3, 0.95),
        "eng.5": ("Anglia 5 - National League", 3, 0.95),
        "esp.2": ("Spania 2 - La Liga 2", 3, 1.15),
        "ita.2": ("Italia 2 - Serie B", 3, 1.15),
        "fra.2": ("Franța 2 - Ligue 2", 3, 1.05),
        "ned.2": ("Olanda 2 - Eerste Divisie", 3, 0.90)
    }
    azi = datetime.now()
    for cod, (nume, nivel, fc) in ligi.items():
        for d in range(zile):
            try:
                r = requests.get(f"{baza}{cod}/scoreboard?dates={(azi + timedelta(days=d)).strftime('%Y%m%d')}", headers=HDR, timeout=5)
                if r.status_code == 200:
                    for ev in r.json().get("events", []):
                        stare = ev.get("status", {}).get("type", {}).get("state", "pre")
                        if stare == "post":
                            continue
                        eq = ev.get("competitions", [{}])[0].get("competitors", [])
                        if len(eq) == 2:
                            g, o = eq[0].get("team", {}).get("displayName", "G"), eq[1].get("team", {}).get("displayName", "O")
                            xgg, xgo = xg_rec(eq[0].get("records", [{}])[0].get("summary", "0-0-0"), True), xg_rec(eq[1].get("records", [{}])[0].get("summary", "0-0-0"), False)
                            res.append({"Nivel": nivel, "Data": ev.get("date", "")[:16].replace("T", " "), "Campionat": nume, "Meci": f"{g} vs {o}", "xG_G": xgg, "xG_O": xgo, **calcul_poisson(xgg, xgo, fc)})
            except Exception:
                pass
    df = pd.DataFrame(res)
    return df.drop_duplicates(subset=["Data", "Meci"]).sort_values(["Nivel", "Data"]).reset_index(drop=True) if not df.empty else df

@st.cache_data(ttl=86400)
def get_tenis(zile, data_curenta):
    res, baza = [], espn() + "tennis/"
    azi = datetime.now()
    for c, u in [("ATP", baza + "atp/scoreboard"), ("WTA", baza + "wta/scoreboard")]:
        for d in range(zile):
            data_q = (azi + timedelta(days=d)).strftime("%Y%m%d")
            try:
                r = requests.get(f"{u}?dates={data_q}", headers=HDR, timeout=5)
                if r.status_code == 200:
                    for ev in r.json().get("events", []):
                        lista_meciuri = list(ev.get("competitions", []))
                        for gr in ev.get("groupings", []):
                            lista_meciuri.extend(gr.get("competitions", []))

                        for cp in lista_meciuri:
                            stare = cp.get("status", {}).get("type", {}).get("state", "pre")
                            if stare == "post":
                                continue
                            cs = cp.get("competitors", [])
                            if len(cs) == 2:
                                j1 = cs[0].get("athlete", {}).get("displayName") or cs[0].get("team", {}).get("displayName", "TBD")
                                j2 = cs[1].get("athlete", {}).get("displayName") or cs[1].get("team", {}).get("displayName", "TBD")
                                r1 = cs[0].get("curatedRank", {}).get("current", 50)
                                r2 = cs[1].get("curatedRank", {}).get("current", 50)
                                pa = round((1.0 / (1.0 + 10.0 ** (((max(1500, 2250 - r2*3.5)) - (max(1500, 2250 - r1*3.5))) / 400.0))) * 100, 1)
                                pb = round(100.0 - pa, 1)
                                res.append({
                                    "Data": cp.get("date", "")[:10],
                                    "Turneu": f"{c} - {ev.get('name', c)}",
                                    "Jucător 1": f"{j1} (#{r1})",
                                    "J1 (%)": pa,
                                    "Cotă J1": cota(pa),
                                    "Jucător 2": f"{j2} (#{r2})",
                                    "J2 (%)": pb,
                                    "Cotă J2": cota(pb)
                                })
            except Exception:
                pass
    df = pd.DataFrame(res)
    return df.drop_duplicates(subset=["Data", "Turneu", "Jucător 1", "Jucător 2"]).reset_index(drop=True) if not df.empty else df

def selectii_f(df, limita=10):
    if df.empty:
        return pd.DataFrame()
    piete = [("1 (%)", "Cotă 1", "Victorie Gazde"), ("2 (%)", "Cotă 2", "Victorie Oaspeți"), ("Gazde 1 Rep (%)", "Cotă W1H", "Gazde 1 Repriză"), ("Oaspeți 1 Rep (%)", "Cotă W2H", "Oaspeți 1 Repriză"), ("Peste 1.5 (%)", "Cotă 1.5+", "Peste 1.5 Goluri"), ("Peste 2.5 (%)", "Cotă 2.5+", "Peste 2.5 Goluri"), ("GG (%)", "Cotă GG", "Ambele Marchează")]
    sel = []
    for _, r in df.iterrows():
        best = None
        for cp, cc, nm in piete:
            if 1.25 <= r[cc] <= 2.00 and (best is None or r[cp] > best["Șansă (%)"]):
                best = {"Nivel": r["Nivel"], "Data": r["Data"], "Campionat": r["Campionat"], "Meci": r["Meci"], "Pronostic": nm, "Șansă (%)": r[cp], "Cotă Est.": r[cc]}
        if best:
            sel.append(best)
    out = pd.DataFrame(sel)
    return out.sort_values(["Nivel", "Șansă (%)"], ascending=[True, False]).drop(columns=["Nivel"]).head(limita).reset_index(drop=True) if not out.empty else out

def selectii_t(df, limita=10):
    if df.empty:
        return pd.DataFrame()
    sel = []
    for _, r in df.iterrows():
        for cp, cc, juc in [("J1 (%)", "Cotă J1", r["Jucător 1"]), ("J2 (%)", "Cotă J2", r["Jucător 2"])]:
            if 1.25 <= r[cc] <= 2.00:
                sel.append({"Data": r["Data"], "Turneu": r["Turneu"], "Meci": f"{r['Jucător 1']} vs {r['Jucător 2']}", "Pronostic": f"Câștigă {juc}", "Șansă (%)": r[cp], "Cotă Est.": r[cc]})
    out = pd.DataFrame(sel)
    return out.drop_duplicates(subset=["Meci"]).sort_values("Șansă (%)", ascending=False).head(limita).reset_index(drop=True) if not out.empty else out

azi_str = datetime.now().strftime("%Y-%m-%d")
peste_14_str = (datetime.now() + timedelta(days=14)).strftime("%Y-%m-%d")

st.title("📊 Predictor Sportiv Pro")
st.sidebar.info(f"📅 Actualizat pentru: **{azi_str}**\n(Interval: până pe **{peste_14_str}**)")
pag = st.sidebar.radio("Meniu:", ["🏆 Top 10 Cote", "🎟️ Generator Bilete (2 -> 20 meciuri)", "🎯 Scoruri Exacte", "🏠 Panou Principal", "📌 Jurnal & Istoric"])
zile = st.sidebar.slider("Zile în avans:", 1, 14, 14)

if st.sidebar.button("🔄 Actualizează datele acum"):
    st.cache_data.clear()
    st.rerun()

df_f, df_t = get_fotbal(zile, azi_str), get_tenis(zile, azi_str)
tf, tt = selectii_f(df_f, 10), selectii_t(df_t, 10)
toate_f, toate_t = selectii_f(df_f, 40), selectii_t(df_t, 40)

if pag == "🏆 Top 10 Cote":
    c1, c2 = st.columns(2)
    with c1:
        st.subheader("⚽ Top 10 Fotbal (1.25 - 2.00)")
        if not tf.empty:
            st.dataframe(tf, use_container_width=True, hide_index=True)
        else:
            st.info("Nu sunt meciuri de fotbal în acest interval de cote.")
    with c2:
        st.subheader("🎾 Top 10 Tenis (1.25 - 2.00)")
        if not tt.empty:
            st.dataframe(tt, use_container_width=True, hide_index=True)
        else:
            st.info("⏸️ Pauză competițională ATP/WTA – meciurile revin la finalul lunii decembrie.")

    st.divider()
    st.subheader(f"📋 Toate selecțiile disponibile ({len(toate_f) + len(toate_t)} meciuri în următoarele {zile} zile)")
    
    t1, t2 = st.tabs([f"⚽ Fotbal ({len(toate_f)})", f"🎾 Tenis ({len(toate_t)})"])
    with t1:
        if not toate_f.empty:
            st.dataframe(toate_f, use_container_width=True, hide_index=True)
        else:
            st.write("Niciun meci găsit.")
    with t2:
        if not toate_t.empty:
            st.dataframe(toate_t, use_container_width=True, hide_index=True)
        else:
            st.write("Niciun meci de tenis activ momentan.")

elif pag == "🎟️ Generator Bilete (2 -> 20 meciuri)":
    comb = pd.concat([toate_f.assign(Sport="Fotbal"), toate_t.assign(Sport="Tenis")], ignore_index=True) if (not toate_f.empty or not toate_t.empty) else pd.DataFrame()
    if len(comb) >= 2:
        maraton = comb[comb["Cotă Est."] >= 1.40].head(20)
        if len(maraton) < 20:
            maraton = comb.sort_values("Cotă Est.", ascending=False).head(20)
        variante = [
            ("🟢 Bilet Sigur (2 meciuri)", comb.head(2)),
            ("🟡 Bilet Echilibrat (5 meciuri)", comb.head(5)),
            ("🔴 Bilet Mega (10 meciuri)", comb.head(10)),
            ("🚀 Bilet Maraton 14 Zile (20 meciuri - Cotă 1000+)", maraton)
        ]
        for titlu, b in variante:
            if len(b) >= 2:
                st.markdown(f"### {titlu} ({len(b)} meciuri) — **Cotă Totală: {round(b['Cotă Est.'].prod(), 2)}**")
                st.table(b[["Sport", "Data", "Meci", "Pronostic", "Șansă (%)", "Cotă Est."]])
                if st.button(f"💾 Salvează {titlu}", key=titlu):
                    for _, rw in b.iterrows():
                        st.session_state.jurnal.append({"Data": rw["Data"], "Sport": rw["Sport"], "Meci": rw["Meci"], "Pronostic": rw["Pronostic"], "Cotă": rw["Cotă Est."], "Status": "⏳ În așteptare"})
                    salveaza_jurnal_local()
                    st.success("Bilet salvat permanent în Jurnal!")
    else:
        st.info("Insuficiente meciuri active.")

elif pag == "🎯 Scoruri Exacte":
    if not df_f.empty:
        msel = st.selectbox("Alege meciul:", df_f["Meci"].tolist())
        rw = df_f[df_f["Meci"] == msel].iloc[0]
        c1, c2 = st.columns(2)
        with c1:
            st.write(f"**{rw['Campionat']}** | {rw['Data']} | Goluri așteptate: `{rw['xG_G']} - {rw['xG_O']}`")
            st.write(f"• **1 / X / 2:** `{rw['1 (%)']}%` ({rw['Cotă 1']}) | `{rw['X (%)']}%` ({rw['Cotă X']}) | `{rw['2 (%)']}%` ({rw['Cotă 2']})")
            st.write(f"• **Câștigă 1 Repriză:** Gazde `{rw['Gazde 1 Rep (%)']}%` ({rw['Cotă W1H']}) | Oaspeți `{rw['Oaspeți 1 Rep (%)']}%` ({rw['Cotă W2H']})")
            st.write(f"• **Goluri:** 1.5+ `{rw['Peste 1.5 (%)']}%` ({rw['Cotă 1.5+']}) | 2.5+ `{rw['Peste 2.5 (%)']}%` ({rw['Cotă 2.5+']}) | GG `{rw['GG (%)']}%` ({rw['Cotă GG']})")
            st.write(f"• **Cornere Estimate:** `{rw['Cornere']}` | **Cartonașe Estimate:** `{rw['Cartonașe']}`")
        with c2:
            dfs = pd.DataFrame(rw["TopScoruri"], columns=["Scor Exact", "Șansă (%)"])
            dfs["Cotă Est."] = dfs["Șansă (%)"].apply(cota)
            st.table(dfs)

elif pag == "🏠 Panou Principal":
    if not df_f.empty:
        st.subheader(f"⚽ Fotbal ({len(df_f)} meciuri)")
        st.dataframe(df_f.drop(columns=["Nivel", "xG_G", "xG_O", "TopScoruri"]), use_container_width=True)
    if not df_t.empty:
        st.subheader(f"🎾 Tenis ({len(df_t)} meciuri)")
        st.dataframe(df_t, use_container_width=True)

elif pag == "📌 Jurnal & Istoric":
    c1, c2 = st.columns(2)
    fup = c1.file_uploader("📂 Încarcă Jurnal (CSV):", type=["csv"])
    if fup:
        st.session_state.jurnal = pd.read_csv(fup).to_dict("records")
        salveaza_jurnal_local()
    if st.session_state.jurnal:
        ed = st.data_editor(pd.DataFrame(st.session_state.jurnal), column_config={"Status": st.column_config.SelectboxColumn("Status", options=["⏳ În așteptare", "✅ Câștigat", "❌ Pierdut"])}, use_container_width=True)
        st.session_state.jurnal = ed.to_dict("records")
        salveaza_jurnal_local()
        fin, win = ed[ed["Status"] != "⏳ În așteptare"], ed[ed["Status"] == "✅ Câștigat"]
        if len(fin) > 0:
            st.metric("Rată Succes", f"{round(len(win)/len(fin)*100, 1)}%", f"Profit: {round(win['Cotă'].sum() - len(fin), 2)} u.")
        c2.download_button("💾 Descarcă CSV", ed.to_csv(index=False).encode("utf-8"), "jurnal.csv", "text/csv")
    else:
        st.info("Salvează un bilet din '🎟️ Generator Bilete' sau încarcă un CSV.")

