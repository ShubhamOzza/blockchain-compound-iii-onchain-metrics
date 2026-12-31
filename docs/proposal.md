# Proposal: the Compound III USDC market read straight from Ethereum

Written before this rebuild read any data. The original was Assignment 3 of the Blockchain and Digital Assets course
(Fall 2026), which I submitted; this repository rebuilds it after submission.

## Question

How did borrowing, collateral, utilization and reserves in Compound III's USDC market (cUSDCv3) move over the year
to October 2026, and does the picture from 13 monthly readings hold up when the market is read every week?

## Why it is worth redoing

The submission answered the brief with 13 points. Thirteen points of two trending series will show a high correlation
whether or not the series move together week to week, so the headline (borrow and collateral correlate at about 0.97)
needs a check on changes, not only levels, and on denser data. The submission's own "more time" list asked for
weekly sampling and the interest rates; this rebuild does both.

## Data

Every number comes from the cUSDCv3 contract through a public archive node: totalBorrow, totalSupply,
totalsCollateral and getPrice for each collateral asset, getUtilization, getReserves, getSupplyRate and
getBorrowRate. The block for each date is found by binary search on block timestamps. Nothing is simulated.

## Plan

1. Re-read the 13 monthly blocks and compare with the submitted CSV (claim c1).
2. Read 53 weekly blocks over the same year.
3. Correlations of levels and of log changes, with Fisher confidence intervals; which metric is least correlated and
   which pair is most correlated, monthly and weekly (c2, c3, c4).
4. Supply and borrow rates against utilization (c5).
5. Collateral composition at the pinned block (c6).

This is a descriptive on-chain study with no prediction target, so no model is trained. The machine learning life
cycle steps that apply are the data steps: collection, validation against an earlier pull, profiling and analysis.

## Risks

The public node can rate-limit; reads are retried with a pause. A collateral asset can be listed mid-year, so every
block re-reads the asset list. Two assets (deUSD, sdeUSD) report a price of 1e-8 dollars; that is the market's own
price and is kept.
