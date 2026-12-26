from io import BytesIO
from itertools import product
from random import Random
import unittest

from .bits import shortest, arithmetic, Decode
from ...telemetry.coder import distribution
from ..codec import pack


class Prefix(unittest.TestCase):
    def test_intervals(self):
        for precision in range(8):
            for a in range(1 << precision):
                for b in range(a+1, (1 << precision)+1):
                    start, size = shortest(a, b-a, precision)
                    self.assertGreaterEqual(start << (precision-size), a)
                    self.assertLessEqual((start+1) << (precision-size), b)
                    for k in range(precision-size+1, precision+1):
                        self.assertGreater(((-(-a >> k))+1) << k, b)

    def check(self, labels, masses, guesses, use_arithmetic):
        raw, stats = arithmetic(labels, masses) if use_arithmetic else pack(labels, guesses)
        stream = BytesIO(raw+b"\xfe\xff")
        decode = Decode(stream.read, len(labels), use_arithmetic)
        restored = [decode.next(p, m) for p, m in zip(guesses, masses)]
        decode.stream.finish()
        self.assertEqual(restored, list(labels))
        self.assertEqual(decode.stream.used, stats["bits"])
        self.assertEqual(stream.read(), b"\xfe\xff")
        return raw

    def test_every_word(self):
        for n in range(5):
            for interval in (True, False):
                packets = set()
                mass = [distribution([10000 if i == j else 1 for i in range(7)]) for j in range(n)]
                for values in product(range(7), repeat=n):
                    raw = self.check(values, mass, list(range(n)), interval)
                    packets.add(raw)
                self.assertEqual(len(packets), 7**n)
                ordered = sorted(packets)
                self.assertFalse(any(v.startswith(u) for u, v in zip(ordered, ordered[1:])))

    def test_deeper(self):
        rng = Random(11214)
        for n in (13, 78, 1024):
            for mode in (True, False):
                for span in (2, 7, 30):
                    labels = [rng.randint(0, 6) for _ in range(n)]
                    guesses = [y if rng.randrange(span) else (y+1) % 7 for y in labels]
                    masses = [distribution([span*int(p == i)+1 for i in range(7)]) for p in guesses]
                    self.check(labels, masses, guesses, mode)
                self.check([2]*n, [distribution([int(i == 2) for i in range(7)])]*n, [2]*n, mode)
