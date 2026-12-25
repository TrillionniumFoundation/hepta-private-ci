"""Exact verification of the stored continuous-box policy and price bounds."""

import itertools
import json
import math
import unittest
from fractions import Fraction as F
from pathlib import Path

from test_law_control import P, M, enumerate_exact, immutable


def verify(entry, worlds, q):
    # For the robust moment problem gamma sums to 1, constraint prices
    # are unrestricted nonnegative. For minimum worst calibration only the
    # calibration prices occur, and those sum to 1.
    cap = F(str(entry["cap"])) if "cap" in entry else None
    coeff = [F(str(x["price"])) for x in entry["dual"]]
    prices = list(zip(coeff, entry["dual"], strict=True))
    assert all(w >= 0 for w in coeff)
    total = sum(w for w, e in prices if cap is None or "d" not in e)
    assert abs(1 - total) < F(1, 10**10)
    keys = list(worlds[0])
    dual = [F(0)] * len(keys)
    for weight, e in prices:
        rows = worlds[e["world"]]
        if "d" not in e:
            assert cap is not None
            for i, key in enumerate(keys):
                dual[i] += weight * F(rows[key][0], M)
            continue
        direction = [F(str(x)) for x in e["d"]]
        assert len(direction) == 16
        den = math.lcm(*(x.denominator for x in direction))
        ints = [int(x * den) for x in direction]
        dc = (cap or 0) + sum(x*x for x in direction)
        for i, key in enumerate(keys):
            num = sum(ints[j] * (rows[key][j + 1] - q[j]) for j in range(16))
            dual[i] += weight * (F(2 * num, den * P) - dc)
    lower = min(dual) / total

    weights = [(immutable(p), F(str(w))) for p, w in entry["weights"]]
    total = sum(w for _, w in weights)
    assert abs(1 - total) < F(1, 10**10) and all(w >= 0 for _, w in weights)
    upper = worst_h = F(0)
    for rows in worlds:
        v = [sum(rows[k][i] * w for k, w in weights) / total for i in range(17)]
        h = sum((v[i + 1] - q[i]) ** 2 for i in range(16)) / P**2
        worst_h = max(worst_h, h)
        upper = max(upper, h if cap is None else v[0] / M)
    if cap is not None:
        assert worst_h <= cap
        assert abs(math.log(float(upper)) / (40 * math.log1p(.03)) - entry["worst_loss_ce"]) < 1.e-11
    assert 0 <= upper - lower < F(1, 5_000_000)
    for num, field in ((lower, "lower"), (upper, "upper"), (worst_h, "worst_h")):
        assert abs(float(num) - entry[field]) < 1.e-11
    return lower, upper


class RobustBoxTest(unittest.TestCase):
    def test_primal_dual(self):
        result = json.loads(Path(__file__).with_name("robust_box_results.json").read_text())
        self.assertEqual(len(result), 10)
        for drop in (2, 5, 10, 15):
            for mode in ("fixed", "adaptive"):
                case = result[f"{drop}/{mode}"]
                worlds = []
                for corner in itertools.product(*[(a, a-drop) for a in (88, 91, 86, 89)]):
                    rows, q = enumerate_exact(mode == "adaptive", corner)
                    worlds.append(rows)
                lo, hi = verify(case["feasibility"], worlds, q)
                for cap in (".03", ".05", ".065"):
                    key = str(float(cap))
                    if key not in case:
                        self.assertGreater(lo, F(cap))
                    else:
                        self.assertLess(hi, F(cap))
                        self.assertEqual(case[key]["cap"], float(cap))
                        verify(case[key], worlds, q)
                enumerate_exact.cache_clear()
        # Monotonicity in the uncertainty set extends this bracket to all
        # smaller / larger intervals. Read both endpoints as exact decimals.
        for key in ("17.302", "17.303"):
            worlds = []
            for corner in itertools.product(*[(a, a-F(key)) for a in (88, 91, 86, 89)]):
                rows, q = enumerate_exact(True, corner)
                worlds.append(rows)
            lo, hi = verify(result[key], worlds, q)
            self.assertLess(hi - lo, F(2, 10**8))
            if key == "17.302":
                self.assertLess(hi, F(".03"))
            else:
                self.assertGreater(lo, F(".03"))
            enumerate_exact.cache_clear()


if __name__ == "__main__":
    unittest.main()
