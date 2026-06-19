#!/usr/bin/env python3
"""
streamlit_app.py — Bullish Reversal Screener (Streamlit front-end)
Run locally:  streamlit run streamlit_app.py
Deploy:       push this + screener_core.py + EQUITY_L_2.csv + bse_stocks.csv
              + requirements.txt to GitHub, then deploy on share.streamlit.io.
"""
import os, threading, datetime as dt
import pandas as pd
import streamlit as st
import screener_core as sc

st.set_page_config(page_title="Bullish Reversal Screener", layout="wide", page_icon=":chart_with_upwards_trend:")

# ---- bundled stock-list filenames (as uploaded). Change here if you rename them. ----
NSE_CSV = "EQUITY_L_2.csv"
BSE_CSV = "bse_stocks.csv"

# ----------------------------- large-font / high-contrast CSS -----------------------
st.markdown("""
<style>
html, body, [class*="css"] { font-size: 18px; }
.block-container { padding-top: 1.4rem; max-width: 1300px; }
h1 { font-size: 34px !important; }
h3 { font-size: 24px !important; margin-bottom: 2px; }
/* bigger tab labels */
button[data-baseweb="tab"] { font-size: 17px !important; font-weight: 700; padding: 8px 12px; }
[data-testid="stMetricValue"] { font-size: 30px; }
/* results table */
table.res { width:100%; border-collapse:collapse; font-size:17px; margin-top:6px; }
table.res th { background:#f4f7fb; color:#3a4654; text-transform:uppercase; font-size:13px;
  letter-spacing:.4px; text-align:left; padding:9px 11px; border-bottom:2px solid #d7dde5; }
table.res td { padding:9px 11px; border-bottom:1px solid #e6ebf1; text-align:left; }
table.res td.sym { font-weight:800; font-size:18px; }
table.res td.sym a { color:#0d47a1; text-decoration:none; }
table.res td.sym a:hover { text-decoration:underline; }
table.res td.sym .ex { font-size:11px; color:#3a4654; margin-left:5px; border:1px solid #d7dde5;
  border-radius:5px; padding:1px 5px; }
table.res td.nm { color:#3a4654; font-size:14px; }
table.res td.note { color:#3a4654; font-size:14px; }
table.res .ago { color:#8a93a0; font-size:12px; }
.vok { color:#1b7a2f; font-weight:800; } .vno { color:#aaa; }
.litline { color:#3a4654; font-size:17px; margin:0 0 8px; }
.gateline { color:#8a6d00; font-size:14px; margin:0 0 10px; }
</style>
""", unsafe_allow_html=True)

# ----------------------------------- list loaders -----------------------------------
def parse_nse(raw):
    raw = raw.rename(columns=lambda c: str(c).strip())
    out = pd.DataFrame({
        "symbol": raw["companyId"].astype(str).str.strip(),
        "name":   raw["Name"].astype(str).str.strip(),
        "sector": raw["Sector"].astype(str).str.strip() if "Sector" in raw else "",
        "exch":   "NSE"})
    out["yahoo"] = out["symbol"] + ".NS"
    return out[out["symbol"].str.len() > 0]

def parse_bse(raw):
    raw = raw.rename(columns=lambda c: str(c).strip())
    if "Status" in raw:
        raw = raw[raw["Status"].astype(str).str.strip().str.lower() == "active"]
    out = pd.DataFrame({
        "symbol": raw["Scrip ID"].astype(str).str.strip(),
        "name":   raw["Scrip Name"].astype(str).str.strip(),
        "sector": raw["Industry"].astype(str).str.strip() if "Industry" in raw else "",
        "exch":   "BSE"})
    out["yahoo"] = out["symbol"] + ".BO"
    return out[out["symbol"].str.len() > 0]

@st.cache_data(show_spinner=False)
def load_bundled(kind):
    path = NSE_CSV if kind == "NSE" else BSE_CSV
    if not os.path.exists(path):
        return None
    raw = pd.read_csv(path)
    return parse_nse(raw) if kind == "NSE" else parse_bse(raw)

def get_list(kind):
    df = load_bundled(kind)
    if df is not None:
        return df
    up = st.sidebar.file_uploader(f"{kind} list not found — upload its CSV", type="csv", key=f"up_{kind}")
    if up is not None:
        raw = pd.read_csv(up)
        return parse_nse(raw) if kind == "NSE" else parse_bse(raw)
    return None

# --------------------------- persistent, thread-safe fetch cache --------------------
@st.cache_resource
def _fetch_cache():
    return {}, threading.Lock()

