"""Write notebooks/Compound_III_Onchain_Metrics.ipynb (executed afterwards with nbconvert).

The notebook reloads the cached on-chain reads, recomputes the main numbers and checks each against
reports/results.json. Prose numbers are {{tokens}} rendered by tools/render.py.

    python tools/make_notebook.py           write the notebook
    python tools/make_notebook.py --check   exit 1 if the notebook's text is out of date (used by the tests)
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import nbformat as nbf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from render import load_context, render_text  # noqa: E402

OUT = ROOT / "notebooks" / "Compound_III_Onchain_Metrics.ipynb"

CELLS = [
("md", """# Do borrowing and collateral in Compound III's USDC market really move together, or did 13 points flatter them?

Compound III's USDC market (cUSDCv3) lends USDC against crypto collateral, mostly bitcoin and ether. Assignment 3 of
the Blockchain and Digital Assets course at UT Dallas (Fall 2026) asked us to read five metrics straight from the
Ethereum contract at 13 monthly dates, chart them, and say which metric is least correlated with the others and which
two are most correlated. My answer was utilization and the pair borrow and collateral, at a correlation of
{{targets.submitted.r_borrow_collateral.deck}}. This notebook rebuilds that work after submission, then reads the
market every week instead of every month and follows up the three things my submission said it would do with more
time: weekly sampling, the interest rates, and the cause of the drop in reserves.

Short version. The rebuild reads exactly the submitted dataset. Borrow and collateral stay the most correlated pair
with weekly data ({{results.corr.levels_weekly.r_bc:.2f}}), and their weekly changes move together too
({{results.corr.changes_weekly.r_bc:.2f}}), so the main answer was not a product of 13 trending points. The other
answer does not survive: with weekly data the collateralization ratio, not utilization, is the least correlated
metric. The rates sit exactly on the contract's own kinked curve, all of the year's fall in collateral value came
from prices rather than tokens leaving, and the two steps down in reserves were a $4.9M liquidation of a deUSD-backed
borrower and a governance withdrawal.

Main results.

* Borrow against collateral: {{results.corr.levels_monthly.r_bc:.3f}} on 13 monthly reads,
  {{results.corr.levels_weekly.r_bc:.3f}} on 54 weekly reads, {{results.corr.changes_weekly.r_bc:.3f}} on weekly log
  changes (95% interval {{results.corr.changes_weekly.r_bc_lo:.2f}} to {{results.corr.changes_weekly.r_bc_hi:.2f}}).
* Least correlated, weekly: collateralization ratio ({{results.corr.levels_weekly.mean_abs.collateralization_ratio_pct:.2f}}),
  just under utilization ({{results.corr.levels_weekly.mean_abs.utilization:.2f}}).
* Collateral value fell ${{results.prose.fall_m:,.0f}}M over the year while the same tokens at the first week's prices
  rose ${{results.prose.qty_m:,.0f}}M.
* Reserves: ${{results.prose.absorb_debt_m:.2f}}M of debt paid out against ${{results.prose.absorb_coll_m:.2f}}M of
  deUSD and sdeUSD collateral in November 2025, and a ${{results.prose.withdraw_m:.2f}}M withdrawal in May 2026.
* {{results.prose.n_hold}} of the {{results.prose.n_claims}} claims I registered before reading any data hold."""),

("md", """## Where I left off

The brief fixed the market (cUSDCv3), the five metrics (total borrow, total collateral in dollars, the
collateralization ratio as borrow over collateral, utilization and reserves), the 13 dates (one a month plus "today")
and the method: web3.py against an archive node, with the official Comet ABI applied to the proxy address. It warned
that 13 points can show which metrics move together but cannot prove a relationship, and that a ratio is tied to its own
denominator by definition.

My submission pinned "today" to block {{config.sampling.today_block:,}}, read all 13 dates, and answered utilization
(mean absolute correlation {{targets.submitted.mean_abs_utilization.deck}}) and borrow with collateral
({{targets.submitted.r_borrow_collateral.deck}}). Its "more time" list asked for weekly sampling, the borrow and supply
rates, and the transaction behind the reserves drop.

