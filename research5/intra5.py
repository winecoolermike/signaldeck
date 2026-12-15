"""Round 5 intraday research (PREREG5.md): fixed rules, no tuning; 23 tickers; regular-session Yahoo bars.
Run from research5/: ../.venv/bin/python intra5.py  -> results_intra5.json"""
import sys, json, math, os, warnings
import numpy as np, pandas as pd
warnings.filterwarnings("ignore"); sys.path.insert(0, "..")
from signals import CFG, rsi, ema
from lib5 import score_series

TICKERS = list(dict.fromkeys(CFG["tickers"] + CFG["comparison_tickers"]))
TF = {"60m": 7, "30m": 4, "15m": 4, "5m": 6, "1m": 15}
COST = 0.0016; ALPHA = 0.05 / 206; RNG = np.random.default_rng(5)

def feats(d, H, same_session):
    d = d[d.index.time >= pd.Timestamp("09:30").time()]
    c = d.Close; sess = pd.Series(d.index.date, d.index)
    f = pd.DataFrame(index=d.index); f["sess"] = sess
    sc = score_series(d); f["score"] = sc["bias"].map({"CALL": 1, "PUT": -1, "NEUT": 0})
    r2 = rsi(c, 2); s200 = c.rolling(200).mean()
    f["mr_f"] = np.where((c > s200) & (r2 < 10), 1, np.where((c < s200) & (r2 > 90), -1, 0))
    f["mr"] = np.where(r2 < 10, 1, np.where(r2 > 90, -1, 0))
    tp = (d.High + d.Low + d.Close) / 3; v = d.Volume.where(d.Volume > 0, 1e-9)
    vw = (tp * v).groupby(sess).cumsum() / v.groupby(sess).cumsum()
    f["vwap"] = np.sign(c - vw)
    f["ema"] = np.where(ema(c, 9) > ema(c, 21), 1, -1)
    f["rev"] = -np.sign(c / c.shift(H) - 1)
    fw = c.shift(-H) / c - 1
    if same_session: fw = fw.where(sess.shift(-H) == sess)
    f["fwd"] = fw
    return f

RULES = {"I0 current score": ("score", 1), "I0x score inverted": ("score", -1), "I1 MR with SMA200 filter": ("mr_f", 1),
         "I2 MR no filter": ("mr", 1), "I3 VWAP side": ("vwap", 1), "I4 VWAP fade": ("vwap", -1),
         "I5 EMA9 vs EMA21": ("ema", 1), "I6 short-term reversal": ("rev", 1)}

def evaluate(rows, H):
    """rows: long frame (t, sess, k = bar position within ticker, side, fwd). Baseline per ticker in this period."""
    v = rows.dropna(subset=["fwd", "side"])
    pup = v.groupby("t").fwd.apply(lambda x: (x > 0).mean()); pdn = v.groupby("t").fwd.apply(lambda x: (x < 0).mean())
    mf = v.groupby("t").fwd.mean()
    s = v[v.side != 0].copy()
    if len(s) == 0: return {"n": 0}
    s["base"] = np.where(s.side > 0, s.t.map(pup), s.t.map(pdn)); s["hit"] = (s.side * s.fwd > 0).astype(float)
    s["net"] = s.side * s.fwd - COST; s["bsig"] = s.side * s.t.map(mf)
    out = {"n": len(s), "n_call": int((s.side > 0).sum()), "n_put": int((s.side < 0).sum()), "hit": round(s.hit.mean(), 4),
           "base": round(s.base.mean(), 4), "edge_pts": round((s.hit.mean() - s.base.mean()) * 100, 2),
           "avg_signed_gross_pct": round((s.side * s.fwd).mean() * 100, 4), "avg_signed_net_pct": round(s.net.mean() * 100, 4),
           "baseline_signed_pct": round(s.bsig.mean() * 100, 4), "ret_edge_net_pct": round((s.net - s.bsig).mean() * 100, 4)}
    keep = []
    for t, g in s.groupby("t", sort=False):
        last = -10**9
        for i, k in zip(g.index, g.k.values):
            if k >= last + H: keep.append(i); last = k
    K = s.loc[keep]; kk, mu, var = K.hit.sum(), K.base.sum(), (K.base * (1 - K.base)).sum()
    z = (kk - mu) / math.sqrt(var) if var > 0 else 0.0
    out.update({"nonoverlap_n": len(K), "nonoverlap_hit": round(K.hit.mean(), 4), "nonoverlap_base": round(K.base.mean(), 4),
                "z": round(z, 2), "p": float(f"{0.5 * math.erfc(z / math.sqrt(2)):.3g}")})
    D = s.assign(e=s.hit - s.base).groupby("sess").agg(e=("e", "sum"), n=("e", "size"))
    sessions = sorted(v.sess.unique()); D = D.reindex(sessions).fillna(0)
    ii = RNG.integers(0, len(D), size=(1000, len(D)))
    se, sn = D.e.values[ii].sum(1), D.n.values[ii].sum(1); sn[sn == 0] = 1
    out["boot_p_hit"] = round(float(((se / sn) <= 0).mean()), 4); out["sessions"] = len(sessions)
    return out

res = {}
for tf, H in TF.items():
    allrows = []
    for t in TICKERS:
        p = f"data/{t}_{tf}.pkl"
        if not os.path.exists(p): continue
        f = feats(pd.read_pickle(p), H, tf != "60m"); f["t"] = t; f["k"] = np.arange(len(f)); allrows.append(f)
    A = pd.concat(allrows, ignore_index=True)
    sess = sorted(A.sess.unique())
    if tf == "60m":
        cut = pd.Timestamp("2025-07-01").date()
    else:
        cut = sess[len(sess) // 2]
    tr_m, te_m = A.sess < cut, A.sess >= cut
    # warm-up: drop each ticker's first 200 bars (SMA200 / EMA warm-up)
    warm = A.k >= 200
    res[tf] = {"H": H, "split": str(cut), "sessions_train": int(len([s for s in sess if s < cut])), "sessions_test": int(len([s for s in sess if s >= cut])), "rules": {}}
    for nm, (col, sgn) in RULES.items():
        rows = A[["t", "sess", "k", "fwd"]].assign(side=A[col] * sgn)
        tr = evaluate(rows[tr_m & warm], H); te = evaluate(rows[te_m & warm], H)
        sv = bool(te.get("nonoverlap_n", 0) >= 100 and te.get("p", 1) < ALPHA and te.get("boot_p_hit", 1) < 0.05 and te["hit"] > te["base"]
                  and te["ret_edge_net_pct"] > 0 and tr.get("hit", 0) > tr.get("base", 1))
        res[tf]["rules"][nm] = {"train": tr, "test": te, "survives": sv}
        print(f"{tf:4s} {nm:26s} TR hit {tr.get('hit')} vs {tr.get('base')} | TE n {te.get('n')} no {te.get('nonoverlap_n')} hit {te.get('hit')} vs {te.get('base')} z {te.get('z')} bootp {te.get('boot_p_hit')} net {te.get('avg_signed_net_pct')} surv {sv}", flush=True)
json.dump({"alpha": ALPHA, "cost_round_trip": COST, "tickers": TICKERS, "timeframes": res}, open("results_intra5.json", "w"), indent=1)
