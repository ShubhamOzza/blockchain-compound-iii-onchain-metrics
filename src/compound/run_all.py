"""Analyse the cached on-chain reads: reproduce the submission, correlations of levels and of weekly changes, the
interest rate curve, collateral composition, a price-versus-quantity split of collateral, and the two reserve drops.

    PYTHONPATH=src python -m compound.run_all      # writes reports/results.json, reports/*.csv and figures/
"""
from __future__ import annotations

import json
import shutil
from decimal import Decimal
from itertools import combinations

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy import stats  # noqa: E402

from compound import vizstyle as V  # noqa: E402
from compound.config import ROOT, load_config, load_targets, path  # noqa: E402
from compound.rates import PARAMS, curve  # noqa: E402

V.apply()
CFG, TGT = load_config(), load_targets()
METRICS = CFG["analysis"]["metrics"]
SHORT = {"total_borrow_usdc": "Borrow", "total_collateral_usd": "Collateral", "collateralization_ratio_pct": "Collat. ratio",
         "utilization": "Utilization", "reserves_usdc": "Reserves"}


def half_unit(deck: str) -> float:
    return 0.5 * 10.0 ** Decimal(deck).as_tuple().exponent


def fisher_ci(r: float, n: int, level: float) -> tuple[float, float]:
    z, se = np.arctanh(r), 1 / np.sqrt(n - 3)
    q = stats.norm.ppf(0.5 + level / 2)
    return float(np.tanh(z - q * se)), float(np.tanh(z + q * se))


def mean_abs(c: pd.DataFrame) -> dict:
    return {m: float(c[m].drop(m).abs().mean()) for m in c.columns}


def top_pair(c: pd.DataFrame) -> tuple:
    return max(combinations(c.columns, 2), key=lambda p: abs(c.loc[p[0], p[1]]))


def family(sym: str) -> str:
    if sym in CFG["analysis"]["btc_family"]:
        return "BTC"
    if sym in CFG["analysis"]["eth_family"]:
        return "ETH"
    return "Other"


def save(fig, name: str) -> str:
    out = ROOT / "figures" / name
    out.parent.mkdir(exist_ok=True)
    fig.savefig(out)
    plt.close(fig)
    (ROOT / "docs" / "figures").mkdir(parents=True, exist_ok=True)
    shutil.copy(out, ROOT / "docs" / "figures" / name)
    return f"figures/{name}"


def table(columns: list, rows: list) -> dict:
    return {"columns": columns, "rows": rows}


def fig_metrics(w: pd.DataFrame, m: pd.DataFrame) -> str:
    scale = {"total_borrow_usdc": (1e6, "$M"), "total_collateral_usd": (1e6, "$M"), "collateralization_ratio_pct": (1, "%"),
             "utilization": (0.01, "%"), "reserves_usdc": (1e6, "$M")}
    fig, axes = plt.subplots(5, 1, figsize=(8.6, 10.5), sharex=True)
    for ax, k in zip(axes, METRICS):
        s, u = scale[k]
        ax.plot(pd.to_datetime(w["date"]), w[k] / s, color=V.SERIES[0], label="weekly")
        ax.plot(pd.to_datetime(m["date"]), m[k] / s, ls="none", marker="o", ms=6, color=V.SERIES[1],
                markeredgecolor="white", label="monthly (the submission's 13 dates)")
        ax.set_ylabel(u)
        ax.set_title(SHORT[k] if k != "collateralization_ratio_pct" else "Collateralization ratio (borrow / collateral)",
                     loc="left", fontsize=10)
    axes[0].legend(loc="upper right")
    fig.suptitle("The five metrics, weekly and monthly", y=0.995, fontsize=11.5, fontweight="semibold")
    fig.tight_layout()
    return save(fig, "fig1_metrics.png")


