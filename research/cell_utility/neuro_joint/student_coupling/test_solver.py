"""Proof checks independent of the B simulator and its evaluation."""
from copy import deepcopy
from fractions import Fraction as F
from itertools import product
import json
import unittest
from unittest.mock import patch

from . import solver as opt, train

s = opt.s
LABELS = (3, 5, 6, 4)
PRIOR = (1, 3, 1, 1)


class TestSolver(unittest.TestCase):
    def test_marginal_witness(self):
        for d in (1, 2, 3):
            for j, seq in enumerate(opt.scenarios(d)):
                w = tuple(int(i == j) for i in range(3**d))
                lo, hi, _, _ = opt.worst(d, w)
                self.assertEqual(lo, hi)
                self.assertEqual(lo, min(s.FIRST[k] for k in seq))
                self.assertGreater(lo, s.LIMIT)

    def test_full_single_question_pricing(self):
        leaves = [s.Node(a) for a in (-1, *LABELS)]
        policies = leaves + [s.question(m, a, b)
                             for m, a, b in product(s.c.MASKS, leaves, leaves)]
        p = opt.Price(LABELS, PRIOR, 1)
        y = [(5 + i**3 % 37) * 1_000_000 for i in range(p.width)]
        def direct(t):
            w = sum(opt.risks(t, LABELS, 1), ())
            return opt.utility(t, LABELS, PRIOR) - opt.dot(w, y) / p.scale
        self.assertEqual(max(map(direct, policies)), p.maximize(y)[0])

    def test_any_mistaken_sequence_can_be_heavy(self):
        # Two correct replies and one error all can be assigned mass 1/20 simultaneously.
        tree = s.question(1, s.Node(), s.question(1, s.Node(), s.question(1, s.Node(5), s.Node())))
        w = opt.risks(tree, LABELS, 3)[0]
        self.assertEqual(sum(w), 1)
        self.assertEqual(opt.worst(3, w)[0], F(1, 20))
        self.assertEqual(s.audit(tree, 0, 3, "independent")["risk"], F(289, 8000))

    def test_aggregate_exposure_changes_with_revelation(self):
        # Route the same erroneous terminal action via mutually incompatible error times.
        a = s.question(1, s.Node(5), s.Node())
        b = s.question(1, s.Node(), s.question(1, s.Node(5), s.Node()))
        # With intent 0 and a strict first-error rule, disjoint errors are simultaneously possible.
        mix = {a: F(1, 2), b: F(1, 2)}
        self.assertEqual(opt.worst(2, opt.mixture_risk(mix, LABELS, 2, 0))[0], F(1, 20))
        # If both policies require a first error but disagree on the second symbol,
        # one fixed environment cannot spend its full first-error mass twice.
        x = s.question(1, s.question(1, s.Node(), s.Node(5)), s.Node())
        y = s.question(1, s.question(1, s.Node(5), s.Node()), s.Node())
        mix = {x: F(1, 2), y: F(1, 2)}
        self.assertEqual(opt.worst(2, opt.mixture_risk(mix, LABELS, 2, 0))[1], F(1, 40))
        for t in (x, y):
            self.assertEqual(opt.worst(2, opt.risks(t, LABELS, 2)[0])[0], F(1, 20))

    def test_optimization_certificate(self):
        p = opt.Price(LABELS, PRIOR, 3)
        mix, prices, _, safe, _ = opt.solve(p)
        value = sum(x * opt.utility(t, LABELS, PRIOR) for t, x in mix.items())
        self.assertGreater(value, opt.utility(safe, LABELS, PRIOR))
        self.assertTrue(0 <= p.upper(prices)[0] - value <= F(1, 10**6))
        for g in opt.GOALS:
            self.assertLessEqual(opt.worst(3, opt.mixture_risk(mix, LABELS, 3, g))[1], s.LIMIT)

    def test_exact_audit_accepts_only_valid_witness(self):
        lock = json.loads((train.HERE/"lock.json").read_bytes())
        with patch.object(opt, "lp", side_effect=AssertionError("LP used")):
            plans, result = train.audit(lock)
            self.assertEqual(result, lock["accuracy"])
            self.assertEqual(len(plans), 16)
            broken = deepcopy(lock)
            next(iter(broken["bank"].values()))[0][0][1] = "2"
            with self.assertRaises(ArithmeticError):
                train.audit(broken)
            broken = deepcopy(lock)
            broken["contexts"]["0,0"]["certificates"]["mix3"]["upper"] = "0"
            with self.assertRaises(ArithmeticError):
                train.audit(broken)
