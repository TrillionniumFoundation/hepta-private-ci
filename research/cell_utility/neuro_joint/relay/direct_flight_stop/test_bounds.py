from random import Random
import unittest
from ..direct_flight_offer.value import trial, Candidate, ORDERS
from ..direct_flight_closed.test_formula import offers, updates
from .bounds import certificate, LENGTH
from .verify import separate, verify_one, request, METHODS


class Partial(unittest.TestCase):
    def test_two_histories(self):
        notices = [[] for _ in range(8)]
        notices[3] = [(8, 0, 70)]
        for hidden in (False, True):
            frames = {1: updates(i0=50), 2: updates(i1=60) if hidden else updates(), 13: updates(i1=1)}
            actual, reports, _, reply = separate(frames, notices)
            tape = [(t//12, rows) for t, rows in frames.items()]
            event = Candidate(3, 8, False, offers(i0=50, i1=60) if hidden else offers(i0=50), offers(i0=50))
            old = trial([event], tape, set(), [19], False)
            expected = 4437 if hidden else -42
            self.assertEqual(old["shares"][1][2], expected*ORDERS)
            base, costs = certificate(actual, reports, {})
            verify_one(base, costs, old)
            self.assertEqual(base["signs"][1], "unresolved")
            if not hidden:
                first = (actual, reports, base)
            self.assertEqual(first, (actual, reports, base))
            for method in METHODS:
                order, stages = request(actual, reports, reply, method)
                self.assertIn(1, order)
                for cert, wire in stages:
                    verify_one(cert, wire, old)

    def test_seven_empty(self):
        notices = [[] for _ in range(8)]
        raw, observed, _, reply = separate({1: updates(i0=50), 2: updates()}, notices)
        for method in METHODS:
            order, stages = request(raw, observed, reply, method)
            self.assertEqual(len(order), 7)
            self.assertEqual(stages[-1][0]["charge"], 42)
        for i in range(1, 8):
            rows = [{} for _ in range(8)]
            rows[i][0] = 60
            test = trial([], [(0, updates(i0=50)), (0, rows)], set(), [], False)
            self.assertEqual(test["shares"][i][2], -21*ORDERS)
            cert, costs = certificate(raw, observed, {j: [] for j in range(1, 8) if j != i})
            verify_one(cert, costs, test)
            self.assertEqual(cert["signs"][i], "unresolved")

    def test_malformed(self):
        notices = [[] for _ in range(8)]
        raw = {1: updates(i0=10), 2: updates(i1=12)}
        self.assertRaises(ValueError, certificate, raw, notices, {})
        raw[2] = updates()
        self.assertRaises(ValueError, certificate, raw, notices, {1: [(2, 0, 9)]})
        self.assertRaises(ValueError, certificate, raw, notices, {1: [(2, 0, 11), (2, 0, 12)]})
        self.assertRaises(ValueError, certificate, {2: updates()}, notices, {})

    def test_ties_and_packing(self):
        self.assertEqual(list(LENGTH[:5]), [0, 6, 12, 17, 24])
        frames = {1: updates(3, i0=15, i3=15, i4=16), 2: updates(3, i1=15, i2=14, i5=14),
                  3: updates(4, i7=13), 13: updates(4, i7=20)}
        self.verify_path(frames)

    def test_random(self):
        rng = Random(55)
        for _ in range(8):
            frames = {}
            for t in range(1, 5):
                frames[t] = [{k: 50-3*t+rng.randrange(3) for k in range(5) if rng.random() < .3}
                             for _ in range(8)]
            self.verify_path(frames)

    def verify_path(self, frames):
        notices = [[] for _ in range(8)]
        tape = [(t//12, rows) for t, rows in frames.items()]
        previous = trial([], tape, set(), [], False)
        raw, seen, _, reply = separate(frames, notices)
        disclosures = {}
        for i in range(8):
            if i:
                disclosures[i] = reply(i)[0]
            cert, costs = certificate(raw, seen, disclosures)
            verify_one(cert, costs, previous, i == 7)