def make_fetch_fn(daystamp, interval, rng):
    cache, lock = _fetch_cache()
    def f(yahoo):
        key = (yahoo, interval, daystamp)
        with lock:
            if key in cache:
                return cache[key]
        df = sc.fetch_ohlcv(yahoo, rng=rng, interval=interval)   # plain urllib in worker threads
        with lock:
            cache[key] = df
        return df
    return f

# ----------------------------------- table renderer ---------------------------------
def table_html(rows, unit="d"):
    trs = ""
    for r in rows:
        badge = "<span class='vok'>&#10003; vol</span>" if r["vol_confirmed"] else "<span class='vno'>&mdash;</span>"
        ago = "today" if r["bars_ago"] == 0 else f"{r['bars_ago']}{unit} ago"
        vr = f"{r['vol_ratio']}x" if r["vol_ratio"] is not None else "&mdash;"
        trs += (f"<tr><td class='sym'><a href='{sc.tv_url(r['exch'], r['symbol'])}' "
                f"target='_blank' rel='noopener'>{r['symbol']}</a><span class='ex'>{r['exch']}</span></td>"
                f"<td>{r['close']}</td><td>{r['date']}<br><span class='ago'>{ago}</span></td>"
                f"<td>{vr} {badge}</td><td>{r['stop']}</td><td>{r['risk']}%</td>"
                f"<td>{r['target']}</td><td class='nm'>{r['name']}</td>"
                f"<td class='note'>{r['note']}</td></tr>")
    return ("<table class='res'><tr><th>Symbol</th><th>Close</th><th>Signal</th>"
            "<th>Vol vs avg</th><th>Stop</th><th>Risk</th><th>2R target</th>"
            "<th>Company</th><th>Read</th></tr>" + trs + "</table>")

# =================================== SIDEBAR ========================================
st.sidebar.title("Screen settings")
exch = st.sidebar.radio("Exchange", ["NSE", "BSE", "Both"], index=0)
timeframe = st.sidebar.radio("Timeframe", ["Daily", "Weekly"], index=0,
            help="Weekly = each candle is one week. Patterns + the downtrend gate "
                 "are applied to weekly bars; signals are slower but more significant.")

frames = []
if exch in ("NSE", "Both"):
    nse = get_list("NSE")
    if nse is not None: frames.append(nse)
if exch in ("BSE", "Both"):
    bse = get_list("BSE")
    if bse is not None: frames.append(bse)

if not frames:
    st.title("Bullish Reversal Screener")
    st.warning("Stock-list CSV(s) not found. Place **EQUITY_L_2.csv** (NSE) and/or "
               "**bse_stocks.csv** (BSE) next to this app in your repo, or upload them in the sidebar.")
    st.stop()

uni = pd.concat(frames, ignore_index=True)
if exch == "Both":   # prefer NSE; drop BSE rows whose symbol already exists on NSE
    nse_syms = set(uni[uni["exch"] == "NSE"]["symbol"].str.upper())
    uni = uni[~((uni["exch"] == "BSE") & (uni["symbol"].str.upper().isin(nse_syms)))]
uni = uni.drop_duplicates(subset=["yahoo"]).reset_index(drop=True)

sectors = sorted(s for s in uni["sector"].dropna().unique() if s and s != "nan")
chosen = st.sidebar.multiselect("Sectors / industries (optional)", sectors)
if chosen:
    uni = uni[uni["sector"].isin(chosen)]

st.sidebar.markdown(f"**{len(uni)}** stocks match your filter.")
total_uni = len(uni)
scan_all = st.sidebar.checkbox("Scan ALL matching stocks (no limit)", value=False,
            help="Scans every matching stock in one pass. Slower (a few minutes for the full list) "
                 "and more likely to hit Yahoo rate limits, so concurrency is reduced and requests "
                 "are throttled automatically. Results cache per day, so re-runs are fast.")
if scan_all:
    max_n = total_uni
    shuffle = False
else:
    slider_max = min(max(total_uni, 50), 2000)
    max_n = st.sidebar.slider("Max stocks to scan", 20, slider_max, min(150, slider_max), step=10,
                help="Yahoo rate-limits large batches on cloud IPs.")
    shuffle = st.sidebar.checkbox("Random sample (vs first N alphabetically)", value=False)
scan_n  = st.sidebar.slider("Scan signals from last N bars", 1, 3, 1,
            help="1 = only the freshest completed bar.")