def fig_corr(mats: dict) -> str:
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.4))
    cmap = matplotlib.colors.LinearSegmentedColormap.from_list("div", [V.SERIES[1], "#f2f2f2", V.SERIES[0]])
    for ax, (title, c) in zip(axes, mats.items()):
        im = ax.imshow(c.values, vmin=-1, vmax=1, cmap=cmap)
        lab = [SHORT[k] for k in c.columns]
        ax.set_xticks(range(5), lab, rotation=40, ha="right")
        ax.set_yticks(range(5), lab if ax is axes[0] else [""] * 5)
        for i in range(5):
            for j in range(5):
                ax.text(j, i, f"{c.values[i, j]:.2f}", ha="center", va="center", fontsize=8, color=V.INK)
        ax.set_title(title, fontsize=10)
        ax.grid(False)
    fig.colorbar(im, ax=axes, shrink=0.8, label="correlation")
    return save(fig, "fig2_correlations.png")


def fig_rates(w: pd.DataFrame, rm: pd.Series) -> str:
    s = CFG["market"]["utilization_scale"]
    spy = CFG["market"]["seconds_per_year"]
    u = np.linspace(0.55, 0.95, 400)
    sup = curve(u, rm["supplyKink"] / s, rm["supplyPerSecondInterestRateBase"] / s, rm["supplyPerSecondInterestRateSlopeLow"] / s,
                rm["supplyPerSecondInterestRateSlopeHigh"] / s, spy)
    bor = curve(u, rm["borrowKink"] / s, rm["borrowPerSecondInterestRateBase"] / s, rm["borrowPerSecondInterestRateSlopeLow"] / s,
                rm["borrowPerSecondInterestRateSlopeHigh"] / s, spy)
    fig, ax = plt.subplots(figsize=(7.6, 4.4))
    ax.plot(u * 100, bor * 100, color=V.SERIES[1], lw=1.5, label="borrow rate, contract curve")
    ax.plot(u * 100, sup * 100, color=V.SERIES[0], lw=1.5, label="supply rate, contract curve")
    ax.scatter(w["utilization"] * 100, w["borrow_apr"] * 100, s=40, color=V.SERIES[1], edgecolor="white", zorder=3)
    ax.scatter(w["utilization"] * 100, w["supply_apr"] * 100, s=40, color=V.SERIES[0], edgecolor="white", zorder=3)
    ax.axvline(rm["supplyKink"] / s * 100, color=V.NEUTRAL, ls="--", lw=1)
    ax.text(rm["supplyKink"] / s * 100, ax.get_ylim()[1] * 0.95, " kink", color=V.INK_2, fontsize=8.5, va="top")
    ax.set_xlabel("utilization, %")
    ax.set_ylabel("annual rate, %")
    ax.legend(loc="upper left")
    ax.set_title("Weekly rates sit on the contract's own curve; dots are the 54 weekly reads")
    return save(fig, "fig3_rates.png")


def fig_mix(shares: pd.DataFrame) -> str:
    fig, ax = plt.subplots(figsize=(8, 3.8))
    x = pd.to_datetime(shares.index)
    cols = [("BTC", V.SERIES[1]), ("ETH", V.SERIES[0]), ("Other", V.NEUTRAL)]
    ax.stackplot(x, *[shares[c] * 100 for c, _ in cols], colors=[c for _, c in cols], labels=[c + " family" if c != "Other" else "other"
                                                                                                 for c, _ in cols], edgecolor="white", linewidth=0.5)
    ax.set_ylim(0, 100)
    ax.set_ylabel("share of collateral value, %")
    ax.legend(loc="lower left", ncol=3)
    ax.set_title("Collateral mix by asset family, weekly")
    ax.grid(axis="x", visible=False)
    return save(fig, "fig4_collateral_mix.png")


def fig_split(split: pd.DataFrame) -> str:
    fig, ax = plt.subplots(figsize=(8, 3.8))
    x = pd.to_datetime(split.index)
    ax.plot(x, split["actual"] / 1e6, color=V.SERIES[0], label="collateral value")
    ax.plot(x, split["at_start_prices"] / 1e6, color=V.SERIES[1], label="same tokens at the first week's prices")
    ax.set_ylabel("$M")
    ax.legend(loc="lower left")
    ax.set_title("How much of the collateral swing was price, and how much was tokens leaving")
    return save(fig, "fig5_price_vs_quantity.png")


