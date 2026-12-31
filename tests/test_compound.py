import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from compound.rates import curve

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from compound.run_all import fisher_ci, half_unit, mean_abs, top_pair  # noqa: E402


def test_curve_is_kinked():
    u = np.array([0.5, 0.9, 0.95])
    r = curve(u, 0.9, 0.0, 1.0, 10.0, 1)
    assert np.allclose(r, [0.5, 0.9, 0.9 + 0.5])


def test_half_unit():
    assert half_unit("0.97") == 0.005 and half_unit("57") == 0.5


def test_fisher_interval_contains_r_and_narrows_with_n():
    lo, hi = fisher_ci(0.77, 53, 0.95)
    lo2, hi2 = fisher_ci(0.77, 13, 0.95)
    assert lo < 0.77 < hi and (hi - lo) < (hi2 - lo2)


def test_mean_abs_and_top_pair():
    c = pd.DataFrame([[1, 0.9, 0.1], [0.9, 1, -0.2], [0.1, -0.2, 1]], columns=list("abc"), index=list("abc"))
    assert top_pair(c) == ("a", "b")
    assert abs(mean_abs(c)["c"] - 0.15) < 1e-12


def test_ratio_identity_in_stored_results():
    r = json.loads((ROOT / "reports" / "results.json").read_text(encoding="utf-8"))
    assert r["prose"]["ratio_identity_max_err"] < 1e-9


def test_documents_in_sync():
    for cmd in (["tools/render.py", "--check"], ["tools/make_notebook.py", "--check"]):
        p = subprocess.run([sys.executable, *cmd], cwd=ROOT, capture_output=True, text=True)
        assert p.returncode == 0, p.stdout + p.stderr
