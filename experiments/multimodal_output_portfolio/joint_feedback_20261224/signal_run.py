"""Fit, freeze and price the real-valued two-date rule under the true joint law."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np

from av_data import digest, dump
from merton_signal import EQUAL, committed, fit, local
from resource_opt import require
from signal_bounds import solve

ORDERS = (16, 32, 64)
SIZES = ((1024, 4), (16384, 4), (65536, 16))


def run():
    book = {kind: [fit(n, kind) for n in ORDERS] for kind in ("dynamic", "independent", "commit")}
    fixed = book["commit"][-1]
    baseline = committed(np.array(fixed["first"]), np.array(fixed["last"]))
    require(abs(fixed["loss"]-baseline["loss"]) <= 1.e-10, "closed form")
    jobs = [(kind, book[kind][-1], n, r) for n, r in SIZES for kind in ("dynamic", "independent")]
    with ProcessPoolExecutor(max_workers=4) as pool:
        outcomes = list(pool.map(solve, jobs))
    for row in outcomes:
        print(row["rows"], row["kind"], row["ce"], row.get("optimal_ce"))
    require(outcomes[-2]["ce"][0] > max(baseline["ce"][1], outcomes[-1]["ce"][1]), "separation")
    return dict(candidates=book, fixed=baseline, equal=committed(EQUAL, EQUAL), local=local(),
                outcomes=outcomes, sources={k: digest(k) for k in ("SIGNAL.md", "merton_signal.py",
                    "test_signal.py", "signal_bounds.py", "signal_run.py")})


if __name__ == "__main__":
    dump(Path("signal-results.json"), run())
