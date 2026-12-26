import copy
from fractions import Fraction as F
from itertools import permutations
import json
import unittest
from unittest.mock import patch

from . import solver as m, train


class Budget(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lock = json.loads((train.HERE/"lock.json").read_bytes())
        cls.table = m.compile_prices(cls.lock["bank"])

    def test_reconstruct_no_optimizer(self):
        with patch.object(m, "solve", side_effect=AssertionError), \
                patch.object(m.opt, "worst", side_effect=AssertionError):
            self.assertEqual(train.build(self.lock), self.lock)

    def test_tamper_fails(self):
        p = m.problem((1,1,0), -1, self.table)
        rec = self.lock["certificates"]["1,1,0,-1"]
        for field, bad in [("dual", [[0,"0"], [1,"0"]]), ("x", ["1", "1"]),
                           ("shared", "1"), ("gains", ["0", "0"])]:
            altered = copy.deepcopy(rec)
            altered[field] = bad
            with self.assertRaises(ArithmeticError):
                m.certificate(p, altered)

    def test_all_orders(self):
        count = 0
        for c, cue in m.contexts():
            order = tuple(i for i,n in enumerate(c) for _ in range(n))
            rec = self.lock["certificates"][m.code(c, cue)]
            plans = m.route(c, cue, self.lock["certificates"])
            for arm, x in plans.items():
                worst = max(m.P * x[order[i]] * self.table[order[i], cue][2][g, True] +
                            m.E * x[order[j]] * self.table[order[j], cue][2][g, False]
                            for i,j in permutations(range(len(order)), 2) for g in m.GOALS)
                self.assertEqual(str(worst), rec["worst"][arm])
                if arm != "full":
                    self.assertLessEqual(worst, m.s.LIMIT)
            count += rec["constraints"]
        self.assertEqual(count, 1800)
        self.assertEqual(self.lock["comparison"]["full"]["violations"], 68)

    def test_no_distinct_target_in_same_class(self):
        rows = m.problem((1,1,0), 1, self.table)
        single = m.problem((1,0,1), 1, self.table)
        both = m.problem((2,0,0), 1, self.table)
        self.assertEqual((rows[3], single[3], both[3]), (8, 8, 4))
        self.assertEqual(m.fixed(single[2], single[1])["shared"][0], 1)
        self.assertEqual(m.fixed(both[2], both[1])["shared"][0], F(4,7))

    def test_asymmetry_helps_in_the_prior(self):
        z = self.lock["certificates"]["1,1,0,-1"]
        self.assertEqual(z["x"], ["1", "5/17"])
        self.assertEqual(z["shared"], "10/13")
        self.assertGreater(F(z["net"]["classes"]), F(z["net"]["shared"]))
