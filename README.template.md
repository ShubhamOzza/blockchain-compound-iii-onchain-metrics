# Do borrowing and collateral in Compound III's USDC market really move together, or did 13 points flatter them?

Compound III's USDC market (cUSDCv3) lends USDC against crypto collateral. Assignment 3 of the Blockchain and Digital
Assets course at UT Dallas (Fall 2026) asked for five metrics read straight from the Ethereum contract at 13 monthly
dates, and for the least correlated metric and the most correlated pair. My submission answered utilization, and
borrow with collateral at {{targets.submitted.r_borrow_collateral.deck}}. This repository rebuilds it after
submission, then reads the market every week and follows up the three things the submission said it would do with
more time: weekly sampling, the interest rates and the cause of the reserves drop.

The rebuild reads exactly the submitted dataset (largest relative difference {{results.reproduce.max_rel_diff:.1e}}).
Borrow and collateral stay the most correlated pair with weekly data ({{results.corr.levels_weekly.r_bc:.2f}}), and
their weekly changes move together ({{results.corr.changes_weekly.r_bc:.2f}}, 95% interval
{{results.corr.changes_weekly.r_bc_lo:.2f}} to {{results.corr.changes_weekly.r_bc_hi:.2f}}). The other answer does not
survive: weekly, the collateralization ratio edges out utilization as the least correlated metric. Over the year
collateral value fell ${{results.prose.fall_m:,.0f}}M while the same tokens at the first week's prices rose
${{results.prose.qty_m:,.0f}}M, so prices, not departing collateral, drove the swing. The two steps down in reserves
were a ${{results.prose.absorb_debt_m:.2f}}M absorb of one borrower whose collateral was deUSD and sdeUSD (worth
${{results.prose.absorb_coll_m:.2f}}M), and a ${{results.prose.withdraw_m:.2f}}M governance withdrawal.

## Results

![The five metrics, weekly and monthly](figures/fig1_metrics.png)

Mean absolute correlation of each metric with the other four:

{{table:mean_abs}}

Borrow against collateral:

{{table:borrow_collateral}}

![Correlation matrices](figures/fig2_correlations.png)

## What weekly data and the asset reads add

![Collateral value against the same tokens at fixed prices](figures/fig5_price_vs_quantity.png)

The rates sit exactly on the contract's own curve: the rate model did not change all year, and the read rates match it
to {{results.rates.max_abs_diff_supply:.0e}}. Below the {{results.rates.kink_pct:.0f}}% kink one point of utilization
adds {{results.rates.slope_low_pp_per_pp:.3f}} points to the supply rate; above it, {{results.rates.slope_high_pp_per_pp:.1f}}.
Utilization was above the kink in {{results.rates.weeks_above_kink}} of 54 weeks.

![Supply and borrow rates against utilization](figures/fig3_rates.png)

![Collateral mix by asset family](figures/fig4_collateral_mix.png)

The public node does not serve event logs, so each reserves drop was located by binary search on `getReserves()` and
the market's events in that block were decoded from the receipts.

{{table:reserve_drops}}

![Reserves, weekly](figures/fig6_reserves.png)

## Submitted vs rebuild

{{table:submitted}}

## Claims registered before the data

{{table:claims}}

c1, c3 and c6 were not blind: I had my submission's numbers. c5 turned out to be guaranteed, because the supply rate is
a fixed function of utilization; reading the curve's parameters is the real test.

## Data and method

Every number is read from the cUSDCv3 contract (`{{config.market.address}}`) through the keyless archive node
{{config.chain.rpc_url}}, using the official Comet ABI applied to the proxy. Each date becomes the first block at or
after midnight UTC by binary search on timestamps. Collateral value is the sum over listed assets of
`totalsCollateral` times the oracle price from `getPrice`. Changes are log differences, and correlation intervals use
the Fisher z transform. The rebuilt monthly dataset and the weekly reads are in
[reports/compound_metrics_rebuild.csv](reports/compound_metrics_rebuild.csv) and
[reports/compound_weekly.csv](reports/compound_weekly.csv).

This is a descriptive study with no prediction target, so there is no model and no model card.

Sources: the Compound III contract interface ([compound-finance/comet](https://github.com/compound-finance/comet)); the
Blockchain course notes, ch. 25, on overcollateralized lending and utilization-based rates; for the deUSD context,
[The Block](https://www.theblock.co/post/377961/elixir-sunsets-deusd-synthetic-stablecoin-following-stream-finance-unwinding-aims-for-full-redemptions)
and [The Defiant](https://thedefiant.io/news/defi/compound-resumes-withdrawals-from-usdc-usds-markets-after-gauntlet-proposal),
November 2025.

## Reproduce

```bash
pip install -r requirements.txt
PYTHONPATH=src python -m compound.chain      # monthly, weekly and asset reads (slow on the public node)
PYTHONPATH=src python -m compound.rates      # rate model at every weekly block
PYTHONPATH=src python -m compound.reserves   # the two reserve drops
PYTHONPATH=src python -m compound.run_all    # writes reports/results.json, the CSV files and the figures
python tools/render.py                       # writes README.md and docs/index.html
python tools/make_notebook.py                # writes the notebook; then run it with jupyter nbconvert --execute
python tools/make_card.py
pytest -q
```

## Files

[notebooks/Compound_III_Onchain_Metrics.ipynb](notebooks/Compound_III_Onchain_Metrics.ipynb) walks through every step.
[HISTORY.md](HISTORY.md) is the log and [docs/proposal.md](docs/proposal.md) the plan written before the data. The
course brief and my submitted notebook are kept locally and not published.
