"""Writes REPORT5.md from ../site/method.json (numbers copied by script, none typed). Run after make_method.py."""
import json
M = json.load(open("../site/method.json"))
pc = lambda x: "—" if x is None else f"{x*100:.1f}%"
c = M["card_main"]; d0 = next(x for x in M["daily"] if x["family"] == "D0"); tw = M["pullback_live_this_week"]
sel = [x for x in M["daily"] if x["selected"] and x["family"] not in ("D0", "D0x")]
best = max(sel, key=lambda x: x["test"]["z"])
yrs = "; ".join(f"{y}: {pc(v['hit'])} vs {pc(v['base_hit'])}, {v['net_pct']:+.2f}%/trade (n={v['n']})" for y, v in M["pullback_live_by_year"].items())
txt = f"""# SignalDeck research — round 5: rework of the CALL/PUT method

Pre-registration: PREREG5.md (written before any round-5 result). Code: fetch5.py, repro_current.py, daily5.py,
pullback5.py, intra5.py, make_method.py, make_report5.py. Full tables: tables5.md. Site copy: site/method.json -> method.html.

## Bottom line
1. Reproduced the site's stat exactly: {pc(M['repro']['hit_rate'])} right vs {pc(M['repro']['chance'])} chance (n = {M['repro']['n']}).
2. Old score on the full test set ({' to '.join(M['data']['daily_test'])}, {M['data']['daily_tickers']} tickers): {pc(d0['test']['hit'])} vs {pc(d0['test']['base'])} chance at 5 days
   (non-overlapping n = {d0['test']['nonoverlap_n']}, z = {d0['test']['z']}). Trend-following at a 5-day horizon is slightly worse than chance.
3. No daily fixed-horizon CALL/PUT rule survived ({len(M['daily'])} variants). Best train-chosen on test: {best['name']}, {pc(best['test']['hit'])} vs {pc(best['test']['base'])},
   p = {best['test']['p']} (bar: p < {M['alpha']:.5f}). Mean-reversion families pointed the right way in train and test; momentum families did worse than chance.
4. Pullback setup (live rule {c['rule']}) still works: {pc(c['hit'])} vs {pc(c['base_hit'])} same-exit baseline, n = {c['n']}, net {c['net_pct']:+.3f}%/trade vs {c['base_net_pct']:+.3f}%,
   PF {c['pf']}, worst {c['worst_pct']}%. Day-clustered t: hit {c['clustered_t_hit']}, net {c['clustered_t']} (moderate, not overwhelming). By year: {yrs}.
   This Week 7 alone: {pc(tw['hit'])} vs {pc(tw['base_hit'])} (n = {tw['n']}) - no edge. Baseline = every uptrend close entered independently
   with the same exit (stricter than rounds 2-4, which used sequential random entries).
5. Pullback variants: train-best = {M['pullback_train_best']}; pre-declared switch rule -> switch = {M['pullback_switch']}. Live rule kept.
6. Intraday: {M['intraday_rules']} rules, {len(M['intraday_survivors'])} survivors, {M['intraday_net_positive']} net-positive after {M['cost_intraday_round_trip_pct']:.2f}% round trip.

## What changed on the site
* Main row: CALL only when the Pullback setup fires, with its test hit rate vs baseline. Otherwise "No call, trend X, no edge".
* 60m/30m/15m/5m/1m rows: trend word only, tagged "no edge"; confidence % removed everywhere.
* Total: trend Up/Down/Mixed with rows up/down (description, not a call). Daily score renamed trend score with trend words.
* New method.html (Method & track record) with every variant's test stats, negative results included, and a rolling
  12-month live track record of the setup computed on each build (data.json track_record).
"""
open("REPORT5.md", "w").write(txt)
