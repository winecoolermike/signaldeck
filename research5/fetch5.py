"""Round 5 data fetch (Yahoo Finance via yfinance, real data only).
Daily: max history, split+dividend adjusted, for the 118-ticker scan universe + ^VIX  -> data/<SYM>_1d.pkl
Intraday (regular session, unadjusted, as the live site uses): the 23 original tickers
  60m: 730d; 30m/15m/5m: 60d; 1m: last ~28 days in 7-day chunks -> data/<SYM>_<iv>.pkl
Run from research5/:  ../.venv/bin/python fetch5.py
"""
import sys, json, time, datetime as dt, warnings
import pandas as pd, yfinance as yf
warnings.filterwarnings("ignore")
sys.path.insert(0, "..")
from signals import CFG, universe_from_config

U = universe_from_config(CFG)
INTRA = list(dict.fromkeys(CFG["tickers"] + CFG["comparison_tickers"]))
log = {"fetched_at": dt.datetime.now(dt.timezone.utc).isoformat(), "yfinance": yf.__version__, "daily": {}, "intraday": {}}

def clean(d):
    d = d[["Open", "High", "Low", "Close", "Volume"]].dropna(subset=["Open", "High", "Low", "Close"])
    return d

b = yf.download(U + ["^VIX"], period="max", interval="1d", auto_adjust=True, group_by="ticker", threads=True, progress=False, timeout=60)
for s in U + ["^VIX"]:
    try:
        d = clean(b[s])
        if len(d) == 0:
            d = clean(yf.Ticker(s).history(period="max", interval="1d", auto_adjust=True))
        d.index = pd.DatetimeIndex(d.index).tz_localize(None).normalize()
        d.to_pickle(f"data/{s.replace('^', '')}_1d.pkl")
        log["daily"][s] = [str(d.index[0].date()), str(d.index[-1].date()), len(d)]
    except Exception as e:
        log["daily"][s] = f"error {e}"
print("daily done", len(log["daily"]), flush=True)

for iv, per in (("60m", "730d"), ("30m", "60d"), ("15m", "60d"), ("5m", "60d")):
    for s in INTRA:
        for k in range(3):
            try:
                d = clean(yf.Ticker(s).history(period=per, interval=iv, auto_adjust=False, prepost=False))
                break
            except Exception as e:
                d = None; time.sleep(3)
        if d is None or len(d) == 0:
            log["intraday"][f"{s}_{iv}"] = "no data"; continue
        d.index = pd.DatetimeIndex(d.index).tz_convert("America/New_York")
        d.to_pickle(f"data/{s}_{iv}.pkl")
        log["intraday"][f"{s}_{iv}"] = [str(d.index[0]), str(d.index[-1]), len(d)]
    print(iv, "done", flush=True)

end = dt.datetime.now(dt.timezone.utc)
for s in INTRA:
    parts = []
    for k in range(4):
        e = end - dt.timedelta(days=7 * k); st = e - dt.timedelta(days=7)
        try:
            p = yf.Ticker(s).history(start=st, end=e, interval="1m", auto_adjust=False, prepost=False)
            if len(p): parts.append(clean(p))
        except Exception:
            pass
    if not parts:
        log["intraday"][f"{s}_1m"] = "no data"; continue
    d = pd.concat(parts).sort_index(); d = d[~d.index.duplicated()]
    d.index = pd.DatetimeIndex(d.index).tz_convert("America/New_York")
    d.to_pickle(f"data/{s}_1m.pkl")
    log["intraday"][f"{s}_1m"] = [str(d.index[0]), str(d.index[-1]), len(d)]
print("1m done", flush=True)
json.dump(log, open("fetch5_log.json", "w"), indent=1)
