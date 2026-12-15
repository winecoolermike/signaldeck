# SignalDeck research — round 5: rework of the CALL/PUT method

Pre-registration: PREREG5.md (written before any round-5 result). Code: fetch5.py, repro_current.py, daily5.py,
pullback5.py, intra5.py, make_method.py, make_report5.py. Full tables: tables5.md. Site copy: site/method.json -> method.html.

## Bottom line
1. Reproduced the site's stat exactly: 47.2% right vs 50.7% chance (n = 1238).
2. Old score on the full test set (2023-01-01 to 2026-12-14, 118 tickers): 51.2% vs 52.1% chance at 5 days
   (non-overlapping n = 21035, z = -1.98). Trend-following at a 5-day horizon is slightly worse than chance.
3. No daily fixed-horizon CALL/PUT rule survived (28 variants). Best train-chosen on test: D5 stretch z1.0, 53.8% vs 52.7%,
   p = 0.00957 (bar: p < 0.00024). Mean-reversion families pointed the right way in train and test; momentum families did worse than chance.
4. Pullback setup (live rule RSI2<10 exit>SMA5) still works: 68.6% vs 63.8% same-exit baseline, n = 3466, net +0.436%/trade vs +0.119%,
   PF 1.47, worst -32.9%. Day-clustered t: hit 2.78, net 1.92 (moderate, not overwhelming). By year: 2023: 67.4% vs 63.4%, +0.28%/trade (n=760); 2024: 68.3% vs 64.7%, +0.47%/trade (n=1068); 2025: 71.5% vs 64.8%, +0.53%/trade (n=821); 2026: 67.4% vs 62.0%, +0.48%/trade (n=852).
   This Week 7 alone: 58.1% vs 62.6% (n = 117) - no edge. Baseline = every uptrend close entered independently
   with the same exit (stricter than rounds 2-4, which used sequential random entries).
5. Pullback variants: train-best = RSI2<5 exit>SMA10 gate SPY>SMA200; pre-declared switch rule -> switch = False. Live rule kept.
6. Intraday: 40 rules, 0 survivors, 0 net-positive after 0.16% round trip.

## What changed on the site
* Main row: CALL only when the Pullback setup fires, with its test hit rate vs baseline. Otherwise "No call, trend X, no edge".
* 60m/30m/15m/5m/1m rows: trend word only, tagged "no edge"; confidence % removed everywhere.
* Total: trend Up/Down/Mixed with rows up/down (description, not a call). Daily score renamed trend score with trend words.
* New method.html (Method & track record) with every variant's test stats, negative results included, and a rolling
  12-month live track record of the setup computed on each build (data.json track_record).
