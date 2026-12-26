from itertools import product
import unittest
from ..direct_flight_offer.value import ORDERS, INF, Candidate, trial
from .evidence import audit, history, collect, weigh, batch, ask, SCALE


def updates(x=INF, y=INF):
    out = [{} for _ in range(8)]
    if x != INF:
        out[1][5] = x
    if y != INF:
        out[2][5] = y
    return out


def cases(extra):
    frames = {1: updates(50), 2: updates(y=extra)}
    notices = [[] for _ in range(8)]
    notices[3] = [(10, 5, 70)]
    public, observer, private, tape, _, _, _ = history(frames)
    gift = tuple(v.get(5, INF) for v in private[2])
    visible = tuple(v.get(5, INF) for v in observer[2])
    record = Candidate(3, 10, False, gift, visible)
    old = trial([record], tape, set(), [19], False)
    return public, observer, notices, audit(frames, notices, old, False)


class Check(unittest.TestCase):
    def test_two_worlds(self):
        one, two = cases(INF), cases(60)
        self.assertEqual(one[:3], two[:3])
        self.assertEqual(one[-1]["before"], two[-1]["before"])
        x, y = one[-1]["intervals"], two[-1]["intervals"]
        self.assertEqual(x[1][0], y[1][0])
        self.assertEqual(x[1][1], [SCALE]*2)
        self.assertEqual(y[1][1], [SCALE//2]*2)
        self.assertEqual(x[2][1], [0, 0])
        self.assertEqual(y[2][1], [SCALE//2]*2)
        self.assertEqual(one[-1]["costs"][:5], [50, 65, 42, 5, 0])
        self.assertEqual(two[-1]["costs"][:5], [50, 65, 50, 5, 1])

    def test_intervals(self):
        for size in range(1, 8):
            licensed = set(range(size))
            optional = set(range(size, 7))
            bounds = weigh(licensed, optional)
            values = []
            for choices in product((False, True), repeat=len(optional)):
                true = licensed | {i for i, active in zip(sorted(optional), choices, strict=True) if active}
                values.append([ORDERS//len(true) if i in true else 0 for i in range(8)])
            self.assertEqual(bounds, [(min(row), max(row)) for row in zip(*values, strict=True)])

    def test_first_exposure_and_expiry(self):
        history1 = history({1: updates(50), 2: updates(y=60), 13: updates(y=65)})
        requests = [[(4, 5, 70), (52, 5, 70)]]+[[] for _ in range(7)]
        bounds, exact, n, cost, _, count = collect(requests, *history1[:3])
        self.assertEqual((n, cost, count), (2, 42, 0))
        self.assertEqual(bounds, [[k, k] for k in exact])
        self.assertEqual(exact[1:3], [ORDERS]*2)

    def test_receipt_cost(self):
        self.assertEqual(ask(143, 383, 70, 70), (False, 13))
        self.assertEqual(ask(1, 0, 70, 69), (True, 13))
        self.assertRaises(ValueError, ask, 12, 383, 70, 69)
        self.assertRaises(ValueError, batch, 1, [(1, 2, 3), (1, 2, 4)])
        self.assertRaises(ValueError, batch, 2, [(1, 384, 0)])
        self.assertRaises(ValueError, batch, 2, [(12, 0, 1)])
