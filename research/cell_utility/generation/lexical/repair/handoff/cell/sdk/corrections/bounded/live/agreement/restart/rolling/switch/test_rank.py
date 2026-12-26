import asyncio
from math import gcd
import os
from random import Random
from tempfile import gettempdir
import unittest
from unittest.mock import patch

from host.native_cell.exercise import offline
from . import rank as r, short
from .rank_replay import channels


class Ordinals(unittest.TestCase):
    def test_exact_sizes(self):
        self.assertEqual((r.TOTAL[19], r.AB, r.CD), (119, 3057, 20598657317))
        self.assertEqual(r.SIZE, 7493441354750211)
        self.assertEqual((r.SIZE-1).bit_length(), 53)
        for n in [-1, r.SIZE]:
            with self.assertRaises(ValueError):
                r.unrank(n)

    def test_every_probability(self):
        # Build the list in independent numerator order and test every Q24 inverse.
        n = 0
        for d in range(2,1074):
            for p in range(1,d):
                if gcd(p,d) == 1:
                    q = (2*p*(1<<24)+d)//(2*d)
                    self.assertEqual(r.fraction(q),(p,d))
                    n += 1
            self.assertEqual(n,r.TOTAL[d])

    def test_pairs(self):
        for i in range(r.AB):
            x,y = map(r.fraction,r.split(i,21))
            self.assertEqual(r.double(x,y,21),i)
        rng = Random(7031)
        for n in [0,1,r.CD-1,r.CD,r.SIZE-2,r.SIZE-1]+[rng.randrange(r.SIZE) for _ in range(5000)]:
            q = r.unrank(n)
            self.assertEqual(r.rank(q),n)
            prefix = b"B\x83\x01L\x00"
            raw = prefix + b"".join(part.to_bytes(3,"big") for part in q)
            packed = r.pack(raw)
            self.assertEqual(r.unpack(packed),raw)
            self.assertEqual(len(raw)-len(packed),8)

    def test_fallback(self):
        raw = b"B\x07B\x00"+b"\0\0\1"*5
        self.assertEqual(r.pack(raw),raw)
        self.assertEqual(r.unpack(raw),raw)
        short = b"B\x07B\x20"
        self.assertEqual(r.pack(short),short)
        self.assertEqual(r.unpack(short),short)
        with self.assertRaises(ValueError):
            r.unpack(b"B\x07B\x40"+r.SIZE.to_bytes(7,"big"))


@unittest.skipUnless(os.environ.get("SWITCH_SYNTHETIC_TEST") == "1","explicit synthetic SDK test")
class Live(unittest.TestCase):
    def test_all(self):
        teacher = dict(gpt=((), (1,))*8, claude=((1,2,1),)*8)
        tasks = [[[(2,),(), (1,), (2,1)]],[[(2,), (1,)]],[[(),(1,)]]]
        worker = os.environ["HEPTA_CELL_BIN"]
        gettempdir()
        with offline(), patch.object(short,"channels",channels):
            data = asyncio.run(short.paired("airline",worker,teacher,tasks))
        for name, n in (("prior",3),("full",8)):
            p = data[name]["costs"]
            meter = p["rank"]["receiver"]["encoder"]
            self.assertEqual(meter["changed"],n)
            self.assertEqual(meter["saved"],8*n)
            self.assertEqual(p["rank"]["receiver"]["stats"],p["cached"]["receiver"]["stats"])
        self.assertTrue(data["check"]["controls"]["pending_cancelled"])
