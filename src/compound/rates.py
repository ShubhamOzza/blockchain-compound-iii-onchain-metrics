"""Read the market's interest rate model (kinks, base rates and slopes) at every weekly block, so the observed supply
and borrow rates can be compared with the curve the contract itself defines.

    PYTHONPATH=src python -m compound.rates      # writes data/rate_model.parquet
"""
from __future__ import annotations

import pandas as pd

from compound.chain import call, connect, contracts
from compound.config import load_config, path

CFG = load_config()
PARAMS = ["supplyKink", "supplyPerSecondInterestRateBase", "supplyPerSecondInterestRateSlopeLow",
          "supplyPerSecondInterestRateSlopeHigh", "borrowKink", "borrowPerSecondInterestRateBase",
          "borrowPerSecondInterestRateSlopeLow", "borrowPerSecondInterestRateSlopeHigh"]


def curve(u, kink, base, low, high, seconds_per_year: int):
    """Comet's piecewise linear rate: base + low * u up to the kink, then high * (u - kink) on top. Returns an APR."""
    import numpy as np
    u = np.asarray(u, dtype=float)
    per_sec = base + low * np.minimum(u, kink) + high * np.maximum(u - kink, 0.0)
    return per_sec * seconds_per_year


def main() -> None:
    w3 = connect()
    comet, _ = contracts(w3)
    weekly = pd.read_parquet(path("data/weekly.parquet"))
    rows = []
    for _, r in weekly.iterrows():
        rec = {"date": r["date"], "block": int(r["block"])}
        for p in PARAMS:
            rec[p] = int(call(getattr(comet.functions, p)(), int(r["block"])))
        rows.append(rec)
        print(r["date"], rec["supplyKink"], flush=True)
    pd.DataFrame(rows).to_parquet(path("data/rate_model.parquet"), index=False)
    print("saved", len(rows), "rows")


if __name__ == "__main__":
    main()
