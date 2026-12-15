"""Round 5 shared helpers: vectorised indicators (same formulas as signals.py) and evaluation stats."""
import sys, math
import numpy as np, pandas as pd
sys.path.insert(0, "..")
from signals import ema, rsi, macd_hist, atr, CFG

def score_series(d):
    """Vectorised version of signals.frame_signal (4-vote score) over full history."""
    c = d.Close; w = CFG["indicator_weights"]; n = np.arange(1, len(c) + 1)
    votes = {}
    votes["ema_cross"] = pd.Series(np.where(ema(c, 20) > ema(c, 50), 1, -1), c.index).where(n >= 50)
    s200 = c.rolling(200).mean()
    votes["sma200"] = pd.Series(np.where(c > s200, 1, -1), c.index).where(n >= 200)
    r = rsi(c)
    votes["rsi"] = pd.Series(np.where(r > 55, 1, np.where(r < 45, -1, 0)), c.index).where((n >= 30) & r.notna())
    h = macd_hist(c)
    votes["macd"] = pd.Series(np.sign(h), c.index).where(n >= 35)
    num = sum(w[k] * votes[k].fillna(0) for k in votes)
    den = sum(w[k] * votes[k].notna() for k in votes)
    s = (num / den.replace(0, np.nan))
    th = CFG["bias_threshold"]
    bias = pd.Series(np.where(s >= th, "CALL", np.where(s <= -th, "PUT", "NEUT")), c.index).where(s.notna())
    return pd.DataFrame({"score": s, "bias": bias})

def rsi2(c): return rsi(c, 2)

def ibs(d): return ((d.Close - d.Low) / (d.High - d.Low).replace(0, np.nan))

def _logpmf(i, n, p):
    return math.lgamma(n + 1) - math.lgamma(i + 1) - math.lgamma(n - i + 1) + i * math.log(p) + (n - i) * math.log(1 - p)

def binom_sf(k, n, p):
    """One-sided P(X >= k), X ~ Bin(n, p) (normal approx for big n)."""
    if n == 0: return None
    p = min(max(p, 1e-9), 1 - 1e-9)
    if n > 3000:
        z = (k - 0.5 - n * p) / math.sqrt(n * p * (1 - p))
        return 0.5 * math.erfc(z / math.sqrt(2))
    return min(1.0, sum(math.exp(_logpmf(i, n, p)) for i in range(k, n + 1)))
