"""Write reports/card.json, the portfolio card, from results.json. The thumbnail draws weekly collateral value and the
same tokens at the first week's prices, so the card carries no typed number.

    python tools/make_card.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from render import load_context, render_text  # noqa: E402

DESC = ("Compound III's USDC market read straight from Ethereum at 13 monthly and 54 weekly blocks. Borrow and collateral "
        "move together in weekly changes ({{results.corr.changes_weekly.r_bc:.2f}}), prices drove a "
        "${{results.prose.fall_m:,.0f}}M fall in collateral, and both reserve drops trace to one transaction each.")


def thumb() -> str:
    w = pd.read_csv(ROOT / "reports" / "compound_weekly.csv")
    v = w["total_collateral_usd"].to_numpy()
    b = w["total_borrow_usdc"].to_numpy()
    top = v.max()
    def line(arr, col):
        pts = " ".join(f"{20 + 280 * i / (len(arr) - 1):.1f},{146 - 112 * x / top:.1f}" for i, x in enumerate(arr))
        return f'<polyline points="{pts}" fill="none" stroke="{col}" stroke-width="2.5"/>'
    return ('<svg viewBox="0 0 320 160" preserveAspectRatio="none">'
            '<text x="160" y="16" font-family="IBM Plex Mono,monospace" font-size="8.5" fill="rgba(20,30,20,.45)" '
            'text-anchor="middle">COLLATERAL AND BORROW, WEEKLY</text>' + line(v, "#257de0") + line(b, "#f47230") + "</svg>")


if __name__ == "__main__":
    ctx = load_context(ROOT)
    card = {"tag": "Course project",
            "title": "Compound III USDC Market, Read from the Chain",
            "desc": render_text(DESC, ctx),
            "stack": ["Python", "web3.py", "On-chain analysis", "DeFi lending", "pandas"],
            "page": "projects/blockchain-compound-iii-onchain-metrics.html",
            "thumb": thumb()}
    out = ROOT / "reports" / "card.json"
    out.write_text(json.dumps(card, indent=1, ensure_ascii=False), encoding="utf-8")
    print(out.relative_to(ROOT))