| | Submission | This rebuild |
|---|---|---|
| Dates | 13 monthly | the same 13, plus 54 weekly over the same year |
| Correlations | levels only | levels and weekly log changes, with Fisher intervals |
| Rates | not read | supply and borrow rates, and the rate model's kink and slopes at every weekly block |
| Collateral | composition at the pinned block | weekly composition and a price-versus-quantity split |
| Reserves | the drop noted | both drops traced to their block and transaction |

| Choice | Value | Why |
|---|---|---|
| Archive node | {{config.chain.rpc_url}} | serves old blocks with no API key, so nothing secret is stored |
| Weekly step | {{config.sampling.weekly_step_days}} days from the first monthly date | four times the points, same year, same pinned end block |
| Changes | log differences | the metrics have different units; log changes put them on one scale and remove the trends |
| Interval | Fisher z, {{config.analysis.ci_level:.0%}} | a standard interval for a correlation; on trending levels it is too narrow, so c4 uses changes |
| BTC family | {{results.prose.btc_list}} | wrapped and bridged bitcoin; ETH family is ether and its staking tokens |
| Reserve drop size | over ${{results.prose.min_drop_m:.0f}}M in a week | catches the two steps in the chart and nothing else |

This is a descriptive on-chain study with no prediction target, so no model is trained. The machine learning life
cycle steps that apply are the data ones: collection (section 1), validation against the earlier pull (section 2),
profiling (section 3) and analysis (sections 4 to 9)."""),

("md", """## 0. Setup

The reads are in `src/compound/chain.py` (metrics and collateral), `rates.py` (rate model) and `reserves.py`
(reserve drops); each caches to `data/`. `python -m compound.run_all` does the analysis and writes
`reports/results.json`, two CSV files and the figures. This cell loads the cached reads and the results and defines
helpers for a stored table, a stored figure and a check that a number computed here equals the stored one."""),

("code", """import json, sys
from pathlib import Path

import numpy as np
import pandas as pd
from IPython.display import Image, display
from scipy import stats

ROOT = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
sys.path.insert(0, str(ROOT / "src"))
from compound.config import load_config
from compound.rates import curve

cfg = load_config()
res = json.loads((ROOT / "reports" / "results.json").read_text(encoding="utf-8"))
monthly = pd.read_parquet(ROOT / "data" / "monthly.parquet")
weekly = pd.read_parquet(ROOT / "data" / "weekly.parquet")
assets = pd.read_parquet(ROOT / "data" / "assets.parquet")
rates = pd.read_parquet(ROOT / "data" / "rate_model.parquet")
M = cfg["analysis"]["metrics"]
pd.set_option("display.width", 170)

def tab(name):
    t = res["tables"][name]
    return pd.DataFrame(t["rows"], columns=t["columns"])

def fig(key):
    display(Image(str(ROOT / res["figures"][key])))

def same(a, b, tol=1e-9):
    assert np.isclose(a, b, rtol=tol, atol=tol), (a, b)

print(len(monthly), "monthly reads,", len(weekly), "weekly reads,", len(assets), "asset rows,", len(rates), "rate-model reads")"""),

("md", """## 1. Reading the market at past blocks

A contract only knows blocks, so each date is turned into the first block at or after midnight UTC by binary search on
block timestamps. At each block the code reads the base token and supply, re-reads the collateral list (it changed
during the year), and reads each asset's amount and oracle price; collateral value is the sum of amount times price.
The weekly dates start at the first monthly date and end on the same pinned block, so the first and last weekly reads
are the monthly ones. This cell checks that."""),

("code", """assert weekly["block"].iloc[0] == monthly["block"].iloc[0] and weekly["block"].iloc[-1] == monthly["block"].iloc[-1]
print("assets listed per block:", sorted(weekly["num_assets"].unique()))
weekly[["date", "block"] + M].head()"""),

("md", """Both ends line up, and the asset count moves from {{results.prose.assets_min}} to {{results.prose.assets_max}}
during the year, which is why the list is re-read at every block."""),

("md", """## 2. Does the rebuild reproduce the submission?

