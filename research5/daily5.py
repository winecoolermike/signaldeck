"""Round 5 daily research (see PREREG5.md). Run from research5/: ../.venv/bin/python daily5.py
Writes results_daily5.json. Real Yahoo data from data/ (fetch5.py). Not financial advice."""
import sys, json, math, glob, os, warnings
import numpy as np, pandas as pd
warnings.filterwarnings("ignore"); sys.path.insert(0, "..")
from signals import CFG, universe_from_config, rsi, atr
from lib5 import score_series, ibs

TRAIN = ("2005-01-01", "2022-12-31")
TEST_START = "2023-01-01"
COST = 0.001                 # 0.05% per side
ALPHA = 0.05 / 206
RNG = np.random.default_rng(5)
U = universe_from_config(CFG)

def load(s): return pd.read_pickle(f"data/{s.replace('^', '')}_1d.pkl")

def feats(d):
    c = d.Close
    f = pd.DataFrame(index=d.index)
    f["c"] = c; f["sma200"] = c.rolling(200).mean(); f["sma5"] = c.rolling(5).mean(); f["sma10"] = c.rolling(10).mean()
    f["rsi2"] = rsi(c, 2); f["ibs"] = ibs(d); f["atr"] = atr(d)
    dn = (c < c.shift()).astype(int); up = (c > c.shift()).astype(int)
    f["dstreak"] = dn.groupby((dn == 0).cumsum()).cumsum(); f["ustreak"] = up.groupby((up == 0).cumsum()).cumsum()
    f["r63"] = c / c.shift(63) - 1; f["r126"] = c / c.shift(126) - 1; f["mom"] = c.shift(21) / c.shift(252) - 1
    f["r5"] = c / c.shift(5) - 1; f["r10"] = c / c.shift(10) - 1
    sc = score_series(d); f["bias"] = sc["bias"].map({"CALL": 1, "PUT": -1, "NEUT": 0})
    for h in (1, 5, 21): f[f"fwd{h}"] = c.shift(-h) / c - 1
    return f

DATA = {s: load(s) for s in U if os.path.exists(f"data/{s.replace('^', '')}_1d.pkl")}
F = {s: feats(d) for s, d in DATA.items()}
idx = sorted(set().union(*[f.index for f in F.values()]))
idx = pd.DatetimeIndex(idx); idx = idx[idx >= "2003-01-01"]
P = {k: pd.DataFrame({s: F[s][k] for s in F}).reindex(idx) for k in F["SPY"].columns}
vix = load("^VIX").Close.reindex(idx).ffill()
spy_up = (P["c"]["SPY"] > P["sma200"]["SPY"])
up200 = P["c"] > P["sma200"]; dn200 = P["c"] < P["sma200"]

# month-end 12-1 momentum rank (live Grade A logic: rank at the last trading day of each month, held to the next)
me = pd.Series(idx, idx).groupby([idx.year, idx.month]).max().values
mr = P["mom"].loc[me].rank(axis=1, ascending=False)
mcount = P["mom"].loc[me].notna().sum(axis=1)
MRANK = mr.reindex(idx).ffill(); MCOUNT = mcount.reindex(idx).ffill()
MPCT = MRANK.div(MCOUNT, axis=0)
pos = pd.Series(np.arange(len(idx)), idx)

def W(x): return x.astype(float)  # bool frame -> 1.0/0.0

