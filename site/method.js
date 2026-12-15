// Renders method.json (round-5 research output) and data.json's live track record. Nothing is computed or invented here
// except formatting and counting rows.
const D = "—";
const pc = (x, d = 1) => x == null ? D : (x * 100).toFixed(d) + "%";
const sg = (x, d = 2) => x == null ? D : (x >= 0 ? "+" : "") + Number(x).toFixed(d) + "%";
const n0 = x => x == null ? D : Number(x).toLocaleString();
const pv = p => p == null ? D : p < 0.001 ? Number(p).toExponential(1) : Number(p).toFixed(3);
const $ = id => document.getElementById(id);
const getJSON = u => fetch(u, { cache: "no-store" }).then(r => { if (!r.ok) throw new Error(u + " " + r.status); return r.json(); });
const NICE = { D0: "Old 4-vote trend score (what the cards used to call CALL/PUT)", D0x: "Old score, inverted (fade it)",
  D1: "Mean reversion both sides (RSI(2) extreme, with SMA200 trend)", D2: "Mean reversion long only (RSI(2) low in uptrend)",
  D3: "IBS (close near day's low/high) in trend, 1-day", D4: "Streak of 3–4 down/up closes in trend", D5: "Stretch below/above SMA5 in ATRs, in trend",
  D6: "Time-series momentum (own past return), 21-day", D7: "Cross-sectional 12-1 momentum, 21-day", D8: "Short-term reversal across stocks",
  D9: "Mean reversion long + market regime gate (SPY/VIX)", D10: "Mean reversion long + momentum leaders" };

