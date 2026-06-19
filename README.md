# Bullish Reversal Screener (NSE / BSE)

Long-only candlestick + volume reversal screener. Scans NSE/BSE stocks, detects
16 bullish reversal categories, and shows results in tabs ordered by historical
reversal frequency (highest first). Every signal must pass a **prior-downtrend
location gate** — the thing that separates a real reversal read from noise.

## Repo layout (put all of these in the GitHub repo root)

```
streamlit_app.py              # the Streamlit UI
screener_core.py              # the detection engine (single source of truth)
bullish_reversal_screener.py  # optional command-line runner (no Streamlit needed)
requirements.txt
EQUITY_L_2.csv                # NSE list  (cols: companyId, Name, Sector, Industry)
bse_stocks.csv                # BSE list  (cols: Scrip Code, Scrip ID, Scrip Name, Status, ...)
```

> The two CSV filenames are referenced at the top of `streamlit_app.py`
> (`NSE_CSV`, `BSE_CSV`). If you rename the files, update those two lines.

## Run locally

```bash
pip install -r requirements.txt
streamlit run streamlit_app.py
```

## Deploy on Streamlit Community Cloud (free)

1. Push the repo (all files above) to GitHub.
2. Go to https://share.streamlit.io → **New app** → pick your repo/branch.
3. Set **Main file path** to `streamlit_app.py`. Deploy.

That's it — `requirements.txt` is picked up automatically.

## Using it

- **Exchange**: NSE, BSE, or Both (Both prefers NSE for dual-listed names).
- **Timeframe**: Daily or Weekly candles. Weekly applies the same patterns and
  downtrend gate to weekly bars (fetches ~5y of history) — fewer, slower, but more
  significant signals. The latest weekly candle is the in-progress week.
- **Sectors**: optional filter (NSE Sector / BSE Industry).
- **Max stocks to scan**: cap for a quick run, or tick **Scan ALL matching stocks**
  to scan the entire filtered list in one pass. Large scans (>500) auto-throttle
  (fewer threads + a small per-request delay) to avoid Yahoo rate limits — they
  take a few minutes the first time, then cache for the day so re-runs are instant.
- **Scan last N bars**: 1 = only the freshest completed bar (default). 2–3 catches
  signals from the last few sessions.
- **Volume-confirmed only**: show only signals whose signal-bar volume >=1.5x its
  20-day average.
- **Run screen** -> results appear in win-probability-ordered tabs. Each **stock
  symbol is a clickable link that opens its TradingView chart** in a new tab. There's
  also a button to download a full standalone HTML report (symbols clickable there too).

## Notes on accuracy

- Symbol mapping: NSE → `SYMBOL.NS`; BSE → `SCRIP_ID.BO` (the alphabetic Scrip ID,
  not the numeric code — that's what Yahoo serves reliably).
- Detection logic lives only in `screener_core.py` and is covered by synthetic
  unit tests: `python3 screener_core.py` (or `--selftest` on the CLI) checks that
  every detector fires after a downtrend and is *rejected* in an uptrend.
- The win-% on each tab is a **historical best-case reversal frequency** (a ranking
  aid), not a tradeable win-rate after costs. This is a research/screening tool,
  not investment advice.
```