vol_only = st.sidebar.checkbox("Show volume-confirmed signals only", value=False)
workers = st.sidebar.slider("Fetch threads", 2, 16, 8,
            help="Auto-reduced for very large scans to avoid rate limits.")
run = st.sidebar.button("Run screen", type="primary", use_container_width=True)

if not scan_all and total_uni > max_n:
    uni = uni.sample(max_n, random_state=None) if shuffle else uni.head(max_n)

# =================================== MAIN ===========================================
st.title("Bullish Reversal Screener")
st.markdown("Long-only &middot; NSE/BSE &middot; tabs ordered by historical reversal frequency "
            "(highest first). Win-% are best-case historical frequencies (a ranking aid, "
            "not a tradeable win-rate). Every signal passes a prior-downtrend location gate.")

if run:
    rows = uni.to_dict("records")
    daystamp = str(dt.date.today())
    interval = "1wk" if timeframe == "Weekly" else "1d"
    rng = "5y" if timeframe == "Weekly" else "1y"   # weekly needs more history for indicators
    fetch_fn = make_fetch_fn(daystamp, interval, rng)
    n_scan = len(rows)
    if n_scan > 500:   # large scans: throttle to avoid Yahoo rate limits, but scan all
        eff_workers, req_delay = min(workers, 6), 0.15
        st.info(f"Scanning all {n_scan} stocks with throttling — this can take a few minutes. "
                "Results cache for the day, so the next run is instant.")
    else:
        eff_workers, req_delay = workers, 0.0
    bar = st.progress(0.0, text="Starting...")
    def prog(done, total, sym):
        bar.progress(done / total, text=f"Fetched {done}/{total}  ({sym})")
    with st.spinner(f"Screening {n_scan} stocks ({timeframe.lower()} candles)..."):
        results, scanned, failed = sc.run_screen(
            rows, fetch_fn=fetch_fn, scan_last_n=scan_n, max_workers=eff_workers,
            progress=prog, request_delay=req_delay)
    bar.empty()
    st.session_state["res"] = dict(results=results, scanned=scanned, failed=failed,
                                   scan_n=scan_n, timeframe=timeframe,
                                   when=dt.datetime.now().strftime("%d %b %Y %H:%M"))

if "res" in st.session_state:
    R = st.session_state["res"]
    results, scanned, failed = R["results"], R["scanned"], R["failed"]
    tf = R.get("timeframe", "Daily")
    unit = "w" if tf == "Weekly" else "d"
    disp = {n: [r for r in results[n] if (r["vol_confirmed"] or not vol_only)] for n in sc.PATTERN_NAMES}
    total = sum(len(v) for v in disp.values())

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Stocks scanned", scanned)
    c2.metric("Total signals", total)
    c3.metric("No data / failed", len(failed))
    c4.metric("Timeframe", tf)
    st.caption(f"Last run {R['when']} \u00b7 signals from the last {R['scan_n']} {tf.lower()} bar(s)")

    labels = [f"{wp}% \u00b7 {name} ({len(disp[name])})" for (name, wp, *_ ) in sc.PATTERNS]
    tabs = st.tabs(labels)
    for tab, (name, wp, src, tier, fn, plen, lit) in zip(tabs, sc.PATTERNS):
        with tab:
            st.markdown(f"### {name} &nbsp; <span style='font-size:16px;color:#445'>"
                        f"Tier {tier} &middot; {wp}% historical{'' if src else ' (est)'}</span>",
                        unsafe_allow_html=True)
            st.markdown(f"<p class='litline'>{lit}</p>", unsafe_allow_html=True)
            gate = "prior downtrend required" + (" + near a recent low" if plen == 1 else "")
            st.markdown(f"<p class='gateline'>Location gate: {gate}. Volume-confirmed sorted first.</p>",
                        unsafe_allow_html=True)
            rows = disp[name]
            if rows:
                st.markdown(table_html(rows, unit), unsafe_allow_html=True)
            else:
                st.info("No fresh signals in this category.")

    html = sc.build_html(results, scanned, failed, R["scan_n"], timeframe=tf)
    st.download_button("Download full HTML report", data=html,
                       file_name=f"bullish_screener_{tf.lower()}_{dt.date.today()}.html",
                       mime="text/html", use_container_width=True)
    if failed:
        with st.expander(f"{len(failed)} symbols returned no data (delisted / not on Yahoo / rate-limited)"):
            st.write(", ".join(failed))
else:
    st.info("Set your universe in the sidebar and press **Run screen**.")
