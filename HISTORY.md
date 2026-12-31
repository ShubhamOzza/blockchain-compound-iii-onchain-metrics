# History

A research log for this repository, one entry per commit, mistakes included.

## Pre-register sampling, metrics, claims and plan

I committed config.yaml and docs/proposal.md before this rebuild read any block. The 13 monthly dates, the pinned block
and the five metrics come from the brief and my submission; the weekly step, the change-based test (c4), the rate test
(c5) and the BTC test (c6) were fixed here. This was not blind for c1, c3 and c6: I had my submitted notebook and its
numbers.

## Read the chain, analyse and write up

src/compound/chain.py read the 13 monthly and 54 weekly blocks through the keyless archive node. The 13 monthly rows
match the submitted CSV to floating-point noise. Five of the six claims hold; c2 fails because with weekly data the
collateralization ratio, not utilization, is the least correlated metric, by a small margin.

Changes after pre-registration, none of which a registered claim depends on:

- I added src/compound/rates.py to read the rate model's kinks, bases and slopes at every weekly block. That showed c5
  was a weak test: the supply rate is a fixed function of utilization, so a Spearman above 0.9 was guaranteed. The
  read rates match the rebuilt curve to about 6e-11.
- I added src/compound/reserves.py and the `reserves.min_drop_usdc` setting to trace the two large reserve drops.
  The public node rejects eth_getLogs, so each drop's block is found by binary search on getReserves() and the
  market's events are decoded from receipts. The November 2025 drop was an absorb of one borrower whose collateral was
  deUSD and sdeUSD; the May 2026 drop was a governance WithdrawReserves call.
- I added the price-versus-quantity split of collateral value, which showed that the year's fall was all price.

Mistakes along the way, before anything was published:

- A first draft of the notebook said borrowers "size their USDC loans" to collateral value. The data shows the two move
  together, not which drives which, so the text now says borrowing tracked collateral value.
- A first draft said borrow and collateral are the most correlated pair "at every frequency". In weekly changes the
  collateral and ratio pair is stronger, though most of that is built into the ratio's definition; the text now says so.
- A first draft said the deUSD price feed "was set" to almost zero. The reads show the price falling to the floor from
  late November 2025; who set it is not in the data, so the text reports the reads only. They also show the brief's tip
  (floor price "at every block where they are listed") does not hold for the first monthly date.
- The reserves chart had a label running into the axis; it was moved.
- The proposal planned 53 weekly reads. The weekly dates end on the pinned block, which adds one, so there are 54.

## Dollar amounts no longer read as math

Jupyter and GitHub's notebook viewer read two dollar amounts in the same paragraph as the two ends of a formula,
so the words between them came out in math italics with the spaces gone. `tools/make_notebook.py` now writes each
amount with an escaped sign (`\$`), leaving code and any paragraph with real math alone. Only the markdown text
changed; the code cells and their outputs are the ones already executed, and `--check` still passes.
