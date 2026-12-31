# Do borrowing and collateral in Compound III's USDC market really move together, or did 13 points flatter them?

Compound III's USDC market (cUSDCv3) lends USDC against crypto collateral. Assignment 3 of the Blockchain and Digital
Assets course at UT Dallas (Fall 2026) asked for five metrics read straight from the Ethereum contract at 13 monthly
dates, and for the least correlated metric and the most correlated pair. My submission answered utilization, and
borrow with collateral at 0.97. This repository rebuilds it after
submission, then reads the market every week and follows up the three things the submission said it would do with
more time: weekly sampling, the interest rates and the cause of the reserves drop.

The rebuild reads exactly the submitted dataset (largest relative difference 4.4e-16).
Borrow and collateral stay the most correlated pair with weekly data (0.95), and
their weekly changes move together (0.77, 95% interval
0.63 to 0.86). The other answer does not
survive: weekly, the collateralization ratio edges out utilization as the least correlated metric. Over the year
collateral value fell $352M while the same tokens at the first week's prices rose
$20M, so prices, not departing collateral, drove the swing. The two steps down in reserves
were a $4.91M absorb of one borrower whose collateral was deUSD and sdeUSD (worth
$0.44M), and a $5.98M governance withdrawal.

## Results

![The five metrics, weekly and monthly](figures/fig1_metrics.png)

Mean absolute correlation of each metric with the other four:

| Metric | Levels, monthly | Levels, weekly | Weekly changes |
|---|---|---|---|
| Borrow | 0.59 | 0.58 | 0.49 |
| Collateral | 0.64 | 0.63 | 0.54 |
| Collat. ratio | 0.4 | 0.37 | 0.33 |
| Utilization | 0.38 | 0.41 | 0.41 |
| Reserves | 0.45 | 0.38 | 0.21 |

Borrow against collateral:

| Sample | n | r | 95% interval |
|---|---|---|---|
| levels, monthly | 13 | 0.965 | 0.885 to 0.990 |
| levels, weekly | 54 | 0.949 | 0.914 to 0.970 |
| log changes, monthly | 12 | 0.919 | 0.731 to 0.977 |
| log changes, weekly | 53 | 0.766 | 0.626 to 0.859 |

![Correlation matrices](figures/fig2_correlations.png)

## What weekly data and the asset reads add

![Collateral value against the same tokens at fixed prices](figures/fig5_price_vs_quantity.png)

The rates sit exactly on the contract's own curve: the rate model did not change all year, and the read rates match it
to 6e-11. Below the 90% kink one point of utilization
adds 0.036 points to the supply rate; above it, 3.2.
Utilization was above the kink in 17 of 54 weeks.

![Supply and borrow rates against utilization](figures/fig3_rates.png)

![Collateral mix by asset family](figures/fig4_collateral_mix.png)

The public node does not serve event logs, so each reserves drop was located by binary search on `getReserves()` and
the market's events in that block were decoded from the receipts.

| Week | Block | Drop, $M | What the block shows | Transaction |
|---|---|---|---|---|
| 2025-11-12 | 23741755 | 4.9 | absorb of one borrower: $4.91M of debt paid from reserves against $0.44M of deUSD and sdeUSD collateral | 0x0929c491fe... |
| 2026-05-13 | 25062401 | 5.98 | WithdrawReserves of $5.98M to 0xDcB34b56..., which only the market's governor (0x6d903f60...) can call | 0xbb64a31bc5... |

![Reserves, weekly](figures/fig6_reserves.png)

## Submitted vs rebuild

