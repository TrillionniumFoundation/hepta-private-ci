from itertools import product
from random import Random
import unittest

from ..telemetry.model import directory, requests
from .online import MODES, run, winners, seed


class Updates(unittest.TestCase):
    def test_synthetic(self):
        rng = Random(347668)
        def batch():
            return tuple((rng.choice((2, 2, 5, 13)), rng.randrange(7)) for _ in range(rng.randrange(1, 7)))
        stream = tuple(tuple(tuple(batch() for _ in range(rng.randrange(5))) for _ in range(4)) for _ in range(8))
        bags = [winners(stream[a:a+1]) for a in range(3)]
        self.assertEqual(len(seed(bags)), 112*7)
        skeleton = tuple(requests(directory(stream)))
        for mode in (*MODES, "late"):
            source = bags if mode == "LL" else ()
            sender = run(stream, mode, source)
            reader = run(skeleton, mode, source, packets=sender[1])
            self.assertEqual(sender, reader)
            if mode not in ("KT", "KTLL"):
                reverse = run(stream, mode, source, flip=True)
                self.assertEqual(sender[0], reverse[0])
                self.assertEqual(sender[4], reverse[4])

    def test_bound(self):
        for length in (1, 2, 5, 7):
            for labels in product(range(2), repeat=length):
                stream = tuple(((((1, y),)*r,),) for y, r in zip(labels, range(1, length+1)))
                for mode in ("D", "late", "LL"):
                    bags = (winners(stream[:1]),)*3 if mode == "LL" else ()
                    row = run(stream, mode, bags)[0]
                    self.assertLessEqual(row["wrong"], row["upper"])

    def test_change(self):
        stable = tuple(((((1, y),),),) for y in [2]*20+[3]*16)
        self.assertLessEqual(run(stable, "D")[0]["wrong"], 4)
        self.assertGreaterEqual(run(stable, "count")[0]["wrong"], 16)
