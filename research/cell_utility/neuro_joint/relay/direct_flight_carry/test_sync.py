import random
import unittest
from ..direct_flight_witness.price import publish
from .experiment import sync


class Sender:
    def __init__(self, items):
        self.items = items

    def proposals(self, previous, gate):
        return self.items


class Sync(unittest.TestCase):
    def test_random(self):
        rng = random.Random(927)
        for seq in range(1, 145):
            base = rng.getrandbits(384)
            local = [base ^ rng.getrandbits(384) if seq % 3 else base for _ in range(8)]
            old = {j: 50 for j in range(40)}
            pair = [{k: rng.randrange(50) for k in rng.sample(range(384), rng.choice((0, 1, 3, 81, 384)))}
                    if seq % 12 else {} for _ in range(8)]
            ref = publish([Sender(v) for v in pair], old, True, False)
            first = sync("count_gate", seq, base, local, pair, old, False)
            second = sync("omit_gate", seq, base, local, pair, old, True)
            self.assertEqual(first[:2], second[:2])
            self.assertEqual(first[1], ref[0])
            self.assertEqual(first[2][4:7], second[2][4:7])
            self.assertEqual(first[2][2:4], list(ref[1:]) if seq % 12 else [0, 0])
            for lane in range(2):
                a = first[2][lane]-second[2][lane]
                self.assertEqual(a, first[2][lane+2]-second[2][lane+2])
                self.assertGreaterEqual(a, 7 if seq % 12 else 0)

    def test_daily_close(self):
        proposals = [{}, {}, {0: 1}, {}, {}, {}, {}, {}]
        self.assertRaises(ValueError, sync, "omit_gate", 12, 1, [1]*8, proposals, {}, False)
        self.assertRaises(ValueError, sync, "local", 11, 1, [1]*8, proposals, {}, False)
