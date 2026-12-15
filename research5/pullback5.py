"""Round 5 pullback-rule variants (PREREG5.md). Trade-based: enter at the signal close, exit at the first close above
SMA(X) or after 10 trading days; one position per ticker at a time; 0.05%/side. Baseline: every uptrend day
(close > SMA200, plus the variant's gate) entered with the same exit (overlapping). Writes results_pullback5.json."""
import sys, json, math, os, warnings
import numpy as np, pandas as pd
warnings.filterwarnings("ignore"); sys.path.insert(0, "..")
from signals import CFG, universe_from_config, rsi
from lib5 import binom_sf

TRAIN = ("2005-01-01", "2022-12-31"); TEST_START = "2023-01-01"; COST = 0.001; MAXH = 10; ALPHA = 0.05 / 206
U = [s for s in universe_from_config(CFG) if os.path.exists(f"data/{s}_1d.pkl")]
spy = pd.read_pickle("data/SPY_1d.pkl").Close; spy_up = (spy > spy.rolling(200).mean())

def ticker_rows(s):
    d = pd.read_pickle(f"data/{s}_1d.pkl"); c = d.Close.values; n = len(c)
    s200 = d.Close.rolling(200).mean().values; r2 = rsi(d.Close, 2).values
    g = spy_up.reindex(d.index).fillna(False).astype(bool).values
    out = {}
    for X in (5, 10):
        sx = d.Close.rolling(X).mean().values
        ex = np.full(n, -1)
        for k in range(MAXH, 0, -1):          # first k with close > SMA(X); else MAXH
            j = np.arange(n) + k; okj = j < n
            hitk = np.zeros(n, bool); hitk[okj] = c[j[okj]] > sx[j[okj]]
            ex = np.where(hitk, j, ex)
        j10 = np.arange(n) + MAXH
        ex = np.where(ex >= 0, ex, np.where(j10 < n, j10, -1))
        ret = np.where(ex >= 0, c[np.clip(ex, 0, n - 1)] / c - 1, np.nan)   # gross; hit = gross > 0 (as live/round 4)
        out[X] = (ex, ret)
    return d.index, c, s200, r2, g, out

ROWS = {s: ticker_rows(s) for s in U}

def stats(trades, base):
    g = np.array([x[2] for x in trades]); n = len(g)
    if n == 0: return {"n": 0}
    t = g - COST; w, l = t[g > 0], t[g <= 0]
    k = int((g > 0).sum()); bh = float(np.mean(base[0]) if len(base[0]) else np.nan)
    return {"n": n, "hit": round(k / n, 4), "base_hit": round(bh, 4), "p": float(f"{binom_sf(k, n, bh):.3g}"),
            "net_pct": round(t.mean() * 100, 3), "base_net_pct": round(float(np.mean(base[1]) - COST) * 100, 3),
            "avg_win_pct": round(w.mean() * 100, 2) if len(w) else None, "avg_loss_pct": round(l.mean() * 100, 2) if len(l) else None,
            "pf": round(w.sum() / -l.sum(), 2) if len(l) and l.sum() < 0 else None, "worst_pct": round(t.min() * 100, 1),
            "avg_hold_days": round(float(np.mean([x[3] for x in trades])), 2)}

def run(L, X, gate, start, end, tickers=None):
    trades, bh, bn = [], [], []
    for s in (tickers or U):
        idx, c, s200, r2, g, ex = ROWS[s]
        e, ret = ex[X]
        m = (idx >= start) & (idx <= end)
        ctx = (c > s200) & m & (e >= 0)
        if gate: ctx &= g
        bh.extend((ret[ctx] > 0).tolist()); bn.extend(ret[ctx].tolist())
        ent = np.where(ctx & (r2 < L))[0]; last = -1
        for i in ent:
            if i >= last: trades.append((s, idx[i], ret[i], e[i] - i)); last = e[i]
    return stats(trades, (np.array(bh, float), np.array(bn))), trades

res = {}
END = str(max(ROWS["SPY"][0]).date())
for L in (5, 10, 15):
    for X in (5, 10):
        for gate in (False, True):
            nm = f"RSI2<{L} exit>SMA{X}" + (" gate SPY>SMA200" if gate else "")
            tr, _ = run(L, X, gate, *TRAIN); te, tt = run(L, X, gate, TEST_START, END)
            surv = te["n"] >= 30 and te["p"] < ALPHA and te["net_pct"] > 0 and tr["hit"] > tr["base_hit"]
            res[nm] = {"L": L, "X": X, "gate": gate, "live": (L, X, gate) == (10, 5, False), "train": tr, "test": te, "survives": bool(surv)}
            print(f"{nm:34s} TR n {tr['n']} hit {tr['hit']} vs {tr['base_hit']} net {tr['net_pct']} | TE n {te['n']} hit {te['hit']} vs {te['base_hit']} p {te['p']} net {te['net_pct']} vs {te['base_net_pct']} pf {te['pf']} worst {te['worst_pct']}", flush=True)
best = max(res, key=lambda k: res[k]["train"]["net_pct"])
live = [k for k in res if res[k]["live"]][0]
switch = (best != live and res[best]["survives"] and res[best]["test"]["hit"] > res[live]["test"]["hit"]
          and res[best]["test"]["net_pct"] > res[live]["test"]["net_pct"])
def clustered_t(trades, base_net):
    """Date-clustered t of (trade net - baseline net): trades entered the same day share one market move."""
    df = pd.DataFrame({"d": [t[1] for t in trades], "x": [t[2] - COST - base_net / 100 for t in trades]}).groupby("d").x.mean()
    return round(float(df.mean() / (df.std(ddof=1) / math.sqrt(len(df)))), 2) if len(df) > 2 else None
for nm in res:
    v = res[nm]; te, tt = run(v["L"], v["X"], v["gate"], TEST_START, END)
    v["test"]["clustered_t"] = clustered_t(tt, te["base_net_pct"])
    hx = pd.DataFrame({"d": [t[1] for t in tt], "x": [float(t[2] > 0) - te["base_hit"] for t in tt]}).groupby("d").x.mean()
    v["test"]["clustered_t_hit"] = round(float(hx.mean() / (hx.std(ddof=1) / math.sqrt(len(hx)))), 2); v["test"]["entry_days"] = len({t[1] for t in tt})
# live rule per test year and on the This Week tickers
yr = {str(y): run(10, 5, False, f"{y}-01-01", f"{y}-12-31")[0] for y in range(2023, int(END[:4]) + 1)}
tw = run(10, 5, False, TEST_START, END, [s for s in CFG["tickers"] if s in ROWS])[0]
json.dump({"alpha": ALPHA, "train": TRAIN, "test": [TEST_START, END], "variants": res, "train_best": best, "live": live,
           "switch": bool(switch), "live_by_year": yr, "live_this_week": tw}, open("results_pullback5.json", "w"), indent=1)
print("train best", best, "| live", live, "| switch", switch)