Claim c1 was that the rebuild reads the submitted 13-row dataset exactly. The submitted CSV is kept locally; the
comparison is stored in the results."""),

("code", """res["reproduce"]"""),

("md", """All {{results.reproduce.rows_matched}} rows match, with a largest relative difference of
{{results.reproduce.max_rel_diff:.1e}}, which is floating-point noise. The chain has not changed and neither has the
code that reads it."""),

("md", """## 3. The five metrics, week by week

The orange dots are the submission's 13 dates; the line is the weekly read."""),

("code", """fig("metrics")
weekly[M].describe().T[["min", "50%", "max"]]"""),

("md", """The monthly dots sit on the weekly line, but the weekly line shows what they skip. Utilization's dip reached
{{results.rates.util_dip_min_pct:.1f}}% on {{results.prose.util_min_date}}, below the lowest monthly read. The
collateralization ratio peaked at {{results.prose.ratio_max_weekly:.1f}}% on {{results.prose.ratio_max_date}}, above the submission's band of
{{targets.submitted.ratio_min.deck}} to {{targets.submitted.ratio_max.deck}}%. Reserves move in two steps rather than a
slope, which section 9 follows up."""),

("md", """## 4. Which metrics move together, in levels?

The brief's two questions, asked of the monthly reads and again of the weekly reads. Mean absolute correlation is
each metric's average absolute correlation with the other four."""),

("code", """lv_w = weekly[M].corr()
same(lv_w.loc["total_borrow_usdc", "total_collateral_usd"], res["corr"]["levels_weekly"]["r_bc"])
fig("corr")
tab("mean_abs")"""),

("md", """Borrow and collateral are the most correlated pair either way ({{results.corr.levels_monthly.r_bc:.2f}} monthly,
{{results.corr.levels_weekly.r_bc:.2f}} weekly), so c3 holds. The least correlated metric changes. Monthly it is
utilization ({{results.corr.levels_monthly.mean_abs.utilization:.2f}}); weekly the collateralization ratio
({{results.corr.levels_weekly.mean_abs.collateralization_ratio_pct:.2f}}) edges under utilization
({{results.corr.levels_weekly.mean_abs.utilization:.2f}}), so c2 fails. The gap is small. Thirteen points could not
separate two metrics this close, and the submission's answer was right on its data and not robust beyond it."""),

("md", """## 5. Do they move together week to week?

Two series that both trend down and then up will correlate in levels whether or not they move together over shorter
spans. The test that matters is whether their weekly changes are correlated (c4). One more check: the
collateralization ratio is borrow over collateral, so its log change is exactly the log change of borrow minus that of
collateral, and any correlation between the ratio and collateral is partly built in."""),

("code", """ch = np.log(weekly[M]).diff().dropna()
r = ch["total_borrow_usdc"].corr(ch["total_collateral_usd"])
same(r, res["corr"]["changes_weekly"]["r_bc"])
z, se = np.arctanh(r), 1 / np.sqrt(len(ch) - 3)
print("r =", round(r, 3), " 95% interval", np.tanh([z - 1.96 * se, z + 1.96 * se]).round(3))
gap = (ch["collateralization_ratio_pct"] - (ch["total_borrow_usdc"] - ch["total_collateral_usd"])).abs().max()
print("largest gap in the ratio identity:", gap)
tab("borrow_collateral")"""),

