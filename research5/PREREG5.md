# Round 5 pre-registration: rework the CALL/PUT signal method

Written Dec 14 2026 (PT) **before** any round-5 result was computed. Only the reproduction of the site's
current stat (step 1, results_repro.json) had been run.

Why: the live daily 4-vote score was right 47.2% of the time over 5 days vs 50.75% by chance (n = 1,238,
reproduced exactly by repro_current.py). Goal: find a signal that beats a fair baseline on data it was not tuned on,
or say honestly that none does.

## Data
Yahoo Finance via yfinance (fetch5.py). Daily: max history, split+dividend adjusted, 118-ticker scan universe
(config.json) + ^VIX. Intraday (regular session, unadjusted): the 23 original tickers; 60m ~730 days,
30m/15m/5m ~60 days, 1m ~28 days.

## Split (tuning on TRAIN only)
* Daily: TRAIN 2005-01-01 .. 2022-12-31, TEST 2023-01-01 .. data end. 
* 60m: TRAIN < 2025-07-01, TEST >= 2025-07-01.
* 30m/15m/5m/1m: first half of the available sessions TRAIN, second half TEST.

## What a signal is and how it is scored
Each candidate gives CALL (+1), PUT (-1) or nothing (0) per ticker per bar, using data up to that bar's close.
Outcome at horizon H: sign of close[t+H]/close[t] - 1. Hit = sign matches the call.
* **Baseline ("chance, same CALL/PUT mix")**: for each call, the share of all bars of that ticker in the same
  period that moved in the called direction (CALL -> up share, PUT -> down share), averaged over calls.
  This is the site's existing definition.
* Reported (TEST): calls (CALL / PUT), hit rate vs baseline, avg signed forward return gross and net of costs,
  avg signed return of the baseline, **non-overlapping n** (per ticker, one call at a time, next call only after H bars)
  with its hit rate and a one-sided Poisson-binomial z-test vs the baseline, and a date-block bootstrap
  (blocks of 21 trading days daily / 1 session intraday, 1,000 resamples) on the per-date mean excess hit.
* Costs: daily 0.05% per side (0.10% round trip); intraday 0.16% round trip (round 3 level). Option pricing ignored.

## Daily candidates (grids fixed now; H in trading days)
| Family | Rule | Grid | H |
|---|---|---|---|
| D0 | current 4-vote score (reference, no tuning) | - | 5 |
| D0x | current score inverted (fade) | - | 5 |
| D1 | MR both sides: CALL close>SMA200 & RSI2<L; PUT close<SMA200 & RSI2>100-L | L 5/10/15 | 5 |
| D2 | MR long only: CALL close>SMA200 & RSI2<L | L 5/10/15 | 5 |
| D3 | IBS: CALL IBS<x & close>SMA200; PUT IBS>1-x & close<SMA200 | x 0.1/0.2 | 1 |
| D4 | streak: CALL k down closes & close>SMA200; PUT k up closes & close<SMA200 | k 3/4 | 5 |
| D5 | stretch: CALL (close-SMA5)/ATR14 < -z & close>SMA200; PUT > +z & close<SMA200 | z 0.5/1.0/1.5 | 5 |
| D6 | time-series momentum: CALL if trailing return > 0 else PUT | 63 / 126 / 12-1 (t-252..t-21) | 21 |
| D7 | cross-sectional 12-1 momentum (month-end rank): CALL top q, PUT bottom q | q 10%/20% | 21 |
| D8 | cross-sectional short-term reversal: CALL bottom 10% by k-day return, PUT top 10% | k 5/10 | 5 |
| D9 | regime gate on D2 (train-chosen L): only when SPY>SMA200 / VIX>20 / VIX > its 252d median / SPY>SMA200 & VIX>20 | 4 | 5 |
| D10 | D2 (train-chosen L) & 12-1 momentum rank top 10 / top 20% | 2 | 5 |
28 daily variants.

Selection inside each family: highest TRAIN non-overlapping z (excess hit) among variants whose TRAIN avg net signed
return beats the baseline's; if none qualifies, highest TRAIN z. TEST results of **every** variant are reported.

## Pullback rule variants (trade-based, exit-driven; baseline = random uptrend entries with the same exit)
RSI2 < L (5/10/15) x exit first close > SMA5 / > SMA10 (max 10 days) x gate none / SPY>SMA200 = 12 variants.
Live rule = L10, SMA5, no gate. Switch only if the TRAIN-best variant is not the live rule, survives, and beats the
live rule on TEST in both hit rate and net/trade.

## Intraday candidates (each of 60m, 30m, 15m, 5m, 1m)
I0 current score (reference), I0x inverted, I1 MR both sides with SMA200 filter (L=10), I2 MR both sides no filter (RSI2<10 / >90),
I3 above session VWAP -> CALL / below -> PUT, I4 VWAP fade (inverse of I3), I5 EMA9 vs EMA21, I6 short-term reversal
(sign of minus the last H-bar return). H: 60m 7 bars (next session same time, may cross overnight), 30m 4, 15m 4,
5m 6, 1m 15 (these four: window must end in the same session). 8 x 5 = 40 variants. No tuning (fixed parameters).

## Multiple testing and survival
Round 5 variants: 28 + 12 + 40 = 80. Cumulative with rounds 1-4 (126): 206. Bonferroni alpha = 0.05/206 = **0.00024**.
A signal **survives** only if, on TEST: non-overlapping n >= 100; non-overlapping z-test p < 0.00024;
bootstrap p < 0.05; hit > baseline; avg net signed return > baseline signed return; and TRAIN hit > TRAIN baseline.

## What goes on the site (decided now)
* A timeframe row shows a CALL/PUT call only from a surviving signal. Its "confidence" is replaced by that signal's
  TEST hit rate (and baseline). Rows with no survivor show the trend state labelled "trend only / no edge found".
* If several daily signals survive, the site uses the one with the highest **TRAIN** z among survivors
  (the test set is not used to choose).
* Every number on the site comes from results_round5.json.