def evaluate(sig, H, start, end):
    m = (idx >= start) & (idx <= end)
    S = sig.loc[m]; Fw = P[f"fwd{H}"].loc[m]
    valid = Fw.notna()
    pup = (Fw > 0).where(valid).mean(); pdn = (Fw < 0).where(valid).mean(); mf = Fw.mean()
    st = S.where(valid).stack().dropna(); st = st[st != 0]
    if len(st) == 0: return {"n": 0}
    dates = st.index.get_level_values(0); tks = st.index.get_level_values(1)
    side = st.values.astype(float)
    r = Fw.stack().reindex(st.index).values
    base = np.where(side > 0, pup.reindex(tks).values, pdn.reindex(tks).values)
    bsig = side * mf.reindex(tks).values
    hit = (side * r > 0).astype(float)
    net = side * r - COST
    out = {"n": int(len(st)), "n_call": int((side > 0).sum()), "n_put": int((side < 0).sum()),
           "hit": round(hit.mean(), 4), "base": round(base.mean(), 4), "edge_pts": round((hit.mean() - base.mean()) * 100, 2),
           "avg_signed_gross_pct": round(np.mean(side * r) * 100, 3), "avg_signed_net_pct": round(net.mean() * 100, 3),
           "baseline_signed_pct": round(bsig.mean() * 100, 3), "ret_edge_net_pct": round((net - bsig).mean() * 100, 3)}
    # non-overlapping: per ticker, one call at a time, next call only after H bars
    L = pd.DataFrame({"t": tks, "p": pos.reindex(dates).values, "hit": hit, "base": base, "net": net, "bsig": bsig})
    keep = []
    for t, g in L.groupby("t", sort=False):
        last = -10**9
        for i, p in zip(g.index, g.p.values):
            if p >= last + H: keep.append(i); last = p
    K = L.loc[keep]
    k, mu, var = K.hit.sum(), K.base.sum(), (K.base * (1 - K.base)).sum()
    z = (k - mu) / math.sqrt(var) if var > 0 else 0.0
    out.update({"nonoverlap_n": int(len(K)), "nonoverlap_hit": round(K.hit.mean(), 4), "nonoverlap_base": round(K.base.mean(), 4),
                "nonoverlap_net_pct": round(K.net.mean() * 100, 3), "z": round(z, 2), "p": float(f"{0.5 * math.erfc(z / math.sqrt(2)):.3g}")})
    # date-block bootstrap (blocks of 21 trading days) on excess hit and excess net return
    D = pd.DataFrame({"d": pos.reindex(dates).values, "e": hit - base, "x": net - bsig}).groupby("d").agg(e=("e", "sum"), x=("x", "sum"), n=("e", "size"))
    allp = pos[m].values; T = len(allp)
    e = np.zeros(T); x = np.zeros(T); n = np.zeros(T)
    loc = {p: i for i, p in enumerate(allp)}
    for p, row in D.iterrows(): i = loc[p]; e[i], x[i], n[i] = row.e, row.x, row.n
    B, nb = 21, math.ceil(T / 21)
    st_ = RNG.integers(0, T - B + 1, size=(1000, nb))
    ii = (st_[:, :, None] + np.arange(B)).reshape(1000, -1)
    se, sx, sn = e[ii].sum(1), x[ii].sum(1), n[ii].sum(1)
    sn[sn == 0] = 1
    out["boot_p_hit"] = round(float(((se / sn) <= 0).mean()), 4)
    out["boot_p_ret"] = round(float(((sx / sn) <= 0).mean()), 4)
    return out

def by_year(sig, H):
    return {str(y): evaluate(sig, H, f"{y}-01-01", f"{y}-12-31") for y in range(2023, idx[-1].year + 1)}

def mr_both(L): return W(up200 & (P["rsi2"] < L)) - W(dn200 & (P["rsi2"] > 100 - L))
def mr_long(L): return W(up200 & (P["rsi2"] < L))
V = {}  # name -> (family, H, sig, params)
V["D0 current score"] = ("D0", 5, P["bias"], {})
V["D0x current score inverted"] = ("D0x", 5, -P["bias"], {})
for L in (5, 10, 15):
    V[f"D1 MR both L{L}"] = ("D1", 5, mr_both(L), {"L": L})
    V[f"D2 MR long L{L}"] = ("D2", 5, mr_long(L), {"L": L})
for x in (0.1, 0.2):
    V[f"D3 IBS x{x}"] = ("D3", 1, W(up200 & (P["ibs"] < x)) - W(dn200 & (P["ibs"] > 1 - x)), {"x": x})
for k in (3, 4):
    V[f"D4 streak k{k}"] = ("D4", 5, W(up200 & (P["dstreak"] >= k)) - W(dn200 & (P["ustreak"] >= k)), {"k": k})