("md", """Weekly changes in borrow and collateral correlate at {{results.corr.changes_weekly.r_bc:.2f}}, with an interval of
{{results.corr.changes_weekly.r_bc_lo:.2f}} to {{results.corr.changes_weekly.r_bc_hi:.2f}} that stays well above zero, so
c4 holds: they do move together, not only trend together. The strongest pair in changes is collateral and the
collateralization ratio ({{results.prose.top_changes_r:.2f}}), but that one is mostly arithmetic: the identity holds to
{{results.prose.ratio_identity_max_err:.0e}}, so a week when collateral jumps is a week when the ratio drops, by
definition."""),

("md", """## 6. Why do borrow and collateral move together?

My submission said that when crypto prices fell, people posted less collateral and borrowed less. The asset-level
reads let me split the change in collateral value into price and quantity: value the tokens held each week at the
prices of the first week. If that line stays flat while actual value falls, the fall was prices."""),

("code", """wa = assets[assets["sampling"] == "weekly"].copy()
first = wa.sort_values("date").groupby("symbol")["price_usd"].first()
fixed = (wa["amount"] * wa["symbol"].map(first)).groupby(wa["date"]).sum()
actual = wa.groupby("date")["value_usd"].sum()
same(fixed.iloc[-1] - fixed.iloc[0], res["collateral"]["change_qty"], tol=1e-6)
print("actual change $M:", round((actual.iloc[-1] - actual.iloc[0]) / 1e6, 1), " at first-week prices $M:", round((fixed.iloc[-1] - fixed.iloc[0]) / 1e6, 1))
fig("split")"""),

("md", """Over the year collateral value fell ${{results.prose.fall_m:,.0f}}M, while the same tokens at the first week's
prices rose ${{results.prose.qty_m:,.0f}}M: borrowers posted more tokens, not fewer, and prices did all the damage. WBTC
was {{results.collateral.btc_px_change:+.0%}} and WETH {{results.collateral.eth_px_change:+.0%}} over the year. At the
low point ({{results.collateral.trough_date}}) quantity explains a larger share, {{results.collateral.qty_share_to_trough:.0%}}
of the fall to that date, so some collateral did leave in the first half of the year and came back later. The submission's story was half
right: prices drove collateral value, and borrowing tracked that value."""),

("md", """## 7. The rates and the kink

The submission expected the utilization dip to show up as a lower supply rate "if the interest-rate curve is doing its
job". The course notes describe the mechanism: a pool's rate rises with utilization, and real protocols add a steeper
"kink" near full use (Blockchain course notes, ch. 25, pp. 310-311). Compound III exposes the curve's parameters, so I
read them at every weekly block and rebuild the rate from utilization."""),

("code", """mw = weekly.merge(rates, on=["date", "block"])
s, spy = cfg["market"]["utilization_scale"], cfg["market"]["seconds_per_year"]
model = curve(mw["utilization"], mw["supplyKink"] / s, mw["supplyPerSecondInterestRateBase"] / s,
              mw["supplyPerSecondInterestRateSlopeLow"] / s, mw["supplyPerSecondInterestRateSlopeHigh"] / s, spy)
print("parameter sets seen:", rates.drop(columns=["date", "block"]).drop_duplicates().shape[0])
print("largest gap between the read rate and the curve:", np.abs(model - mw["supply_apr"]).max())
print("Spearman, utilization vs supply rate:", stats.spearmanr(weekly["utilization"], weekly["supply_apr"]).statistic)
fig("rates")"""),

("md", """The rate model did not change all year ({{results.rates.param_sets}} parameter set), and every weekly rate sits on
it to within {{results.rates.max_abs_diff_supply:.0e}}. So c5 holds, but trivially: the supply rate is a fixed function
of utilization, and a Spearman of {{results.rates.spearman_supply_util:.3f}} is what that guarantees. The useful number
is the shape. Below the {{results.rates.kink_pct:.0f}}% kink each extra point of utilization adds
{{results.rates.slope_low_pp_per_pp:.3f}} points to the supply rate; above it, {{results.rates.slope_high_pp_per_pp:.1f}}
points. Utilization sat above the kink in {{results.rates.weeks_above_kink}} of 54 weeks, and the supply rate peaked at
{{results.rates.supply_max_pct:.1f}}% on {{results.rates.supply_max_date}}. During the dip it averaged
{{results.rates.supply_dip_mean_pct:.2f}}% against {{results.rates.supply_rest_mean_pct:.2f}}% the rest of the year."""),

