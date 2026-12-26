from copy import deepcopy
from fractions import Fraction
import unittest
from .verify import ORDERS, closure, check_disjoint, shapley, verify
from .solve import propose, settle, disjoint


def cash(v):
    return dict(gross=max(v[-1], 0), tool=0, up=max(0, -v[-1]), down=0, none=0, absolute=7, context=5)


class Contract(unittest.TestCase):
    def test_overlap(self):
        v = [int(bool(s & 3)) for s in range(256)]
        p = settle(v, cash(v), shapley(v))
        self.assertEqual(p["net"], 1)
        self.assertEqual(p["supplement"][0], [0, ORDERS, ORDERS, 0])
        self.assertEqual(p["signed_worst"][1], ORDERS//2)
        self.assertEqual(p["packed"], 2)

    def test_fractional(self):
        v = [int((s & 7).bit_count() >= 2) for s in range(256)]
        p = propose(v)
        self.assertEqual(verify(v, p), Fraction(3, 2))
        self.assertEqual(check_disjoint(v, disjoint(v)), 1)
        self.assertRaises(ValueError, check_disjoint, v, [3, 5])
        for key, value in (("den", 0), ("pay", [0]*8), ("pay", [True]*8), ("dual", []),
                           ("dual", [[3, p["den"]], [5, p["den"]]])):
            bad = deepcopy(p)
            bad[key] = value
            self.assertRaises(ValueError, verify, v, bad)

    def test_clipping(self):
        v = [100*bool(s & 1)-10*bool(s & 2) for s in range(256)]
        result = settle(v, cash(v), shapley(v))
        self.assertEqual(result["negative"], [1])
        self.assertEqual(result["supplement"][0], [0, 10*ORDERS, 10*ORDERS, 10*ORDERS])
        self.assertEqual(result["supplement"][1][-1], 17*ORDERS)

    def test_variable_roles(self):
        x = [100*bool(s & 1)-20*bool(s & 2) for s in range(256)]
        y = [100*bool(s & 2)-20*bool(s & 1) for s in range(256)]
        fixed = [a+b for a, b in zip(x, y, strict=True)]
        dynamic = [a+b for a, b in zip(closure(x), closure(y), strict=True)]
        self.assertEqual(verify(fixed, propose(fixed)), 160)
        self.assertEqual(verify(dynamic, propose(dynamic)), 200)

    def test_abstention(self):
        v = [0]+[-1]*255
        result = settle(v, cash(v), shapley(v))
        self.assertEqual(result["supplement"][0], [ORDERS]*4)
        self.assertEqual(result["supplement"][2], [6*ORDERS]*4)
