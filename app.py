"""
AI Crypto Scanner - Swing Trading Top Cryptocurrency
Sistem TERPISAH. Data Yahoo Finance lewat Cloudflare Worker.
Crypto = murni teknikal (tidak ada fundamental). Volatilitas tinggi, target/stop lebih lebar.
"""

import streamlit as st
import requests
import pandas as pd
from datetime import datetime
from urllib.parse import quote

st.set_page_config(page_title="Crypto Scanner", page_icon="₿", layout="wide", initial_sidebar_state="collapsed")

# ============================================================
PROXY = "https://yahoo-proxy.agusstockscaner.workers.dev/?url="
# ============================================================

st.markdown("""
<style>
    #MainMenu, footer, header { visibility: hidden; }
    .block-container { padding-top: 1rem !important; max-width: 100%; }
    .stock-card { background: linear-gradient(135deg,#1a1408,#291f0d); border:1px solid #3a2d1a; border-radius:12px; padding:14px; margin-bottom:10px; }
    .priority-card { border:1px solid #7a5a2d; box-shadow:0 0 15px rgba(255,184,0,0.15); }
    .badge { display:inline-block; padding:3px 10px; border-radius:12px; font-size:11px; font-weight:700; font-family:monospace; }
    .stButton button { width:100%; border-radius:8px; font-weight:600; }
    @media (max-width:768px){ .stock-card{padding:12px;font-size:13px;} h1{font-size:22px!important;} }
</style>
""", unsafe_allow_html=True)

# Top crypto by market cap (Yahoo format: SYMBOL-USD)
KATEGORI = {
    "MAJOR": ["BTC-USD","ETH-USD"],
    "LAYER 1": ["SOL-USD","ADA-USD","AVAX-USD","DOT-USD","NEAR-USD","APT-USD","SUI-USD","TRX-USD"],
    "POPULAR": ["XRP-USD","DOGE-USD","LINK-USD","LTC-USD","SHIB-USD","TON-USD"],
    "DEFI/UTIL": ["UNI-USD","MATIC-USD","ATOM-USD","BCH-USD","AAVE-USD","FIL-USD"],
    "EXCHANGE/AI": ["BNB-USD","ETC-USD","ICP-USD","INJ-USD"],
}
WATCHLIST = [c for l in KATEGORI.values() for c in l]

@st.cache_data(ttl=300)
def fetch_chart(symbol, rng="1y"):
    yahoo = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?range={rng}&interval=1d"
    try:
        r = requests.get(PROXY + quote(yahoo, safe=""), timeout=15)
        if r.status_code != 200: return None
        result = r.json()["chart"]["result"][0]
        q = result["indicators"]["quote"][0]
        clean = []
        for o,h,l,c,v in zip(q["open"],q["high"],q["low"],q["close"],q["volume"]):
            if all(x is not None for x in [o,h,l,c]) and o>0:
                clean.append((o,h,l,c,v if v else 0))
        if len(clean) < 50: return None
        o,h,l,c,v = zip(*clean)
        return {"open":list(o),"high":list(h),"low":list(l),"close":list(c),"volume":list(v)}
    except Exception:
        return None

def ema(d,p):
    if len(d)<p: return []
    out=[sum(d[:p])/p]; m=2/(p+1)
    for x in d[p:]: out.append((x-out[-1])*m+out[-1])
    return out
def rsi(d,p=14):
    if len(d)<p+1: return 50
    g=l=0
    for i in range(1,p+1):
        x=d[-i]-d[-i-1]
        if x>=0: g+=x
        else: l+=abs(x)
    ag,al=g/p,l/p
    if al==0: return 100
    return 100-(100/(1+ag/al))
def macd(d):
    e12,e26=ema(d,12),ema(d,26)
    if not e12 or not e26: return 0,0,0
    n=min(len(e12),len(e26))
    m=[e12[-n+i]-e26[-n+i] for i in range(n)]
    s=ema(m,9)
    h=m[-1]-(s[-1] if s else 0)
    hp=(m[-2]-s[-2]) if len(m)>1 and len(s)>1 else 0
    return m[-1],(s[-1] if s else 0),h-hp

