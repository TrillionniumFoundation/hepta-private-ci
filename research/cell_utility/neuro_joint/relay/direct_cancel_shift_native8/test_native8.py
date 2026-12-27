from tempfile import TemporaryDirectory
from pathlib import Path
from random import Random
from unittest import TestCase
from struct import pack
from ..direct_cancel_wealth_native18.native import Trial
from ..direct_cancel_wealth_native18.bench import compile_loop
from ..direct_cancel_shift8.rows import Posterior,Z,Q
from .bench import trial,visit
from .kernels import build


class Test(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        path = Path(cls.tmp.name)
        cls.fns,_,_ = build(path)
        cls.loop,_,_ = compile_loop(path)

    def test_limits(self):
        rows = []
        for counts in (Z,(3320,0,0),(0,3320,0),(0,0,3320),(1,1,1)):
            for cap in (8,32,0):
                for d in ((5552,0,0),(0,0,5552),(1,5551,0)):
                    r = Posterior(counts,cap)
                    for v in (Z,d,Z):
                        rows.append(visit(r,v))
        for data,values in rows:
            for fn in self.fns.values():
                Trial(data).invoke(fn,(0,values))
        receipt,_ = trial(self.loop,self.fns,dict(check=rows),False)
        self.assertEqual(receipt["check"]["rows"],len(rows))

    def test_random(self):
        rng = Random(713)
        for step in range(100):
            n = rng.randrange(1,3321)
            a,b = sorted(rng.sample(range(n+1),2))
            r = Posterior((a,b-a,n-b),[8,0,32][step%3])
            for _ in range(2):
                frame,values = visit(r,tuple(rng.randrange(800) for k in range(3)))
                for fn in self.fns.values():
                    Trial(frame).invoke(fn,(0,values))

    def test_invalid(self):
        def frame(*v):
            return pack("<8I",*v)
        good = frame(3,3,3,9,3,1,0,0)
        for fn in self.fns.values():
            for data in (b"",good[:-1],good+b"x"):
                Trial(data).invoke(fn,(102,()))
            Trial(good,55).invoke(fn,(102,()))
            for v in ((0,4,5,9,3,0,0,0),(2,3,3,9,3,0,0,0),(3,3,3,9,0,0,0,0),
                      (3,3,3,9,3324,0,0,0),(3,3,4,10,3,0,0,0),(3,3,3,9,3,5553,0,0),
                      (3,3,3,9,3,2**32-1,2**32-1,2**32-1),(3,3,6,12,3,5552,0,0)):
                Trial(frame(*v)).invoke(fn,(100,()))