Promise.all([getJSON("method.json"), getJSON("data.json").catch(() => null)]).then(([M, d]) => {
  $("meta").textContent = "Research run " + new Date(M.generated_at).toLocaleString("en-US", { timeZone: "America/Los_Angeles", month: "short", day: "numeric", year: "numeric" }) + " (PT)";
  $("src").textContent = M.data.source;
  const c = M.card_main, d0 = M.daily.find(x => x.family === "D0"), live = M.pullback.find(x => x.live), tw = M.pullback_live_this_week;
  const sel = M.daily.filter(x => x.selected && x.family !== "D0" && x.family !== "D0x");
  const best = sel.slice().sort((a, b) => b.test.z - a.test.z)[0];
  const intraN = M.intraday_rules;
  $("bottom").innerHTML = `
  <p><b>Bottom line, in plain words.</b></p>
  <ol>
   <li><b>The old CALL/PUT calls were a coin flip or worse.</b> We reproduced the site's own figure exactly (${pc(M.repro.hit_rate)} right vs ${pc(M.repro.chance)} by chance, n = ${n0(M.repro.n)}). Over the full test period on all ${M.data.daily_tickers} stocks/ETFs (${M.data.daily_test.join(" → ")}) the same score was right ${pc(d0.test.hit)} vs ${pc(d0.test.base)} chance over 5 days (${n0(d0.test.nonoverlap_n)} non-overlapping calls). Following the short-term trend loses a little, because over days large stocks tend to snap back.</li>
   <li><b>No new daily CALL/PUT rule cleared the bar.</b> ${M.daily.length} variants in ${new Set(M.daily.map(x => x.family)).size} families were tested (mean reversion, IBS, streaks, stretch, time-series and cross-sectional momentum, short-term reversal, SPY/VIX regime gates, combinations), each tuned on 2005–22 only. Mean-reversion rules pointed the right way in both periods, but the best train-chosen one on the test set (${best.name}: ${pc(best.test.hit)} vs ${pc(best.test.base)}, p = ${pv(best.test.p)}) is far from the strict multiple-testing bar (p &lt; ${pv(M.alpha)}). Momentum rules did worse than chance. So the cards no longer show a CALL/PUT on any timeframe from these rules.</li>
   <li><b>The one rule that works is the Pullback setup</b> (close above SMA200 and RSI(2) &lt; 10, exit at the first close above SMA5 or after 10 days). Test set: right ${pc(c.hit)} vs ${pc(c.base_hit)} for random uptrend entries with the same exit, ${n0(c.n)} trades, ${sg(c.net_pct, 2)} per trade after costs vs ${sg(c.base_net_pct, 2)}. It beat the baseline in every test year. Honest caveat: trades on the same day move together; grouped by day the evidence is moderate (t = ${c.clustered_t_hit} for the hit rate, ${c.clustered_t} for the return), losses run bigger than wins (avg ${sg(c.avg_win_pct)} / ${sg(c.avg_loss_pct)}) and the worst trade was ${sg(c.worst_pct, 1)}. On your 7 This Week tickers alone it had <b>no</b> edge (${pc(tw.hit)} vs ${pc(tw.base_hit)}, n = ${tw.n}). This is now the daily row's only CALL, and its "confidence" is this tested hit rate.</li>
   <li><b>Intraday: nothing.</b> ${intraN} intraday rules (the old score, mean reversion, VWAP side and fade, EMA9 vs EMA21, short-term reversal) on 60m/30m/15m/5m/1m: ${M.intraday_survivors.length} survived and ${M.intraday_net_positive} made money after ${M.cost_intraday_round_trip_pct.toFixed(2)}% round-trip costs. Those rows now say <b>trend only · no edge</b>.</li>
   <li><b>Pullback tweaks:</b> 12 versions tested (RSI(2) 5/10/15 × exit SMA5/SMA10 × SPY gate). All beat their baseline; the pre-declared switch rule (train-best version must also beat the live rule on the test set in both hit rate and net) said ${M.pullback_switch ? "switch" : "<b>keep the live rule</b>"} (train-best: ${M.pullback_train_best}). Exit-above-SMA10 versions looked better on the test set too; that is a candidate for a future pre-registered test, not adopted now.</li>
  </ol>`;
  const T = d && d.track_record;
  $("track").innerHTML = T ? `<p class="muted">The frozen setup rule replayed on the last 12 months of real bars (${T.window.join(" → ")}), all ${d.scanner.rows.length} scan tickers, completed trades only, recomputed on every build. Baseline = every uptrend close in the same window entered with the same exit.</p>
   <div class="tablewrap"><table class="bt-t"><tr><th></th><th>Trades</th><th>Right</th><th>Net / trade</th><th>Avg win / loss</th></tr>
   <tr><td>All setups</td><td>${n0(T.all.n)}</td><td>${pc(T.all.hit)}</td><td>${sg(T.all.exp_net_pct)}</td><td>${sg(T.all.avg_win_net_pct)} / ${sg(T.all.avg_loss_net_pct)}</td></tr>
   <tr><td>Grade A</td><td>${n0(T.grade_a.n)}</td><td>${pc(T.grade_a.hit)}</td><td>${sg(T.grade_a.exp_net_pct)}</td><td>${sg(T.grade_a.avg_win_net_pct)} / ${sg(T.grade_a.avg_loss_net_pct)}</td></tr>
   <tr><td>This Week tickers</td><td>${n0(T.this_week.n)}${T.this_week.few ? ' <span class="few">too few to trust</span>' : ""}</td><td>${pc(T.this_week.hit)}</td><td>${sg(T.this_week.exp_net_pct)}</td><td>${sg(T.this_week.avg_win_net_pct)} / ${sg(T.this_week.avg_loss_net_pct)}</td></tr>
   <tr><td>Baseline (random, same exit)</td><td>${n0(T.baseline_same_exit.n)}</td><td>${pc(T.baseline_same_exit.hit)}</td><td>${sg(T.baseline_same_exit.exp_net_pct)}</td><td>${D}</td></tr></table></div>
   <p class="muted">Costs 0.05% per side. Overlaps the research test period, so it is a running check, not new out-of-sample evidence.</p>` : '<p class="muted">No track record in this data.json build.</p>';
  const Y = M.pullback_live_by_year;
  $("pull-years").innerHTML = `<p class="muted">Live rule by test year (right vs baseline, net/trade): ${Object.entries(Y).map(([y, v]) => `<b>${y}</b> ${pc(v.hit)} vs ${pc(v.base_hit)}, ${sg(v.net_pct)} (n=${v.n})`).join(" · ")}</p>`;
  $("pull").innerHTML = "<tr><th>Version</th><th>Train trades · right vs base</th><th>Test trades</th><th>Test right vs base</th><th>p</th><th>Net/trade vs base</th><th>PF</th><th>Worst</th><th>Day-grouped t (hit / net)</th></tr>" +
    M.pullback.map(x => `<tr${x.live ? ' class="main"' : ""}><td>${x.name}${x.live ? " <b>(live)</b>" : ""}${x.name === M.pullback_train_best ? " (train-best)" : ""}</td><td>${n0(x.train.n)} · ${pc(x.train.hit)} vs ${pc(x.train.base_hit)}</td><td>${n0(x.test.n)}</td><td>${pc(x.test.hit)} vs ${pc(x.test.base_hit)}</td><td>${pv(x.test.p)}</td><td>${sg(x.test.net_pct)} vs ${sg(x.test.base_net_pct)}</td><td>${x.test.pf ?? D}</td><td>${sg(x.test.worst_pct, 1)}</td><td>${x.test.clustered_t_hit} / ${x.test.clustered_t}</td></tr>`).join("");
  $("pull-note").textContent = "Win = gross return > 0. p = one-sided binomial vs the same-exit baseline (treats trades as independent, so it overstates the evidence; the day-grouped t is the more honest number).";
  $("daily-note").innerHTML = `Test ${M.data.daily_test.join(" → ")}, tuned on ${M.data.daily_train.join(" → ")}. "Chance" = the ticker's own share of up (for CALL) or down (for PUT) moves over the same period, i.e. guessing with the same CALL/PUT mix. To survive a rule needed, on the test set: ≥ 100 non-overlapping calls, p &lt; ${pv(M.alpha)} (0.05 / ${M.tests_cumulative} tests across all research rounds), date-block bootstrap p &lt; 0.05, better net return than the baseline after ${M.cost_daily_round_trip_pct}% costs, and train hit above train chance. ✓ = the family's train-chosen variant.`;
  $("daily").innerHTML = "<tr><th>Rule</th><th>H</th><th>Train right vs chance</th><th>Test calls (CALL/PUT)</th><th>Test right vs chance</th><th>Non-overlap n</th><th>z</th><th>p</th><th>Net signed return vs chance</th><th>Survives</th></tr>" +
    M.daily.map(x => `<tr><td>${x.selected ? "✓ " : ""}${x.name}<div class="muted">${NICE[x.family] || ""}</div></td><td>${x.H}d</td><td>${pc(x.train.hit)} vs ${pc(x.train.base)}</td><td>${n0(x.test.n)} (${n0(x.test.n_call)}/${n0(x.test.n_put)})</td><td>${pc(x.test.hit)} vs ${pc(x.test.base)}</td><td>${n0(x.test.nonoverlap_n)}</td><td>${x.test.z}</td><td>${pv(x.test.p)}</td><td>${sg(x.test.avg_signed_net_pct, 3)} vs ${sg(x.test.baseline_signed_pct, 3)}</td><td>${x.survives ? "yes" : "no"}</td></tr>`).join("");
  const tfs = Object.entries(M.intraday);
  $("intra-note").innerHTML = `${M.data.intraday_tickers} tickers (This Week + 16 large caps), regular-session bars. Horizons: ${tfs.map(([k, v]) => k + " " + v.H + " bars").join(", ")}. 60m tests from ${M.intraday["60m"].split}; the others test on the second half of the ~${tfs.filter(([k]) => k !== "60m").map(([k, v]) => v.sessions_train + v.sessions_test).join("/")} sessions Yahoo keeps (short windows, one market regime). Fixed parameters, no tuning. Costs ${M.cost_intraday_round_trip_pct.toFixed(2)}% round trip.`;
  $("intra").innerHTML = "<tr><th>TF</th><th>Rule</th><th>Test sessions</th><th>Test right vs chance</th><th>Non-overlap n</th><th>z</th><th>Net signed / call</th><th>Survives</th></tr>" +
    tfs.map(([k, v]) => v.rules.map(x => `<tr><td>${k}</td><td>${x.name}</td><td>${v.sessions_test}</td><td>${pc(x.test.hit)} vs ${pc(x.test.base)}</td><td>${n0(x.test.nonoverlap_n)}</td><td>${x.test.z}</td><td>${sg(x.test.avg_signed_net_pct, 3)}</td><td>${x.survives ? "yes" : "no"}</td></tr>`).join("")).join("");
  $("proto").innerHTML = [
    "Data: Yahoo Finance via yfinance (real bars only). Daily: split- and dividend-adjusted, full history, " + M.data.daily_tickers + " tickers; intraday: unadjusted regular-session bars.",
    "Every signal uses only bars up to its own close. Outcome = did price move the called way over the next H bars.",
    "Tuning (choosing a threshold inside a family) used the train period only; the test period was scored once. The full grid was written down before any result (research5/PREREG5.md).",
    "Non-overlapping n: per ticker, one call at a time, the next only after H bars — the honest sample size for the z-test.",
    "Date-block bootstrap (21-day blocks daily, whole sessions intraday) handles the fact that many stocks move together on the same day.",
    "Caveats: today's S&P 100 list (survivorship flatters absolute returns; the baseline shares the bias); option pricing (premium, theta, spread) is ignored; intraday windows are short.",
    "Reproduce: research5/fetch5.py, repro_current.py, daily5.py, pullback5.py, intra5.py, make_method.py (in the GitHub repo)."
  ].map(x => "<li>" + x + "</li>").join("");
}).catch(e => { $("bottom").innerHTML = '<p class="muted">Could not load method.json (' + e + ').</p>'; });
