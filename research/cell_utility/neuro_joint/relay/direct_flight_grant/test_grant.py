from dataclasses import replace
import unittest

from ..direct_flight_closed.test_formula import updates
from ..direct_flight_offer.value import Candidate, trial
from ..direct_flight_closed.test_formula import offers
from .grant import visible, Right, Session, run, funds, NONE
from .study import compare


def disputed():
    return Right(10, 3, 2, 70, ((1, 1, 60), (2, 2, 50)))


class Grants(unittest.TestCase):
    def test_refusal(self):
        e = disputed()
        for policy in ("first","history"):
            s = Session(policy, 4)
            self.assertEqual(s.reserve(e), 2)
            self.assertRaises(ValueError, s.reserve, e)
            self.assertRaises(ValueError, s.reserve, replace(e, slot=3))
            self.assertRaises(ValueError, s.reserve, replace(e, buyer=4))
            self.assertRaises(ValueError, s.settle, replace(e, price=71), True)
            s.settle(e, True)
            self.assertRaises(ValueError, s.settle, e, True)
            self.assertEqual(s.wins[2], 1)
            self.assertEqual(s.charges, [13,26,5,5])
            refused = Session(policy, 0)
            self.assertEqual(refused.reserve(e), NONE)
            refused.settle(e, True)
            self.assertEqual(refused.charges, [13,26,0,0])
            denied = Session(policy, buyers=0)
            self.assertEqual(denied.reserve(e), NONE)
            denied.settle(e, True)
            self.assertEqual(denied.charges, [0]*4)
            self.assertEqual(sum(denied.wins), 0)

    def test_late(self):
        e = disputed()
        self.assertRaises(ValueError, Session("first").reserve, replace(e, offers=((3, 2, 40),)))
        self.assertRaises(ValueError, Session("first").reserve, replace(e, offers=((2, 3, 40),)))
        self.assertRaises(ValueError, Session("first").reserve, replace(e, offers=((2, 1, 70),)))
        frames = {t: updates() for t in range(1, 145) if t % 12}
        frames[1] = updates(i1=60)
        frames[2] = updates(i0=62, i2=50)
        frames[3] = updates(i7=20)
        buyers = [[] for _ in range(8)]
        buyers[3] = [(10, 0, 70)]
        days = visible(frames, buyers)
        self.assertEqual(days[0][0][0].offers, e.offers)
        self.assertEqual(days[0][1], (0,1,1,0,0,0,0,1))

    def test_history(self):
        # Qualification at a later publication but higher success rate in a completed date.
        a = Right(5, 6, 1, 65, ((1, 2, 50),))
        b = disputed()
        c = Right(58, 3, 2, 70, ((13, 1, 60), (14, 2, 50)))
        days = [([a,b], (0,3,2,0,0,0,0,0)), ([c], (0,1,1,0,0,0,0,0))]
        success = {a.number: True, b.number: True, c.number: False}
        self.assertEqual(run(days, success, "first")["owners"], [2,1,1])
        y = run(days, success, "history")
        self.assertEqual(y["owners"], [2,1,2])
        self.assertEqual(y["wins"], [0,1,1,0,0,0,0,0])
        self.assertEqual(funds(y, 3, 0, 0)["budget"], 17000-108)
        self.assertEqual(run(days, success | {a.number: False}, "history")["owners"], [2,1,1])

    def test_exclusive(self):
        e = disputed()
        values = offers(i1=60,i2=50)
        old = trial([Candidate(3,10,False,values,values)],
                    [(0, updates(i1=60)), (0, updates(i2=50))], set(), [19], False)
        result = compare([([e], (0,1,1,0,0,0,0,0))], {e.number:True}, old, dict(absolute=44, context=42))
        self.assertEqual(len(result["all_choices"]), 2)
        for case in result["all_choices"]:
            self.assertEqual(case["demand"], "8958")
            self.assertEqual(case["strong"], ["42", "122", "120"])
            self.assertEqual(case["funds"][1]["missing"], [0,0,0,162])
