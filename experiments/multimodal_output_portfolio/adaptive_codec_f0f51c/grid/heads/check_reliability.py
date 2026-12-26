"""Generate observations by literal replication, then replay the integer lotteries."""

import json
from pathlib import Path

import numpy as np

import menu
import pricing

D = 2**32
BINS = 10**16
HERE = Path(__file__).resolve().parent


def panel(reliability, unit):
    # Four equally weighted cells per root. In each cell exactly p of 100
    # observations benefit from responding to the received audio bit.
    b = np.repeat(np.arange(4), 400)
    z = np.repeat(np.tile(np.arange(4), 4), 100)
    correct = np.arange(len(b)) % 100 < reliability
    need_text = np.logical_xor((z & 1).astype(bool), ~correct)
    base = np.full((len(z), 4, 4), .1)
    base[:, :, 0] = 0
    pred = base.copy()
    pred[need_text, 1, 0] = 1
    pred[~need_text, 1, 2] = 1
    _, _, content = menu.delivered(base, pred)
    return menu.table(b, z, content, unit=unit)


def replay(law):
    rows = []
    tickets = []
    static = menu.RULES.index(menu.Rule(1, 1, 1))
    responsive = menu.RULES.index(menu.Rule(1, 4, 1))
    for num, slots in law:
        mat = np.zeros((4, len(menu.RULES)), dtype=np.int64)
        mat[:, 0] = 2
        mat[:, responsive] = slots
        mat[:, static] = 2 - np.array(slots)
        rows.append(mat.tolist())
        tickets.append(num)
    record = {
        "tickets": tickets, "histograms": rows, "counts": [4]*4,
        "scope": "full", "budget": 16,
    }
    return pricing.marginal(record)


def score(panel, pi):
    prior, values = panel
    q = np.einsum("bzj,bj->bz", values, pi)
    h = (prior * q * (1-q)).sum(-1)
    return (h * (1-h)).mean()


def exercise():
    inputs = json.loads((HERE / "reliability_v1.json").read_text())
    cases = {p: panel(p, "rule") for p in range(50, 101)}
    errors = []
    tests = 0
    for row in inputs["trials"]:
        lo, hi = row["reliability_percent"]
        r = row["responsive_tickets"]
        for name, amount in (
            ("static", 0), ("responsive", D), ("actual", r),
            ("balanced_value", None),
        ):
            if amount is None:
                lottery = row["balanced_law"]
            else:
                lottery = [
                    [n, [j] * 4] for n, j in ((D - amount, 0), (amount, 2)) if n
                ]
            pi = replay(lottery)
            series = [score(cases[p], pi) for p in range(lo, hi + 1)]
            if min(series) + 1e-14 < min(series[0], series[-1]):
                raise ArithmeticError("interior worst case")
            a, b = [int(v) / BINS for v in row[name]]
            errors.append(float(max(0, a-min(series), min(series)-b)))
            tests += len(series)
    if max(errors) > 2e-15:
        raise ArithmeticError(("lottery", max(errors)))
    bounds = {}
    for unit in ("rule", "event"):
        grid = {}
        for p in (50, 58, 59, 60, 100):
            prior, values = cases[p] if unit == "rule" else panel(p, unit)
            ans = pricing.solve([4]*4, prior, values)
            static = pricing.solve([4]*4, prior, values, "static")
            lower = ans["limits"][0] - static["limits"][1]
            upper = ans["limits"][1] - static["limits"][0]
            if (p >= (59 if unit == "rule" else 60)) != (lower > 0):
                raise ArithmeticError("switch")
            grid[str(p)] = [lower, upper]
        bounds[unit] = grid
    return {
        "synthetic_rows_per_cell": 100,
        "simulated_profiles": len(cases),
        "lotteries": len(errors),
        "probability_checks": tests,
        "max_distance_to_interval": max(errors),
        "gain_bound_1e16": bounds,
    }


if __name__ == "__main__":
    print(json.dumps(exercise(), indent=2))
