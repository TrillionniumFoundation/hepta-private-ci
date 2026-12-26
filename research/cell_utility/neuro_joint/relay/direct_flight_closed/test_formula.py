from math import factorial
from random import Random
import unittest

from ..direct_flight_carry.codec import prefix
from ..direct_flight_offer.value import Candidate, trial, INF, ORDERS
from .formula import BITS, SLOTS, direct, legal_pairs, share, residual


def offers(**kwargs):
    return tuple(kwargs.get(f"i{i}", INF) for i in range(8))


def updates(n=1, **kwargs):
    return [{k: y for k in range(n)} if y < INF else {} for y in offers(**kwargs)]


def exhaustive():
    weights = [factorial(s.bit_count())*factorial(7-s.bit_count()) for s in range(255)]
    rows = [[(s, s | f, weights[s]) for s in range(255) if not s & f] for f in BITS]
    pairs = legal_pairs()
    if len(pairs) != 6305:
        raise ValueError("missing legal pair")
    for a, b in pairs:
        table = [int(bool(a & s) and not b & s) for s in range(256)]
        original = tuple(sum((table[t]-table[s])*w for s, t, w in row) for row in rows)
        if original != share(a, b):
            raise ValueError("predecessor sum")
    return len(pairs)


class Closed(unittest.TestCase):
    def check_all(self, tape, events=()):
        out = direct(events, tape)
        old = trial(events, tape, set(), [19]*len(events), False)
        for s, row in enumerate(old["values"]):
            self.assertEqual(out.value(s), [*row[:3], row[-1]])
        self.assertEqual(out.collapsed(), [v[:3] for v in old["shares"]])
        for i, f in enumerate(BITS):
            for j in (1, 2):
                table = old["values"]
                total = sum((table[s | f][j]-table[s][j])*factorial(s.bit_count())*factorial(7-s.bit_count())
                            for s in range(256) if not s & f)
                self.assertEqual(out.shares[i][j], total)
        return out

    def test_signed_basis(self):
        self.assertEqual(exhaustive(), 6305)
        self.assertEqual(share(4, 1), (-ORDERS//2, 0, ORDERS//2, 0, 0, 0, 0, 0))
        for args in ((0, 0), (0, 1), (8, 8), (256, 0), (1, 256), (-1, 0), (1, -2)):
            self.assertRaises(ValueError, share, *args)

    def test_suppressed_later_and_new_date(self):
        event = Candidate(6, 10, False, offers(i1=50, i2=60), offers(i1=50))
        tape = [(0, updates(i1=50)), (0, updates(i2=60)), (0, updates(i3=45)),
                (0, updates(i0=40, i2=40, i4=42)), (1, updates(i2=55))]
        self.check_all(tape, [event])
        self.assertRaises(ValueError, direct, [event, event], tape)
        self.assertRaises(ValueError, direct, [], tape + [(1, updates(i2=55))])
        self.assertRaises(ValueError, direct, [], tape + [(0, updates(i2=30))])

    def test_ties_and_inactive_receivers(self):
        tape = [(0, updates(i0=40, i1=40, i2=45))]
        out = self.check_all(tape)
        self.assertEqual(out.value(1), [0, 0, 42, -42])
        self.assertEqual(out.value(7), [0, 12, 36, -48])
        self.assertEqual(out.value(6), [0, 12, 36, -48])
        self.check_all([])

    def test_packing(self):
        for n in range(SLOTS+1):
            self.assertEqual(residual(n)+6*n, len(prefix(dict.fromkeys(range(n), 1))))
        out = self.check_all([(0, updates(3, i1=1))])
        self.assertEqual(out.value(255), [0, 17, 102, -119])
        self.assertEqual(out.stats[5:], [1, 2, 1, 1, 6])
        out = self.check_all([(0, updates(4, i1=1))])
        self.assertEqual(out.stats[5:], [1, 2, 0, 0, 0])

    def test_hidden_discount(self):
        first = updates(3, i2=1)
        before = [(0, [{k: row[k]} if k in row else {} for row in first]) for k in range(3)]
        out = self.check_all(before+[(0, updates(3, i1=2))])
        self.assertEqual(out.value(255)[-1], -126)
        self.assertEqual(out.value(2)[-1], -119)
        self.assertEqual(out.stats[5:], [1, 4, 1, 0, 0])

    def test_multiway(self):
        rng = Random(42)
        tape = []
        for t in range(5):
            rows = [{k: 100-t*10+rng.randrange(4) for k in range(7) if rng.random() < .4}
                    for _ in BITS]
            tape.append((0, rows))
        self.check_all(tape)
