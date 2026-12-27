from tempfile import TemporaryDirectory
from pathlib import Path
from unittest import TestCase
from random import Random
import struct
from .bench import validate,pair,Q,W,compile_loop,trial
from .native import build,Trial


class Test(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = TemporaryDirectory()
        cls.addClassCleanup(cls.directory.cleanup)
        destination = Path(cls.directory.name)
        cls.fns,_,_ = build(destination)
        cls.loop,_,_ = compile_loop(destination)

    def test_faces(self):
        edge = [(Q,0,0),(0,Q,0),(0,0,Q),(Q-1,1,0)]
        mixed = [(Q//2,Q//2,0),(0,Q//2,Q//2),(1,1,Q-2),(Q,0,0)]
        cases = []
        for d in (2,4):
            for y in range(3):
                for w in ((W-3,1,1,1),(1,1,1,W-3),(W//4,)*4):
                    for opts in (edge,mixed):
                        cases.extend(pair(w,opts,y,d))
        validate(self.fns,cases)
        rates,_ = trial(self.loop,self.fns,cases,False)
        self.assertEqual(rates["pair"]["calls"],len(cases))

    def test_malformed(self):
        vals = [W//4]*4+[Q,0,0]*4+[0,2]
        data = struct.pack("<18I",*vals)
        for fn in self.fns.values():
            for bad in (b"",data[:-1],data+b"x"):
                Trial(bad).invoke(fn,(102,()))
            Trial(data,55).invoke(fn,(102,()))
            for j,v in ((0,0),(0,2**32-1),(4,Q-1),(5,Q),(16,4),(17,3),(17,0)):
                block = list(vals)
                block[j] = v
                Trial(struct.pack("<18I",*block)).invoke(fn,(100,()))

    def test_random(self):
        rng = Random(6780)
        cases = []
        for step in range(100):
            a,b,c = sorted(rng.sample(range(1,W),3))
            w = (a,b-a,c-b,W-c)
            opts = []
            for i in range(4):
                a,b = sorted(rng.randrange(Q+1) for j in range(2))
                opts.append((a,b-a,Q-b))
            cases.extend(pair(w,opts,step%3,2+2*(step%2)))
        validate(self.fns,cases)