def fig_reserves(w: pd.DataFrame, ev: list) -> str:
    fig, ax = plt.subplots(figsize=(8, 3.6))
    ax.plot(pd.to_datetime(w["date"]), w["reserves_usdc"] / 1e6, color=V.SERIES[0])
    for e, lab, off in zip(ev, ["deUSD borrower absorbed", "governance withdrawal"], [(14, -22), (14, 24)]):
        t = pd.to_datetime(e["timestamp"], unit="s")
        ax.annotate(lab, (t, e["reserves_after"] / 1e6), xytext=off, textcoords="offset points", fontsize=8.5, color=V.INK,
                    arrowprops={"arrowstyle": "-", "color": V.NEUTRAL})
    ax.set_ylim(bottom=min(w["reserves_usdc"]) / 1e6 - 1)
    ax.set_ylabel("reserves, $M")
    ax.set_title("Reserves: two steps down, each traced to one transaction")
    return save(fig, "fig6_reserves.png")


def main() -> dict:
    m = pd.read_parquet(path("data/monthly.parquet"))
    w = pd.read_parquet(path("data/weekly.parquet"))
    assets = pd.read_parquet(path("data/assets.parquet"))
    rm_all = pd.read_parquet(path("data/rate_model.parquet"))
    rev = json.loads(path("data/reserve_events.json").read_text(encoding="utf-8"))
    sub = pd.read_csv(ROOT / "_archive_old_version" / "compound_metrics.csv") if (ROOT / "_archive_old_version").exists() else None
    level = CFG["analysis"]["ci_level"]
    tables, res = {}, {}

    # c1: reproduce the submitted CSV.
    if sub is not None:
        mm = m.merge(sub, on="block", suffixes=("", "_sub"))
        rel = {k: float((abs(mm[k] - mm[k + "_sub"]) / abs(mm[k + "_sub"])).max()) for k in METRICS}
        res["reproduce"] = {"rows_matched": len(mm), "rows_submitted": len(sub), "max_rel_diff": max(rel.values()), "by_metric": rel,
                            "available": True}
    else:
        res["reproduce"] = {"available": False}

    # Correlations.
    lv_m, lv_w = m[METRICS].corr(), w[METRICS].corr()
    ch_w = np.log(w[METRICS]).diff().dropna()
    ch_m = np.log(m[METRICS]).diff().dropna()
    c_ch_w, c_ch_m = ch_w.corr(), ch_m.corr()
    mats = {"levels, 13 monthly reads": lv_m, "levels, 54 weekly reads": lv_w, "weekly log changes (53)": c_ch_w}
    corr = {}
    for key, c, n in [("levels_monthly", lv_m, len(m)), ("levels_weekly", lv_w, len(w)), ("changes_weekly", c_ch_w, len(ch_w)),
                      ("changes_monthly", c_ch_m, len(ch_m))]:
        ma = mean_abs(c)
        pair = top_pair(c)
        r_bc = float(c.loc["total_borrow_usdc", "total_collateral_usd"])
        lo, hi = fisher_ci(r_bc, n, level)
        corr[key] = {"n": n, "mean_abs": ma, "least": min(ma, key=ma.get), "top_pair": list(pair),
                     "top_pair_r": float(c.loc[pair[0], pair[1]]), "r_bc": r_bc, "r_bc_lo": lo, "r_bc_hi": hi,
                     "matrix": c.round(4).to_dict()}
    res["corr"] = corr
    tables["mean_abs"] = table(["Metric", "Levels, monthly", "Levels, weekly", "Weekly changes"],
                               [{"Metric": SHORT[k], "Levels, monthly": round(corr["levels_monthly"]["mean_abs"][k], 2),
                                 "Levels, weekly": round(corr["levels_weekly"]["mean_abs"][k], 2),
                                 "Weekly changes": round(corr["changes_weekly"]["mean_abs"][k], 2)} for k in METRICS])
    tables["borrow_collateral"] = table(["Sample", "n", "r", f"{level:.0%} interval"],
                                        [{"Sample": lab, "n": corr[k]["n"], "r": round(corr[k]["r_bc"], 3),
                                          f"{level:.0%} interval": f"{corr[k]['r_bc_lo']:.3f} to {corr[k]['r_bc_hi']:.3f}"}
                                         for k, lab in [("levels_monthly", "levels, monthly"), ("levels_weekly", "levels, weekly"),
                                                        ("changes_monthly", "log changes, monthly"), ("changes_weekly", "log changes, weekly")]])
    # How much of the ratio's change is built in: d log ratio = d log borrow - d log collateral.
    ident = (ch_w["collateralization_ratio_pct"] - (ch_w["total_borrow_usdc"] - ch_w["total_collateral_usd"])).abs().max()

    # Rates.
    mw = w.merge(rm_all, on=["date", "block"])
    s = CFG["market"]["utilization_scale"]
    spy = CFG["market"]["seconds_per_year"]
    model_sup = curve(mw["utilization"], mw["supplyKink"] / s, mw["supplyPerSecondInterestRateBase"] / s,
                      mw["supplyPerSecondInterestRateSlopeLow"] / s, mw["supplyPerSecondInterestRateSlopeHigh"] / s, spy)
    model_bor = curve(mw["utilization"], mw["borrowKink"] / s, mw["borrowPerSecondInterestRateBase"] / s,
                      mw["borrowPerSecondInterestRateSlopeLow"] / s, mw["borrowPerSecondInterestRateSlopeHigh"] / s, spy)
    rm = rm_all.iloc[-1]
    kink = rm["supplyKink"] / s
    sup_at_kink = float(curve(kink, kink, rm["supplyPerSecondInterestRateBase"] / s, rm["supplyPerSecondInterestRateSlopeLow"] / s,
                              rm["supplyPerSecondInterestRateSlopeHigh"] / s, spy))
    rho = stats.spearmanr(w["utilization"], w["supply_apr"]).statistic
    dip = w[(w["date"] >= TGT["dip_months"][0]) & (w["date"] <= TGT["dip_months"][-1])]
    rest = w.drop(dip.index)
    res["rates"] = {"param_sets": int(rm_all[PARAMS].drop_duplicates().shape[0]),
                    "max_abs_diff_supply": float(np.abs(model_sup - mw["supply_apr"]).max()),
                    "max_abs_diff_borrow": float(np.abs(model_bor - mw["borrow_apr"]).max()),
                    "spearman_supply_util": float(rho), "kink_pct": kink * 100, "weeks_above_kink": int((w["utilization"] > kink).sum()),
                    "supply_at_kink_pct": sup_at_kink * 100,
                    "slope_low_pp_per_pp": float(rm["supplyPerSecondInterestRateSlopeLow"] / s * spy),
                    "slope_high_pp_per_pp": float(rm["supplyPerSecondInterestRateSlopeHigh"] / s * spy),
                    "supply_max_pct": float(w["supply_apr"].max() * 100), "supply_max_date": w.loc[w["supply_apr"].idxmax(), "date"],
                    "supply_dip_mean_pct": float(dip["supply_apr"].mean() * 100), "supply_rest_mean_pct": float(rest["supply_apr"].mean() * 100),
                    "util_dip_min_pct": float(dip["utilization"].min() * 100), "util_dip_max_pct": float(dip["utilization"].max() * 100)}

    # Collateral composition and the price-versus-quantity split.
    wa = assets[assets["sampling"] == "weekly"].copy()
    wa["family"] = wa["symbol"].map(family)
    fam = wa.pivot_table(index="date", columns="family", values="value_usd", aggfunc="sum").fillna(0.0)
    shares = fam.div(fam.sum(axis=1), axis=0)
    pinned = assets[(assets["block"] == CFG["sampling"]["today_block"]) & (assets["sampling"] == "monthly")].copy()
    pinned["family"] = pinned["symbol"].map(family)
    pin_tot = pinned["value_usd"].sum()
    pin_fam = (pinned.groupby("family")["value_usd"].sum() / pin_tot).to_dict()
    first_price = wa.sort_values("date").groupby("symbol")["price_usd"].first()
    wa["v_fixed"] = wa["amount"] * wa["symbol"].map(first_price)
    split = pd.DataFrame({"actual": wa.groupby("date")["value_usd"].sum(), "at_start_prices": wa.groupby("date")["v_fixed"].sum()})
    trough = split["actual"].idxmin()
    d_act = split["actual"].iloc[-1] - split["actual"].iloc[0]
    d_qty = split["at_start_prices"].iloc[-1] - split["at_start_prices"].iloc[0]
    d_act_tr = split.loc[trough, "actual"] - split["actual"].iloc[0]
    d_qty_tr = split.loc[trough, "at_start_prices"] - split["at_start_prices"].iloc[0]
    btc_px = wa[wa["symbol"] == "WBTC"].set_index("date")["price_usd"]
    eth_px = wa[wa["symbol"] == "WETH"].set_index("date")["price_usd"]
    res["collateral"] = {"pinned_total_usd": float(pin_tot), "pinned_share": pin_fam,
                         "pinned_wbtc_usd": float(pinned.loc[pinned["symbol"] == "WBTC", "value_usd"].sum()),
                         "pinned_supply_usdc": float(m.loc[m["block"] == CFG["sampling"]["today_block"], "total_supply_usdc"].iloc[0]),
                         "trough_date": trough, "change_total": float(d_act), "change_qty": float(d_qty),
                         "qty_share_of_change": float(d_qty / d_act) if d_act else None,
                         "change_to_trough": float(d_act_tr), "qty_to_trough": float(d_qty_tr), "qty_share_to_trough": float(d_qty_tr / d_act_tr),
                         "btc_px_change": float(btc_px.iloc[-1] / btc_px.iloc[0] - 1), "eth_px_change": float(eth_px.iloc[-1] / eth_px.iloc[0] - 1),
                         "btc_px_trough": float(btc_px.loc[trough] / btc_px.iloc[0] - 1), "eth_px_trough": float(eth_px.loc[trough] / eth_px.iloc[0] - 1),
                         "btc_share_min": float(shares["BTC"].min()), "btc_share_max": float(shares["BTC"].max())}

    # Reserve drops.
    rd = []
    for e in rev:
        absorb = [x for x in e["events"] if x["event"] == "AbsorbDebt"]
        coll = [x for x in e["events"] if x["event"] == "AbsorbCollateral"]
        wd = [x for x in e["events"] if x["event"] == "WithdrawReserves"]
        rd.append({"week": e["week"], "block": e["block"], "drop": e["reserves_before"] - e["reserves_after"],
                   "kind": "absorb" if absorb else "withdraw" if wd else "other",
                   "debt_paid": sum(x["base_paid_out"] for x in absorb), "collateral_usd": sum(x["usd_value"] for x in coll),
                   "collateral_assets": sorted({x["asset"] for x in coll}), "withdrawn": sum(x["amount"] for x in wd),
                   "tx": (absorb or wd or [{"tx": ""}])[0]["tx"], "to": wd[0]["to"] if wd else "", "via": wd[0]["via"] if wd else "",
                   "governor": e.get("governor", "")})
    res["reserve_drops"] = rd
    tables["reserve_drops"] = table(["Week", "Block", "Drop, $M", "What the block shows", "Transaction"],
                                    [{"Week": r["week"], "Block": r["block"], "Drop, $M": round(r["drop"] / 1e6, 2),
                                      "What the block shows": (f"absorb of one borrower: ${r['debt_paid'] / 1e6:.2f}M of debt paid from reserves against "
                                                               f"${r['collateral_usd'] / 1e6:.2f}M of {' and '.join(r['collateral_assets'])} collateral")
                                      if r["kind"] == "absorb" else f"WithdrawReserves of ${r['withdrawn'] / 1e6:.2f}M to {r['to'][:10]}..., which only the market's governor ({r['governor'][:10]}...) can call",
                                      "Transaction": r["tx"][:12] + "..."} for r in rd])

    # Submitted numbers against the rebuild.
    lvm = corr["levels_monthly"]
    sm = TGT["submitted"]
    dipm = m[m["date"].isin(TGT["dip_months"])]
    restm = m[~m["date"].isin(TGT["dip_months"])]
    rebuilt = {"r_borrow_collateral": lvm["r_bc"], "r_utilization_ratio": lv_m.loc["utilization", "collateralization_ratio_pct"],
               "r_utilization_borrow": lv_m.loc["utilization", "total_borrow_usdc"], "r_utilization_collateral": lv_m.loc["utilization", "total_collateral_usd"],
               "r_utilization_reserves": lv_m.loc["utilization", "reserves_usdc"], "r_ratio_collateral": lv_m.loc["collateralization_ratio_pct", "total_collateral_usd"],
               "ratio_min": m["collateralization_ratio_pct"].min(), "ratio_max": m["collateralization_ratio_pct"].max(),
               "util_dip_min": dipm["utilization"].min() * 100, "util_dip_max": dipm["utilization"].max() * 100,
               "util_rest_min": restm["utilization"].min() * 100, "util_rest_max": restm["utilization"].max() * 100,
               "btc_share": pin_fam.get("BTC", 0) * 100, "eth_share": pin_fam.get("ETH", 0) * 100,
               "wbtc_usd_m": res["collateral"]["pinned_wbtc_usd"] / 1e6, "collateral_usd_m": pin_tot / 1e6,
               "supply_usdc_m": res["collateral"]["pinned_supply_usdc"] / 1e6,
               "borrow_start_m": m["total_borrow_usdc"].iloc[0] / 1e6, "borrow_low_m": m["total_borrow_usdc"].min() / 1e6,
               "borrow_end_m": m["total_borrow_usdc"].iloc[-1] / 1e6, "collateral_start_b": m["total_collateral_usd"].iloc[0] / 1e9}
    rebuilt |= {f"mean_abs_{k}": lvm["mean_abs"][k] for k in METRICS}
    rows, ok = [], 0
    for k, t in sm.items():
        v = float(rebuilt[k])
        good = abs(v - float(t["deck"])) <= half_unit(t["deck"]) + 1e-9
        ok += good
        rows.append({"What": t["what"], "Where": t["where"], "Submitted": t["deck"], "Rebuild": f"{v:.4f}".rstrip("0").rstrip("."),
                     "Verdict": "matches" if good else "differs"})
    tables["submitted"] = table(["What", "Where", "Submitted", "Rebuild", "Verdict"], rows)
    res["submitted"] = {"n": len(rows), "ok": ok, "bad": [r["What"] for r in rows if r["Verdict"] != "matches"]}

    # Claims c1-c6.
    cw, cm = corr["levels_weekly"], corr["levels_monthly"]
    cl = {
        "c1": (res["reproduce"].get("available") and res["reproduce"]["rows_matched"] == 13
               and res["reproduce"]["max_rel_diff"] < CFG["analysis"]["reproduce_rel_tol"],
               f"{res['reproduce'].get('rows_matched')} rows, max relative difference {res['reproduce'].get('max_rel_diff', float('nan')):.1e}"),
        "c2": (cm["least"] == "utilization" and cw["least"] == "utilization",
               f"least correlated: monthly {SHORT[cm['least']]} ({cm['mean_abs'][cm['least']]:.2f}), weekly {SHORT[cw['least']]} ({cw['mean_abs'][cw['least']]:.2f})"),
        "c3": (set(cm["top_pair"]) == set(cw["top_pair"]) == {"total_borrow_usdc", "total_collateral_usd"},
               f"monthly {SHORT[cm['top_pair'][0]]}-{SHORT[cm['top_pair'][1]]} ({cm['top_pair_r']:.2f}), weekly {SHORT[cw['top_pair'][0]]}-{SHORT[cw['top_pair'][1]]} ({cw['top_pair_r']:.2f})"),
        "c4": (corr["changes_weekly"]["r_bc_lo"] > 0,
               f"weekly log changes r = {corr['changes_weekly']['r_bc']:.2f}, interval {corr['changes_weekly']['r_bc_lo']:.2f} to {corr['changes_weekly']['r_bc_hi']:.2f}"),
        "c5": (rho > 0.9, f"Spearman {rho:.3f}; supply rate in the dip {res['rates']['supply_dip_mean_pct']:.2f}% vs {res['rates']['supply_rest_mean_pct']:.2f}% otherwise"),
        "c6": (pin_fam.get("BTC", 0) > 0.5, f"BTC family {pin_fam.get('BTC', 0):.1%} of ${pin_tot / 1e6:,.1f}M"),
    }
    res["claims"] = {k: {"holds": bool(v[0]), "evidence": v[1]} for k, v in cl.items()}
    tables["claims"] = table(["Claim", "What I registered", "Result", "Holds?"],
                             [{"Claim": k, "What I registered": CFG["claims"][k], "Result": v[1], "Holds?": "yes" if v[0] else "no"} for k, v in cl.items()])

    # Changes correlation reading values for prose.
    res["prose"] = {"n_hold": int(sum(bool(v[0]) for v in cl.values())), "n_claims": len(cl),
                    "ratio_identity_max_err": float(ident),
                    "r_ratio_coll_changes": float(c_ch_w.loc["collateralization_ratio_pct", "total_collateral_usd"]),
                    "r_ratio_borrow_changes": float(c_ch_w.loc["collateralization_ratio_pct", "total_borrow_usdc"]),
                    "r_util_borrow_changes": float(c_ch_w.loc["utilization", "total_borrow_usdc"]),
                    "least_changes": SHORT[corr["changes_weekly"]["least"]],
                    "least_changes_val": corr["changes_weekly"]["mean_abs"][corr["changes_weekly"]["least"]],
                    "top_changes": " and ".join(SHORT[k] for k in corr["changes_weekly"]["top_pair"]),
                    "top_changes_r": corr["changes_weekly"]["top_pair_r"],
                    "btc_pct": pin_fam.get("BTC", 0) * 100, "eth_pct": pin_fam.get("ETH", 0) * 100,
                    "absorb_debt_m": rd[0]["debt_paid"] / 1e6, "absorb_coll_m": rd[0]["collateral_usd"] / 1e6,
                    "absorb_gap_m": (rd[0]["debt_paid"] - rd[0]["collateral_usd"]) / 1e6,
                    "withdraw_m": rd[1]["withdrawn"] / 1e6 if len(rd) > 1 else None,
                    "n_submitted": len(rows), "n_submitted_ok": ok}

    de = wa[wa["symbol"].isin(["deUSD", "sdeUSD"])]
    de_val = de.groupby("date")["value_usd"].sum()
    de_px = de[de["symbol"] == "deUSD"].set_index("date")["price_usd"]
    floor_dates = de_px[de_px <= 1e-7].index
    res["deusd"] = {"value_first_m": float(de_val.iloc[0] / 1e6), "price_first": float(de_px.iloc[0]),
                    "first_floor_date": floor_dates[0] if len(floor_dates) else None,
                    "last_par_date": de_px[de_px > 0.9].index[-1]}
    pin_borrow = float(m.loc[m["block"] == CFG["sampling"]["today_block"], "total_borrow_usdc"].iloc[0])
    wmax = w.loc[w["collateralization_ratio_pct"].idxmax()]
    wmin = w.loc[w["utilization"].idxmin()]
    res["prose"] |= {"fall_m": -d_act / 1e6, "qty_m": d_qty / 1e6, "btc_list": ", ".join(CFG["analysis"]["btc_family"]),
                     "min_drop_m": CFG["reserves"]["min_drop_usdc"] / 1e6, "assets_min": int(w["num_assets"].min()),
                     "assets_max": int(w["num_assets"].max()), "ratio_max_weekly": float(wmax["collateralization_ratio_pct"]),
                     "ratio_max_date": wmax["date"], "util_min_date": wmin["date"], "coll_m": pin_tot / 1e6,
                     "coll_per_borrow": pin_tot / pin_borrow,
                     "c2_gap": cw["mean_abs"]["utilization"] - cw["mean_abs"]["collateralization_ratio_pct"]}

    # Exports and figures.
    m.to_csv(path("reports/compound_metrics_rebuild.csv"), index=False)
    w.to_csv(path("reports/compound_weekly.csv"), index=False)
    res["figures"] = {"metrics": fig_metrics(w, m), "corr": fig_corr(mats), "rates": fig_rates(w, rm), "mix": fig_mix(shares),
                      "split": fig_split(split), "reserves": fig_reserves(w, rev)}
    res["tables"] = tables
    path("reports/results.json").write_text(json.dumps(res, indent=1, default=float), encoding="utf-8")
    return res


if __name__ == "__main__":
    r = main()
    print(json.dumps(r["claims"], indent=1))
    print(r["submitted"])
    print({k: {kk: vv for kk, vv in v.items() if kk != "matrix"} for k, v in r["corr"].items()})
    print(r["rates"])
    print({k: v for k, v in r["collateral"].items()})
    print(r["prose"])