("md", """## 8. What the collateral is

Claim c6 was that bitcoin-family tokens are more than half of collateral value at the pinned block."""),

("code", """fig("mix")
pin = assets[(assets["block"] == cfg["sampling"]["today_block"]) & (assets["sampling"] == "monthly")]
pin.sort_values("value_usd", ascending=False)[["symbol", "amount", "price_usd", "value_usd"]].head(6)"""),

("md", """BTC-family tokens are {{results.prose.btc_pct:.1f}}% of ${{results.prose.coll_m:,.1f}}M at the pinned block and ETH
family {{results.prose.eth_pct:.1f}}%, so c6 holds. Over the year the BTC share ran from
{{results.collateral.btc_share_min:.0%}} to {{results.collateral.btc_share_max:.0%}}. This is overcollateralized
lending as the course notes describe it: borrowers held about ${{results.prose.coll_per_borrow:.2f}} of collateral per
dollar borrowed at the pinned block (the notes' "collateralization ratio" is collateral over loan, the inverse of the
brief's)."""),

("md", """## 9. Where the reserves went

Reserves fell twice by more than ${{results.prose.min_drop_m:.0f}}M in a week. The public node does not serve event
logs, so `reserves.py` finds the exact block of each drop by binary search on `getReserves()` and decodes the market's
events in that block from the transaction receipts."""),

("code", """tab("reserve_drops")"""),

("md", """The November 2025 drop was an absorb, Compound III's liquidation: the protocol took over one borrower's position,
paid ${{results.prose.absorb_debt_m:.2f}}M of debt out of reserves and received collateral worth
${{results.prose.absorb_coll_m:.2f}}M, all deUSD and sdeUSD. The gap of about ${{results.prose.absorb_gap_m:.1f}}M is a
loss the reserves absorbed. That fits the outside record: deUSD, Elixir's synthetic dollar, lost its peg in early
November 2025 when Stream Finance halted withdrawals, and Elixir later wound it down (The Block, November 2025);
Compound paused withdrawals in the markets that accepted deUSD and later resumed them (The Defiant, November 2025). The
weekly reads show the same thing from inside the market: deUSD and sdeUSD were
${{results.deusd.value_first_m:.1f}}M of collateral on the first date with deUSD priced at
${{results.deusd.price_first:.4f}}, the last read near par was {{results.deusd.last_par_date}}, and from
{{results.deusd.first_floor_date}} the oracle returns the floor of $0.00000001. So the brief's tip that the two tokens
are priced at the floor "at every block where they are listed" holds only from November 2025; on the first monthly
date they were worth about a dollar.

The May 2026 drop was a `WithdrawReserves` call of ${{results.prose.withdraw_m:.2f}}M. Only the market's governor can
make that call, and the governor at that block is Compound's timelock, so this was a governance decision, not a loss."""),

("code", """fig("reserves")"""),

("md", """## 10. The submitted numbers

Every number my submission stated about the data, checked against the rebuild under the half-unit-of-the-last-digit
rule."""),

("code", """tab("submitted")"""),

("md", """{{results.prose.n_submitted_ok}} of {{results.prose.n_submitted}} match. The one miss is the BTC share: it is
{{results.prose.btc_pct:.2f}}%, which rounds to 58, not 57."""),

("md", """## 11. The claims I registered

These six were committed in config.yaml before this rebuild read any data."""),

("code", """tab("claims")"""),

("md", """{{results.prose.n_hold}} of {{results.prose.n_claims}} hold. c2 fails on the weekly data, by
{{results.prose.c2_gap:.2f}} in mean absolute correlation."""),