stretch = (P["c"] - P["sma5"]) / P["atr"]
for z in (0.5, 1.0, 1.5):
    V[f"D5 stretch z{z}"] = ("D5", 5, W(up200 & (stretch < -z)) - W(dn200 & (stretch > z)), {"z": z})
for nm, col in (("63d", "r63"), ("126d", "r126"), ("12-1", "mom")):
    V[f"D6 TSMOM {nm}"] = ("D6", 21, np.sign(P[col]), {"lookback": nm})
for q in (0.1, 0.2):
    V[f"D7 XS momentum q{q}"] = ("D7", 21, W(MPCT <= q) - W(MPCT > 1 - q), {"q": q})
for k in (5, 10):
    rk = P[f"r{k}"].rank(axis=1, pct=True)
    V[f"D8 XS reversal k{k}"] = ("D8", 5, W(rk <= 0.1) - W(rk > 0.9), {"k": k})

res = {}
def run(name):
    fam, H, sig, prm = V[name]
    tr = evaluate(sig, H, *TRAIN); te = evaluate(sig, H, TEST_START, str(idx[-1].date()))
    res[name] = {"family": fam, "H": H, "params": prm, "train": tr, "test": te}
    print(f"{name:28s} TRAIN hit {tr.get('hit')} base {tr.get('base')} z {tr.get('z')} | TEST n {te.get('n')} no {te.get('nonoverlap_n')} hit {te.get('hit')} base {te.get('base')} z {te.get('z')} netx {te.get('ret_edge_net_pct')}", flush=True)
for nm in list(V): run(nm)

def pick(fam):
    c = [n for n, r in res.items() if r["family"] == fam]
    ok = [n for n in c if res[n]["train"].get("ret_edge_net_pct", -1) > 0]
    return max(ok or c, key=lambda n: res[n]["train"].get("z", -99))
L2 = res[pick("D2")]["params"]["L"]
base2 = mr_long(L2)
gates = {"SPY>SMA200": spy_up, "VIX>20": vix > 20, "VIX>252d median": vix > vix.rolling(252).median(),
         "SPY>SMA200 & VIX>20": spy_up & (vix > 20)}
for g, gm in gates.items():
    V[f"D9 MR long L{L2} gate {g}"] = ("D9", 5, base2.mul(W(gm), axis=0), {"L": L2, "gate": g}); run(f"D9 MR long L{L2} gate {g}")
for nm, msk in (("top10", MRANK <= 10), ("top20%", MPCT <= 0.2)):
    V[f"D10 MR long L{L2} & mom {nm}"] = ("D10", 5, base2 * W(msk), {"L": L2, "mom": nm}); run(f"D10 MR long L{L2} & mom {nm}")

def survives(r):
    t, tr = r["test"], r["train"]
    return bool(t.get("nonoverlap_n", 0) >= 100 and t.get("p", 1) < ALPHA and t.get("boot_p_hit", 1) < 0.05
                and t["hit"] > t["base"] and t["ret_edge_net_pct"] > 0 and tr.get("hit", 0) > tr.get("base", 1))
fams = sorted({r["family"] for r in res.values()}, key=lambda f: (len(f), f))
selected = {f: pick(f) for f in fams}
for n, r in res.items():
    r["survives"] = survives(r); r["train_selected"] = selected[r["family"]] == n
surv_sel = [n for n in selected.values() if res[n]["survives"]]
winner = max(surv_sel, key=lambda n: res[n]["train"]["z"]) if surv_sel else None
yearly = {n: by_year(V[n][2], V[n][0] and V[n][1]) for n in set(selected.values())}
tw = CFG["tickers"]
sub = {}
for n in set(selected.values()):
    s = V[n][2].copy(); s.loc[:, [c for c in s.columns if c not in tw]] = 0
    sub[n] = evaluate(s, V[n][1], TEST_START, str(idx[-1].date()))
out = {"alpha": ALPHA, "train": TRAIN, "test": [TEST_START, str(idx[-1].date())], "tickers": len(F),
       "variants": res, "selected": selected, "winner": winner, "test_by_year": yearly, "this_week_subset_test": sub}
json.dump(out, open("results_daily5.json", "w"), indent=1)
print("selected", selected); print("winner", winner)
