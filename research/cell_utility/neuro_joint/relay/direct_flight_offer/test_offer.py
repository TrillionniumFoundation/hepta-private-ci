import unittest
from .value import (Candidate, INF, ALL, choose, delivery, drop, payoff, trial, ORDERS, enumerate_orders)


def offers(**quotes):
    return tuple(quotes.get(f"x{i}", INF) for i in range(8))


def updates(**quotes):
    values = offers(**quotes)
    return [{5: x} if x != INF else {} for x in values]


class Coalition(unittest.TestCase):
    def test_suppressed_replacement(self):
        # Publisher 2 saw an affordable price after 1 set a lower public price.
        events = [Candidate(6, 10, False, offers(x1=50, x2=60), offers(x1=50))]
        tape = [(0, updates(x1=50)), (0, updates(x2=60)), (0, updates(x3=45))]
        self.assertEqual(drop(events, 1)[:7], [0, 0, 1, 0, 0, 0, 1])
        self.assertEqual(delivery(tape, ALL), (12, 72))
        self.assertEqual(delivery(tape, 1 << 2), (6, 36))
        result = trial(events, tape, set(), [19], False)
        self.assertEqual(result, trial(events, tape, set(), [19], True))
        self.assertEqual([v[0] for v in result["shares"]], [0, ORDERS//2, ORDERS//2]+[0]*5)
        self.assertLess(result["shares"][3][2], 0)
        self.assertEqual(enumerate_orders(result["values"]), [v[:3] for v in result["shares"]])

    def test_budget_replacement(self):
        first = Candidate(4, 1, False, offers(x0=1), offers(x0=1))
        second = Candidate(4, 3, True, offers(), offers())
        events = [first, second]
        self.assertEqual(choose(events, ALL), {4: 0})
        self.assertEqual(choose(events, ALL ^ 1), {4: 1})
        self.assertEqual(drop(events, 0)[4:6], [1, 1])
        self.assertRaises(ValueError, payoff, events, set(), [19], [], 0, False)

    def test_equal_alternative(self):
        both = offers(x0=12, x4=12)
        event = Candidate(2, 12, False, both, both)
        self.assertEqual(drop([event], 4)[:4], [0, 1, 0, 0])
        self.assertEqual(delivery([(0, updates(x1=30)), (0, updates(x1=45))], ALL), (6, 36))
        self.assertEqual(delivery([(0, updates(x1=30)), (1, updates(x1=45))], ALL), (12, 72))