def weekly_trend(cl):
    weekly = cl[::5]
    if len(weekly) < 10: return "NETRAL", 0
    we10 = ema(weekly, 10)
    if not we10: return "NETRAL", 0
    if weekly[-1] > we10[-1]: return "BULLISH", 3
    return "BEARISH", -2

def detect_accumulation(cl, vol):
    if len(vol) < 20 or sum(vol[-20:])==0: return False, 0
    rec = sum(vol[-5:])/5; old = sum(vol[-20:-5])/15
    pc5 = (cl[-1]-cl[-6])/cl[-6]*100 if len(cl)>=6 else 0
    if old>0 and rec > old*1.2 and -5 < pc5 < 8: return True, 5
    return False, 0

def detect_breakout(cl, hi, vol):
    if len(hi) < 21 or sum(vol[-20:])==0: return False, 0
    resist = max(hi[-21:-1]); avgv = sum(vol[-20:])/20
    if avgv>0 and cl[-1] > resist and vol[-1] > avgv*1.5: return True, 6
    return False, 0

def analyze(symbol, mbonus, regime):
    d = fetch_chart(symbol)
    if not d: return None
    op,hi,lo,cl,vol = d["open"],d["high"],d["low"],d["close"],d["volume"]
    harga = cl[-1]
    e20,e50 = ema(cl,20),ema(cl,50)
    if not e20 or not e50: return None
    has_vol = sum(vol[-20:]) > 0
    avgv = sum(vol[-20:])/20 if has_vol else 0
    vr = vol[-1]/avgv if avgv>0 else 1
    rv = rsi(cl)
    ml,ms,hist_mom = macd(cl)

    score = 0
    if harga>e20[-1]: score+=3
    if harga>e50[-1]: score+=3
    if e20[-1]>e50[-1]: score+=4
    # RSI crypto: zona lebih lebar karena volatil
    if 42<=rv<=70: score+=4
    elif rv>78: score-=4
    if ml>ms: score+=4
    if hist_mom>0: score+=2
    if has_vol:
        if vr>=1.8: score+=5
        elif vr>=1.3: score+=3

    wtrend,wbonus = weekly_trend(cl); score+=wbonus
    is_accum,ab = detect_accumulation(cl,vol); score+=ab
    is_breakout,bb = detect_breakout(cl,hi,vol); score+=bb

    if regime=="🔴 BEARISH":
        if harga>e20[-1] and wtrend=="BULLISH": score+=3
        else: score+=mbonus
    else: score+=mbonus

    sup = min(lo[-20:]); res = max(hi[-21:-1])
    rr = (res-harga)/(harga-sup) if harga>sup else 0
    crange = hi[-1]-lo[-1]
    if crange<=0: return None
    cpos = (cl[-1]-lo[-1])/crange
    nearhigh = cpos>=0.7
    of = 0
    if nearhigh: of+=3
    if has_vol and vr>=1.5: of+=3
    if cl[-1]>op[-1]: of+=2

    fp = score + of

    tags = []
    if is_accum: tags.append("🐋 Accum")
    if is_breakout: tags.append("🚀 Breakout")
    if wtrend=="BULLISH": tags.append("📈 Weekly Bull")
    if hist_mom>0: tags.append("⚡ MACD↑")
    smart = is_accum or is_breakout

    # Threshold crypto: target & stop lebih lebar
    if fp>=28 and rr>=1.5 and smart: dec="🔥 STRONG BUY"
    elif fp>=22 and rr>=1.2 and (smart or wtrend=="BULLISH"): dec="🎯 SWING"
    elif fp>=14: dec="👀 WATCH"
    else: dec="🚫 AVOID"

    if rr>=1.8 and nearhigh and smart: risk="MEDIUM"  # crypto tidak ada LOW risk!
    else: risk="HIGH"  # crypto default HIGH risk

    conf = max(0,min(90,int(fp*2.3)))  # cap lebih rendah, crypto kurang pasti
    tpct = ((res-harga)/harga)*100
    slpct = ((harga-sup)/harga)*100
    flow = "🐋 ACCUMULATION" if is_accum else "NORMAL"
    cat = next((k for k,l in KATEGORI.items() if symbol in l),"OTHER")
    return {"symbol":symbol.replace("-USD",""),"cat":cat,"harga":harga,
            "change":(cl[-1]-cl[-2])/cl[-2]*100,"fp":fp,"rr":rr,"conf":conf,"risk":risk,
            "flow":flow,"dec":dec,"tpct":tpct,"slpct":slpct,"rsi":rv,"vr":vr,
            "tags":tags,"wtrend":wtrend}