("md", """## 12. Re-evaluation

What holds up. The data reproduces exactly, borrow and collateral are the most correlated pair in levels at both
frequencies, and their weekly changes move together (only the built-in ratio pair is stronger), so the main answer survives the brief's own warning about 13 points.

What does not. "Utilization is the least correlated metric" was true of 13 points and not of 54. Weekly, the
collateralization ratio is lower, by a margin small enough that I would not pick either with confidence.

Why, in order. First, utilization and the ratio are both low-correlation metrics for different reasons: utilization
is pinned near the kink most of the year, and the ratio is borrow over collateral, so its two parts cancel. Thirteen
points cannot rank two such metrics. Second, the mechanism I gave was half wrong. Prices moved collateral value;
borrowers kept adding tokens over the year. Third, the reserves "staircase" was two discrete events, a liquidation loss
and a governance withdrawal, not a trend, and correlating reserves with the other metrics treats two steps as a series.

What I got wrong in the plan. c5 was a weak test: the supply rate is a deterministic function of utilization, so a
Spearman above 0.9 was guaranteed. Reading the curve's parameters, which I added after pre-registration, is the real
test, and it passes to rounding error. Also added after pre-registration: the price-versus-quantity split and the
reserve-drop tracing (with the `reserves.min_drop_usdc` setting); no registered claim depends on them.

Limits. One market, one year. Oracle prices are the market's own and are what liquidations use, not exchange prices.
Weekly reads still miss intraweek moves, and the absorb's collateral value is the oracle's at that block."""),

("md", """## 13. Wrap up

Yes, borrowing and collateral in cUSDCv3 move together, and not only because both trended: their weekly changes
correlate at {{results.corr.changes_weekly.r_bc:.2f}}. Collateral value swung with bitcoin and ether prices while the
tokens behind it grew, and borrowing tracked that value. What 13 points could not settle was which
metric moves least with the others; with 54 it is a near tie that the collateralization ratio wins."""),
]


CURRENCY = re.compile(r"(?<![\\$])\$(?=\d[\d,]*(?:\.\d+)?(?![\d\\^_{}]))")


def escape_dollars(md: str) -> str:
    """Write "$5" as "\\$5" so Jupyter and GitHub do not read two amounts as one formula.

    Code and any paragraph with real math (a backslash, ^, _ or braces between dollar signs)
    are left as they are.
    """
    chunks = re.split(r"(```.*?```)", md, flags=re.S)
    for i, chunk in enumerate(chunks):
        if chunk.startswith("```"):
            continue
        paras = re.split(r"(\n\s*\n)", chunk)
        for j, para in enumerate(paras):
            if re.search(r"\$[^$\n]*[\\^_{}][^$\n]*\$", re.sub(r"`[^`\n]*`", "", para)):
                continue
            bits = re.split(r"(`[^`\n]*`)", para)
            paras[j] = "".join(b if b.startswith("`") else CURRENCY.sub(r"\\$", b) for b in bits)
        chunks[i] = "".join(paras)
    return "".join(chunks)


def build(ctx: dict) -> nbf.NotebookNode:
    cells = []
    for kind, text in CELLS:
        if kind == "md":
            cells.append(nbf.v4.new_markdown_cell(escape_dollars(render_text(text, ctx))))
        else:
            cells.append(nbf.v4.new_code_cell(text))
    nb = nbf.v4.new_notebook(cells=cells)
    nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
    return nb


def markdown_of(nb) -> list[str]:
    return [c["source"] for c in nb["cells"] if c["cell_type"] == "markdown"]


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    nb = build(load_context(ROOT))
    if args.check:
        current = nbf.read(OUT, as_version=4) if OUT.exists() else None
        if current is None or markdown_of(current) != markdown_of(nb):
            print("out of date:", OUT.relative_to(ROOT))
            sys.exit(1)
        print("up to date")
    else:
        OUT.parent.mkdir(exist_ok=True)
        nbf.write(nb, OUT)
        print(OUT.relative_to(ROOT))