| What | Where | Submitted | Rebuild | Verdict |
|---|---|---|---|---|
| correlation of total borrow and total collateral, 13 dates | Answers, b | 0.97 | 0.9654 | matches |
| mean \|correlation\| of utilization with the other four | section 9 output | 0.38 | 0.3844 | matches |
| mean \|correlation\| of total borrow | section 9 output | 0.59 | 0.5914 | matches |
| mean \|correlation\| of total collateral | section 9 output | 0.64 | 0.6357 | matches |
| mean \|correlation\| of the collateralization ratio | section 9 output | 0.40 | 0.4023 | matches |
| mean \|correlation\| of reserves | section 9 output | 0.45 | 0.4539 | matches |
| correlation of utilization and the collateralization ratio | Answers, a | 0.02 | 0.0237 | matches |
| correlation of utilization and total borrow | Answers, a | 0.56 | 0.5573 | matches |
| correlation of utilization and total collateral | Answers, a | 0.45 | 0.4469 | matches |
| correlation of utilization and reserves | Answers, a | -0.51 | -0.5098 | matches |
| correlation of the collateralization ratio and total collateral | Answers, b | -0.67 | -0.6676 | matches |
| lowest collateralization ratio, % | Wrapping up | 44 | 44.3706 | matches |
| highest collateralization ratio, % | Wrapping up | 56 | 56.2757 | matches |
| lowest utilization in the Feb to Apr 2026 dip, % | Answers, a | 65 | 64.8091 | matches |
| highest utilization in the dip, % | Answers, a | 71 | 70.675 | matches |
| lowest utilization outside the dip, % | Answers, a | 87 | 86.8174 | matches |
| highest utilization outside the dip, % | Answers, a | 91 | 90.8337 | matches |
| BTC-family share of collateral at the pinned block, % | section 5 reading | 57 | 57.5151 | differs |
| ETH-family share of collateral at the pinned block, % | section 5 reading | 41 | 41.1275 | matches |
| WBTC collateral at the pinned block, $M | section 5 reading | 393 | 393.0144 | matches |
| total collateral at the pinned block, $M | section 5 reading | 737 | 736.5833 | matches |
| total supply at the pinned block, $M | section 5 output | 382.74 | 382.7402 | matches |
| total borrow, Oct 2025, $M | section 7 reading | 483 | 482.9957 | matches |
| lowest total borrow (Apr 2026), $M | section 7 reading | 258 | 257.6111 | matches |
| total borrow, Oct 2026, $M | section 7 reading | 348 | 347.6573 | matches |
| total collateral, Oct 2025, $B | section 7 reading | 1.09 | 1.0885 | matches |

## Claims registered before the data

| Claim | What I registered | Result | Holds? |
|---|---|---|---|
| c1 | The rebuild reads exactly the submitted 13-row dataset (relative difference below reproduce_rel_tol) | 13 rows, max relative difference 4.4e-16 | yes |
| c2 | Utilization has the lowest mean absolute correlation with the other four metrics, monthly and weekly | least correlated: monthly Utilization (0.38), weekly Collat. ratio (0.37) | no |
| c3 | Total borrow and total collateral are the most correlated pair, monthly and weekly | monthly Borrow-Collateral (0.97), weekly Borrow-Collateral (0.95) | yes |
| c4 | Borrow and collateral still move together in weekly changes, not only in levels (95% CI of the correlation of log changes above 0) | weekly log changes r = 0.77, interval 0.63 to 0.86 | yes |
| c5 | The utilization dip of Feb to Apr 2026 shows up as a lower supply rate (supply rate tracks utilization, Spearman above 0.9 weekly) | Spearman 1.000; supply rate in the dip 2.44% vs 3.93% otherwise | yes |
| c6 | BTC-family collateral is more than half of collateral value at the pinned block | BTC family 57.5% of $736.6M | yes |

c1, c3 and c6 were not blind: I had my submission's numbers. c5 turned out to be guaranteed, because the supply rate is
a fixed function of utilization; reading the curve's parameters is the real test.

## Data and method

Every number is read from the cUSDCv3 contract (`0xc3d688B66703497DAA19211EEdff47f25384cdc3`) through the keyless archive node
https://eth.drpc.org, using the official Comet ABI applied to the proxy. Each date becomes the first block at or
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