def regime():
    d = fetch_chart("BTC-USD", rng="6mo")  # BTC = patokan market crypto
    if not d: return "UNKNOWN",0
    cl = d["close"]; e20,e50 = ema(cl,20),ema(cl,50)
    if not e20 or not e50: return "UNKNOWN",0
    h = cl[-1]
    if h>e20[-1]>e50[-1]: return "🟢 STRONG BULLISH",4
    elif h>e50[-1]: return "🟡 NEUTRAL",0
    return "🔴 BEARISH",-4

@st.cache_data(ttl=3600)
def backtest_symbol(symbol, target_pct=8, sl_pct=5, hold_days=6):
    # Crypto: target 8% (lebih besar), stop 5% (lebih lebar) karena volatil
    d = fetch_chart(symbol, rng="1y")
    if not d: return None
    cl,hi,lo,vol = d["close"],d["high"],d["low"],d["volume"]
    wins=total=0
    for i in range(60, len(cl)-hold_days, 2):  # step 2 hari = ringan
        sub = cl[:i]; subhi = hi[:i]
        e20,e50 = ema(sub,20),ema(sub,50)
        if not e20 or not e50: continue
        rv = rsi(sub); ml,ms,_ = macd(sub)
        sig = (sub[-1]>e20[-1]>e50[-1] and 42<=rv<=70 and ml>ms)
        if sig:
            entry=cl[i]; fhigh=max(hi[i+1:i+1+hold_days])
            gain=(fhigh-entry)/entry*100
            total+=1
            if gain>=target_pct: wins+=1
    if total==0: return None
    return {"symbol":symbol.replace("-USD",""),"total":total,"wins":wins,"win_rate":wins/total*100}

fmtp = lambda p:"$"+format(round(p,2 if p<100 else 0),",")

c1,c2 = st.columns([3,1])
with c1:
    st.markdown("# ₿ Crypto Scanner")
    st.caption(f"Swing · Target 8%+ · Top Coins · Murni Teknikal · {datetime.now().strftime('%d %b %Y · %H:%M')}")
with c2:
    if st.button("🔄 Refresh", use_container_width=True, type="primary"):
        st.cache_data.clear(); st.rerun()

reg,bonus = regime()
if reg=="UNKNOWN":
    st.error("⚠️ Gagal ambil data BTC. Coba Refresh.")
else:
    st.info(f"**Market Regime Bitcoin:** {reg}")

st.warning("⚠️ CRYPTO SANGAT BERISIKO & VOLATIL. Bisa naik/turun 10-20% dalam sehari. Hanya pakai uang yang SIAP HILANG TOTAL. Market buka 24/7.")

if 'crypto_results' not in st.session_state:
    st.session_state.crypto_results=None
if st.session_state.crypto_results is None:
    prog = st.progress(0,text="Scanning crypto...")
    res=[]
    for i,s in enumerate(WATCHLIST):
        prog.progress((i+1)/len(WATCHLIST),text=f"Scanning {s}... ({i+1}/{len(WATCHLIST)})")
        r = analyze(s,bonus,reg)
        if r: res.append(r)
    prog.empty()
    st.session_state.crypto_results = sorted(res,key=lambda x:x["conf"],reverse=True)
