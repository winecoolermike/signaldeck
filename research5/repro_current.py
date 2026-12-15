"""Step 1: reproduce the site's headline accuracy stat with independent code.
Site (backtest.py): last 252 daily signals per This Week ticker, live 4-vote score on a trailing 2-year window
of unadjusted daily bars, hit = sign(close[t+5]/close[t]-1) matches CALL/PUT, chance = same CALL/PUT mix with
the ticker's own up/down shares over its signal days; pooled over tickers with a full year (SPCX excluded).
Also checks that the vectorised full-history score used by the long backtest (daily5.py) gives the same bias.
"""
import sys, json, warnings
import numpy as np, pandas as pd, yfinance as yf
warnings.filterwarnings("ignore"); sys.path.insert(0, "..")
from signals import CFG, frame_signal, history
from lib5 import score_series

out = {"tickers": {}}
H = 5; tot = [0, 0, 0.0]; agree = [0, 0]
for sym in CFG["tickers"]:
    d = history(yf.Ticker(sym), "1d", "5y")
    start = max(0, len(d) - 252)
    rows = []
    for i in range(start, len(d)):
        t = d.index[i]; w = d.loc[(d.index > t - pd.DateOffset(years=2)) & (d.index <= t)]
        s = frame_signal(w); rows.append((i, s.get("bias")))
    vec = score_series(d)            # full-history vectorised score
    rr = []
    for i, b in rows:
        if b is None or i + H >= len(d): continue
        r = d.Close.iloc[i + H] / d.Close.iloc[i] - 1
        rr.append((b, r)); agree[1] += 1; agree[0] += int(vec["bias"].iloc[i] == b)
    df = pd.DataFrame(rr, columns=["b", "r"])
    pu, pd_ = (df.r > 0).mean(), (df.r < 0).mean()
    x = df[df.b != "NEUT"]
    hits = int(((x.b == "CALL") & (x.r > 0)).sum() + ((x.b == "PUT") & (x.r < 0)).sum())
    ch = float(((x.b == "CALL") * pu + (x.b == "PUT") * pd_).sum())
    full = len(d) >= 252 + 200
    out["tickers"][sym] = {"n": len(x), "hits": hits, "chance_n": round(ch, 2), "full_year": full}
    if full: tot[0] += hits; tot[1] += len(x); tot[2] += ch
out["pooled"] = {"n": tot[1], "hit_rate": round(tot[0] / tot[1], 4), "chance": round(tot[2] / tot[1], 4)}
out["vectorised_vs_windowed_bias_agreement"] = round(agree[0] / agree[1], 4)
json.dump(out, open("results_repro.json", "w"), indent=1)
print(json.dumps(out["pooled"]), out["vectorised_vs_windowed_bias_agreement"])
