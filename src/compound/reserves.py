"""Find the two large weekly drops in reserves and the transaction behind each.

The public node does not serve eth_getLogs, so the block of each drop is found by binary search on getReserves()
between the two weekly blocks that bracket it, and the market's events in that block are decoded from the receipts.

    PYTHONPATH=src python -m compound.reserves      # writes data/reserve_events.json
"""
from __future__ import annotations

import json

import pandas as pd
from web3.logs import DISCARD

from compound.chain import call, connect, contracts
from compound.config import load_config, path

CFG = load_config()
EVENTS = ["AbsorbDebt", "AbsorbCollateral", "WithdrawReserves", "BuyCollateral"]


def drop_block(comet, lo: int, hi: int, threshold: float) -> int:
    """First block in (lo, hi] whose reserves are below threshold (USDC)."""
    scale = 10 ** CFG["market"]["base_decimals"]
    while lo < hi - 1:
        mid = (lo + hi) // 2
        if call(comet.functions.getReserves(), mid) / scale < threshold:
            hi = mid
        else:
            lo = mid
    return hi


def main() -> None:
    w3 = connect()
    comet, _ = contracts(w3)
    scale = 10 ** CFG["market"]["base_decimals"]
    price_scale = CFG["market"]["price_scale"]
    weekly = pd.read_parquet(path("data/weekly.parquet"))
    assets = pd.read_parquet(path("data/assets.parquet"))
    sym = dict(zip(assets["address"].str.lower(), assets["symbol"]))
    step = weekly["reserves_usdc"].diff()
    big = step[step < -CFG["reserves"]["min_drop_usdc"]].index
    out = []
    for i in big:
        lo, hi = int(weekly["block"][i - 1]), int(weekly["block"][i])
        before = call(comet.functions.getReserves(), lo) / scale
        b = drop_block(comet, lo, hi, before - CFG["reserves"]["min_drop_usdc"] / 2)
        r0 = call(comet.functions.getReserves(), b - 1) / scale
        r1 = call(comet.functions.getReserves(), b) / scale
        blk = w3.eth.get_block(b, full_transactions=True)
        rec = {"week": weekly["date"][i], "block": b, "timestamp": int(blk["timestamp"]), "reserves_before": r0,
               "reserves_after": r1, "governor": call(comet.functions.governor(), b), "events": []}
        for t in blk.transactions:
            rc = w3.eth.get_transaction_receipt(t["hash"])
            if not any(lg["address"].lower() == comet.address.lower() for lg in rc["logs"]):
                continue
            for name in EVENTS:
                for e in getattr(comet.events, name)().process_receipt(rc, errors=DISCARD):
                    a = dict(e["args"])
                    ev = {"tx": "0x" + t["hash"].hex().removeprefix("0x"), "event": name}
                    if name == "AbsorbDebt":
                        ev.update(borrower=a["borrower"], base_paid_out=a["basePaidOut"] / scale, usd_value=a["usdValue"] / price_scale)
                    elif name == "AbsorbCollateral":
                        ev.update(borrower=a["borrower"], asset=sym.get(a["asset"].lower(), a["asset"]), usd_value=a["usdValue"] / price_scale)
                    elif name == "WithdrawReserves":
                        ev.update(to=a["to"], amount=a["amount"] / scale, sender=t["from"], via=t["to"])
                    else:
                        ev.update(asset=sym.get(a["asset"].lower(), a["asset"]), base_amount=a["baseAmount"] / scale)
                    rec["events"].append(ev)
        out.append(rec)
        print(rec["week"], b, round(r0), "->", round(r1), [e["event"] for e in rec["events"]], flush=True)
    path("data/reserve_events.json").write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