results = st.session_state.crypto_results or []

def card(s,cls="stock-card"):
    color = {"🔥 STRONG BUY":"#ffb800","🎯 SWING":"#4da6ff","👀 WATCH":"#ffd32a","🚫 AVOID":"#ff4757"}.get(s["dec"],"#888")
    tp = s["harga"]*(1+s["tpct"]/100); sl = s["harga"]*(1-s["slpct"]/100)
    cc = "#00ff88" if s["change"]>=0 else "#ff4757"; cs = "+" if s["change"]>=0 else ""
    tags_html = " ".join([f'<span class="badge" style="background:#3a2d1a;color:#ffd98a;">{t}</span>' for t in s.get("tags",[])])
    st.markdown(f"""<div class="stock-card {cls}">
    <div style="display:flex;justify-content:space-between;margin-bottom:10px;">
    <div><div style="font-size:20px;font-weight:800;color:#fff;">{s['symbol']}</div>
    <div style="font-size:11px;color:#888;">{s['cat']}</div></div>
    <div style="text-align:right;"><div style="font-size:18px;font-weight:700;color:#fff;">{fmtp(s['harga'])}</div>
    <div style="font-size:12px;color:{cc};">{cs}{s['change']:.2f}%</div></div></div>
    <div style="background:#150f06;border-radius:8px;padding:10px;margin-bottom:10px;">
    <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px;text-align:center;">
    <div><div style="font-size:10px;color:#666;">CONFIDENCE</div><div style="font-size:18px;font-weight:700;color:{color};">{s['conf']}%</div></div>
    <div><div style="font-size:10px;color:#666;">TARGET</div><div style="font-size:16px;font-weight:700;color:#00ff88;">+{s['tpct']:.1f}%</div></div>
    <div><div style="font-size:10px;color:#666;">R/R</div><div style="font-size:16px;font-weight:700;color:#ffd32a;">{s['rr']:.1f}x</div></div></div></div>
    <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-bottom:10px;font-size:12px;">
    <div style="background:#150f06;padding:6px 10px;border-radius:6px;"><span style="color:#666;">🎯 Target:</span> <span style="color:#fff;">{fmtp(tp)}</span></div>
    <div style="background:#150f06;padding:6px 10px;border-radius:6px;"><span style="color:#666;">🛑 Stop:</span> <span style="color:#fff;">{fmtp(sl)}</span></div></div>
    <div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:6px;">
    <span class="badge" style="background:{color}22;color:{color};border:1px solid {color}66;">{s['dec']}</span>
    <span class="badge" style="background:#4a2020;color:#ffaaaa;">Risk: {s['risk']}</span></div>
    <div style="margin-bottom:6px;">{tags_html}</div>
    <div style="font-size:11px;color:#666;">RSI: {s['rsi']:.0f} · Vol: {s['vr']:.1f}x · Weekly: {s['wtrend']} · Flow: {s['flow']}</div></div>""",unsafe_allow_html=True)

t1,t2,t3,t4 = st.tabs(["🔥 Signals","📊 All","🧪 Backtest","ℹ️ Info"])
with t1:
    hot = [s for s in results if "STRONG BUY" in s["dec"] or "SWING" in s["dec"]]
    st.markdown(f"### 🔥 {len(hot)} Buy Signals")
    st.caption("Tag 🐋 Accum / 🚀 Breakout / 📈 Weekly Bull = kualitas lebih tinggi. Semua crypto = Risk HIGH.")
    if not hot: st.info("Tidak ada sinyal kuat saat ini.")
    for s in hot: card(s,"priority-card")
