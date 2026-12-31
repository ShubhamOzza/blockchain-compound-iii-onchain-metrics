"""Read the cUSDCv3 market at past blocks through a public archive node.

    PYTHONPATH=src python -m compound.chain      # writes data/monthly.parquet, data/weekly.parquet, data/assets.parquet
"""
from __future__ import annotations

import json
import time
from datetime import datetime, timedelta, timezone

import pandas as pd
from web3 import Web3

from compound.config import ROOT, load_config, path

CFG = load_config()


def connect() -> Web3:
    w3 = Web3(Web3.HTTPProvider(CFG["chain"]["rpc_url"], request_kwargs={"timeout": 60}))
    if not w3.is_connected():
        raise ConnectionError(CFG["chain"]["rpc_url"])
    return w3


def call(fn, block: int):
    """One contract call at a past block, with a pause and a growing wait after a rejected request."""
    last = None
    for attempt in range(CFG["chain"]["retries"]):
        try:
            time.sleep(CFG["chain"]["pause_seconds"])
            return fn.call(block_identifier=block)
        except Exception as err:  # noqa: BLE001 - rate limits and node hiccups of any kind
            last = err
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"call failed at block {block}: {last}")


def block_at(w3: Web3, ts: int, hi: int) -> int:
    """First block whose timestamp is at or after ts (binary search on block numbers)."""
    lo = 1
    while lo < hi:
        mid = (lo + hi) // 2
        if w3.eth.get_block(mid)["timestamp"] < ts:
            lo = mid + 1
        else:
            hi = mid
    return lo


def monthly_dates(today: datetime) -> list[datetime]:
    s = CFG["sampling"]
    out = []
    for k in range(s["months_back"], 0, -1):
        m = today.month - k
        y, m = today.year + (m - 1) // 12, (m - 1) % 12 + 1
        out.append(datetime(y, m, s["monthly_day"], tzinfo=timezone.utc))
    return out


def weekly_dates(first: datetime, today: datetime) -> list[datetime]:
    step, out, d = timedelta(days=CFG["sampling"]["weekly_step_days"]), [], first
    while d < today:
        out.append(d)
        d += step
    return out


def contracts(w3: Web3):
    abi = lambda name: json.loads((ROOT / "abi" / name).read_text(encoding="utf-8"))  # noqa: E731
    comet = w3.eth.contract(address=Web3.to_checksum_address(CFG["market"]["address"]), abi=abi("comet.json"))
    return comet, abi("erc20.json")


def symbol_of(w3: Web3, erc20_abi, token: str, block: int, cache: dict) -> str:
    if token not in cache:
        try:
            cache[token] = call(w3.eth.contract(address=token, abi=erc20_abi).functions.symbol(), block)
        except RuntimeError:
            cache[token] = token[:10]
    return cache[token]


def read_market(w3: Web3, comet, erc20_abi, block: int, cache: dict) -> tuple[dict, list[dict]]:
    m = CFG["market"]
    f = comet.functions
    base_scale = 10 ** m["base_decimals"]
    util_raw = call(f.getUtilization(), block)
    row = {"block": block,
           "timestamp": w3.eth.get_block(block)["timestamp"],
           "base_symbol": symbol_of(w3, erc20_abi, call(f.baseToken(), block), block, cache),
           "total_supply_usdc": call(f.totalSupply(), block) / base_scale,
           "total_borrow_usdc": call(f.totalBorrow(), block) / base_scale,
           "utilization": util_raw / m["utilization_scale"],
           "reserves_usdc": call(f.getReserves(), block) / base_scale,
           "supply_apr": call(f.getSupplyRate(util_raw), block) * m["seconds_per_year"] / 1e18,
           "borrow_apr": call(f.getBorrowRate(util_raw), block) * m["seconds_per_year"] / 1e18,
           "num_assets": call(f.numAssets(), block)}
    assets = []
    for i in range(row["num_assets"]):
        info = call(f.getAssetInfo(i), block)          # (offset, asset, priceFeed, scale, ...)
        asset, feed, scale = info[1], info[2], info[3]
        amount = call(f.totalsCollateral(asset), block)[0] / scale
        price = call(f.getPrice(feed), block) / m["price_scale"]
        assets.append({"block": block, "symbol": symbol_of(w3, erc20_abi, asset, block, cache), "address": asset,
                       "amount": amount, "price_usd": price, "value_usd": amount * price})
    row["total_collateral_usd"] = sum(a["value_usd"] for a in assets)
    row["collateralization_ratio_pct"] = row["total_borrow_usdc"] / row["total_collateral_usd"] * 100
    return row, assets


def collect(w3, comet, erc20_abi, points: list[tuple[datetime, int]], label: str, cache: dict):
    rows, assets = [], []
    for d, b in points:
        r, a = read_market(w3, comet, erc20_abi, b, cache)
        rows.append({"date": d.date().isoformat(), **r})
        assets += [{"sampling": label, "date": d.date().isoformat(), **x} for x in a]
        print(label, d.date(), b, f"{len(a)} assets", flush=True)
    return pd.DataFrame(rows), assets


def main() -> None:
    w3 = connect()
    comet, erc20_abi = contracts(w3)
    tb = CFG["sampling"]["today_block"]
    today = datetime.fromtimestamp(w3.eth.get_block(tb)["timestamp"], tz=timezone.utc)
    months = monthly_dates(today)
    weeks = weekly_dates(months[0], today)
    blocks = {}
    for d in sorted(set(months + weeks)):
        blocks[d] = block_at(w3, int(d.timestamp()), tb)
    cache: dict = {}
    mon, a1 = collect(w3, comet, erc20_abi, [(d, blocks[d]) for d in months] + [(today, tb)], "monthly", cache)
    wk, a2 = collect(w3, comet, erc20_abi, [(d, blocks[d]) for d in weeks] + [(today, tb)], "weekly", cache)
    mon["date"] = mon["date"].where(mon["block"] != tb, today.date().isoformat())
    mon.to_parquet(path("data/monthly.parquet"))
    wk.to_parquet(path("data/weekly.parquet"))
    pd.DataFrame(a1 + a2).to_parquet(path("data/assets.parquet"))
    print("saved", len(mon), "monthly rows,", len(wk), "weekly rows")


if __name__ == "__main__":
    main()
