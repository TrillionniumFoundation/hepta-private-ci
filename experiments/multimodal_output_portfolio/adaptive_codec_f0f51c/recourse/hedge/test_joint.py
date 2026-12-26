"""Independent cases for continuum guarantees, tree legality and fractional purchases."""

import copy
import unittest
from fractions import Fraction as F

import numpy as np
from policy_tree import MENU, Tree

from allocate import optimize
from certified import Auditor, evaluate, minimum
from market_joint import (
    ARMS,
    BUY,
    CAP,
    STOP,
    TASKS,
    UNIT,
    Asset,
    Book,
    decode,
    polynomial,
    record,
    reference,
    worst,
)


def synthetic(seed=773):
    rng = np.random.default_rng(seed)
    mass = rng.random((4, 4))
    return Book(mass, {k: rng.random((4, 4, 99)) * 0.25 for k in ARMS})


class TestAllocation(unittest.TestCase):
    def test_bernstein(self):
        # Nonnegative with a double minimum at 1/3, endpoints both strictly higher.
        c = [F(1, 9), F(-2, 3), F(10, 9), F(-2, 3), F(1)]
        lo, hi, p, n = minimum(c)
        self.assertLessEqual(lo, 0)
        self.assertGreaterEqual(hi, 0)
        self.assertLess(hi - lo, F(1, 10**12))
        self.assertLess(abs(p - F(1, 3)), F(1, 10**6))
        self.assertEqual(evaluate(c, p), hi)
        self.assertGreater(n, 1)
        self.assertEqual(minimum([F(1)] * 5)[:3], (1, 1, 0))
        self.assertEqual(minimum([F(0)] * 5)[:2], (0, 0))

    def test_exact_asset_and_tangent(self):
        book = synthetic(712)
        aud = Auditor(book)
        rng = np.random.default_rng(192)
        for _ in range(12):
            a = {
                Asset(
                    b, ARMS[int(rng.integers(5))], Tree(1, True, (Tree(5), Tree(5)))
                ): UNIT
                for b in range(4)
            }
            coef, cost = aud.curve(a)
            self.assertEqual(cost, 3)
            np.testing.assert_allclose(
                book.value(a), list(map(float, coef)), atol=1e-15, rtol=0
            )
            z = book.aggregate(reference())
            y = book.aggregate(a)
            p = float(rng.random())
            v, g, _ = book.cut(y, p)
            value = worst(book.value(a) - book.base, p)[0]
            self.assertAlmostEqual(value, v + np.sum(g * y), places=14)
            self.assertGreaterEqual(v + np.sum(g * z), -1e-14)
            step = 1e-6
            diff = z - y

            def f(t, y=y, diff=diff, p=p):
                return worst(polynomial(y + t * diff, book.prob, book.cond), p)[0]

            self.assertAlmostEqual(
                (f(step) - f(-step)) / (2 * step), np.sum(diff * g), places=8
            )

    def test_intersection(self):
        # An identical root and latent state with a unique cheap revision. Expected 1.5
        # credits can buy that revision half the time, never per-item fractional edits.
        u = np.zeros((4, 4, len(MENU)))
        u[:, :, 5] = 0.15
        mass = np.eye(4)
        book = Book(mass, {arm: u for arm in ARMS})
        for task in ("R", "N", "ST"):
            answer = optimize(book, task)
            verified = Auditor(book).assess(answer)
            self.assertLessEqual(verified["gap"], 1e-10)
            self.assertAlmostEqual(verified["credit"], CAP)
            self.assertAlmostEqual(verified["witness_value"], 0.0)
        self.assertEqual(book.exact_cost(reference()), F(3, 2))

    def test_all_and_containment(self):
        book = synthetic()
        auditor = Auditor(book)
        values = {}
        for task in TASKS:
            result = optimize(book, task)
            cert = auditor.assess(result)
            self.assertLess(cert["gap"], 1e-8)
            self.assertLessEqual(cert["credit"], CAP)
            values[task] = cert["witness_value"]
            self.assertGreaterEqual(values[task], -1e-12)
        for a, b in (
            ("R", "C"),
            ("R", "S"),
            ("T", "ST"),
            ("N", "SN"),
            ("N", "R"),
            ("T", "R"),
        ):
            self.assertGreaterEqual(values[a] + 1e-8, values[b])
        self.assertAlmostEqual(values["S"], 0.0)

    def test_foreign_policies(self):
        for a in (
            Asset(0, "G", Tree(1, True, (Tree(5), Tree(5)))),
            Asset(1, "X", BUY),
            Asset(3, "S", Tree(5)),
        ):
            with self.assertRaises(ValueError):
                a.validate("C")
        for lottery in (
            record(reference())[:-1],
            record(reference()) * 2,
            [[True, "S", STOP.record(), UNIT]],
        ):
            with self.assertRaises(ValueError):
                decode(lottery, "R")
        # A decision based on an unread signal is not a commitment node.
        with self.assertRaises(ValueError):
            Asset(0, "S", Tree(1, False, (Tree(5), Tree(5)))).validate("R")

    def test_malformed_certificate(self):
        book = synthetic()
        auditor = Auditor(book)
        base = optimize(book, "N")
        for field, value in (("p", 0.25), ("alpha", -1.0), ("outer", [0.5001] * 4)):
            ans = copy.deepcopy(base)
            ans["dual"]["cuts"][0][field] = value
            with self.assertRaises(ValueError):
                auditor.assess(ans)
        ans = copy.deepcopy(base)
        ans["dual"]["mu"] = -0.5
        with self.assertRaises(ValueError):
            auditor.assess(ans)
        ans = copy.deepcopy(base)
        ans["lottery"] = record({Asset(b, "S", BUY): UNIT for b in range(4)})
        with self.assertRaises(ValueError):
            auditor.assess(ans)
        # Plausible, affordable, but the certificate is for a much better policy.
        ans["lottery"] = record(reference())
        with self.assertRaises(ArithmeticError):
            auditor.assess(ans)