with t2:
    st.markdown(f"### 📊 All ({len(results)})")
    mc = st.slider("Min Confidence",0,90,35,5)
    fil = [s for s in results if s["conf"]>=mc]
    if fil:
        df = pd.DataFrame([{"Coin":s["symbol"],"Kategori":s["cat"],"Harga":fmtp(s["harga"]),
            "Conf%":s["conf"],"Target%":f"+{s['tpct']:.1f}","R/R":f"{s['rr']:.1f}x",
            "Weekly":s["wtrend"],"Sinyal":s["dec"].split()[1] if " " in s["dec"] else s["dec"]} for s in fil])
        st.dataframe(df,use_container_width=True,hide_index=True,height=500)
with t3:
    st.markdown("### 🧪 Backtest (Target 8% / 6 hari)")
    st.caption("Uji: berapa % sinyal historis BENAR naik ≥8% dalam 6 hari (data 1 tahun). Target crypto lebih besar (8%) karena volatil.")
    if st.button("▶️ Run Backtest"):
        prog2 = st.progress(0,text="Backtesting...")
        bt=[]
        for i,s in enumerate(WATCHLIST):
            prog2.progress((i+1)/len(WATCHLIST),text=f"Backtest {s}...")
            r = backtest_symbol(s)
            if r and r["total"]>=3: bt.append(r)
        prog2.empty()
        if bt:
            tt=sum(r["total"] for r in bt); tw=sum(r["wins"] for r in bt)
            wr=tw/tt*100 if tt else 0
            st.metric("📊 Win Rate Keseluruhan", f"{wr:.1f}%", f"{tw}/{tt} sinyal")
            st.caption(f"Dari {tt} sinyal historis, {tw} berhasil naik ≥8% dalam 6 hari.")
            df_bt = pd.DataFrame([{"Coin":r["symbol"],"Total":r["total"],
                "Wins":r["wins"],"Win Rate":f"{r['win_rate']:.0f}%"} for r in sorted(bt,key=lambda x:x["win_rate"],reverse=True)])
            st.dataframe(df_bt,use_container_width=True,hide_index=True,height=400)
            st.info("Ingat: crypto sangat volatil. Win rate bagus pun tidak menjamin masa depan. R/R & stop loss wajib.")
with t4:
    st.markdown("""
    ### ℹ️ Crypto Scanner
    
    **Beda crypto dengan saham:**
    - ❌ **Tidak ada fundamental** (PER/ROE/dll) — crypto murni teknikal
    - 🌐 **Market 24/7** — tidak ada jam tutup
    - 📊 **Patokan market = Bitcoin** (BTC memimpin, altcoin ikut)
    - 🎯 **Target lebih besar (8%)** & stop lebih lebar (5%) karena volatil
    
    **Coin yang dipindai:** Top market cap saja (BTC, ETH, SOL, dll). 
    Sengaja TIDAK masukkan altcoin kecil karena rawan manipulasi.
    
    ### ⚠️⚠️ PERINGATAN SERIUS CRYPTO
    - Crypto **JAUH lebih berisiko** dari saham
    - Bisa naik/turun **10-20% dalam sehari**, altcoin 50%+
    - Digerakkan sentimen/berita/tweet — sering **tidak rasional**
    - Indikator teknikal **kurang andal** di crypto vs saham
    - Banyak manipulasi whale, pump & dump, scam
    - Risiko exchange hack, kehilangan wallet
    - Diatur Bappebti di Indonesia
    
    ### 🛡️ Aturan Keras Crypto
    - **HANYA pakai uang yang siap hilang 100%**
    - Bukan uang darurat, kebutuhan, apalagi pinjaman
    - Semua sinyal di sini = **Risk HIGH** (tidak ada yang "aman")
    - Position size lebih KECIL dari saham (volatilitas tinggi)
    - **Stop loss wajib & lebih lebar** (5-8%)
    - Jangan FOMO saat coin "pump" — itu sering puncak sebelum dump
    
    ### Disclaimer
    Tools edukasi & analisa teknikal. BUKAN saran investasi.
    Crypto sangat spekulatif. Banyak orang kehilangan modal besar.
    Keputusan & risiko sepenuhnya di tangan kamu.
    """)
