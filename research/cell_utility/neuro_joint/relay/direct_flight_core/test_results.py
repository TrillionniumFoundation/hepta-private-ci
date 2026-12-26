"""No SciPy needed. Rebuild exact contracts from stored inputs."""
from fractions import Fraction
import unittest
from .report import read
from .run import inputs, lock
from .verify import verify, check_disjoint, ORDERS, BITS, shapley, total
from .game import read_deployment, summarize


class Certified(unittest.TestCase):
    def check_panel(self, raw, contract, dynamic=False):
        self.assertEqual(contract["active_choices"], dynamic)
        values = []
        for s in range(256):
            if dynamic:
                values.append(sum(max(row["v"][t] for t in range(256) if not t & ~s) for row in raw))
            else:
                values.append(sum(row["v"][s] for row in raw))
        p = verify(values, contract["certificate"])
        pack = check_disjoint(values, contract["packing"])
        self.assertEqual(pack, contract["packed"])
        self.assertLessEqual(pack, p)
        scale = contract["scale"]
        fees = {k: sum(a["fees"][k] for a in raw) for k in raw[0]["fees"]}
        self.assertEqual(fees, contract["fees"])
        actual = [sum(row["v"][s] for row in raw) for s in range(256)]
        shares = shapley(actual)
        self.assertEqual(contract["net"], actual[-1])
        self.assertEqual(contract["negative"], [i for i, n in enumerate(shares) if n < 0])
        sole = sum(max(0, values[bit]) for bit in BITS)
        clip = Fraction(sum(max(0, z) for z in shares), ORDERS)
        targets = [0, sole, p, clip]
        self.assertEqual(contract["target"], [scale*n for n in targets])
        for j, k in enumerate(("none","absolute","context")):
            needed = [max(0, q-actual[-1]+fees[k]) for q in targets]
            self.assertEqual(contract["supplement"][j], [scale*n for n in needed])
        for key, x in (("signed_worst", shares), ("clip_worst", [max(z, 0) for z in shares])):
            gaps = [ORDERS*max(values[t] for t in range(256) if not t & ~s)-total(x, s)
                    for s in range(256)]
            self.assertEqual(contract[key], [gaps.index(max(gaps)), max(gaps)])

    def test_optima(self):
        all_data, (offers, short) = read(), inputs()
        self.assertEqual(all_data["source"], lock())
        for name in ("original","exchanged"):
            data = all_data[name]
            raw = [read_deployment(a, b) for a,b in zip(offers[name]["observed"]["panels"],
                                                         short[name]["observed"]["panels"], strict=True)]
            self.check_panel(raw[:1], data["prior"])
            for p, row in zip(data["panels"], raw[1:], strict=True):
                self.check_panel([row],p)
            self.assertEqual(data["separate"], summarize(data["panels"]))
            self.check_panel(raw[1:], data["fixed"])
            self.check_panel(raw[1:], data["flexible"], True)
