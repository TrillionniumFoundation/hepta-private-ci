import unittest
from itertools import product
from tempfile import TemporaryDirectory
from .interface import Path,build,ct
from .machine import HORIZONS,automaton,frame,step,strong
from .replay import replay


class Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.ops,_,_ = build(Path(cls.tmp.name))

    def check_one(self,req,status,expected=b"\xff"*3):
        for name in ("hia","c"):
            out = ct.create_string_buffer(b"\xff"*3,3)
            self.assertEqual(self.ops[name](req,len(req),out,3),status)
            self.assertEqual(out.raw,expected)

    def test_boundaries(self):
        for n in HORIZONS:
            for i in (0,1,n-1):
                for s in (0,4*i):
                    for tag in range(3):
                        ns,j,a = step(s,i,n,tag)
                        self.check_one(frame(s,i,n,tag),0,frame(ns,j,n,a))
            self.check_one(frame(0,n,n,0),101)
            self.check_one(frame(1,0,n,0),101)
            self.check_one(frame(0,0,n,3),101)
        for size in (0,1,2,4):
            self.check_one(bytes(size),100)
        self.check_one(b"\xff"*3,101)

    def test_equivalence(self):
        # Compare against literal future action vectors at small depths.
        for n in range(2,8):
            states,counts = automaton(n)
            for i,level in enumerate(states[:-1]):
                signatures = set()
                for s in level:
                    result = []
                    for history in product((0,1),repeat=n-1-i):
                        x = s
                        result.append(strong(i+1,x,-30))
                        for j,tag in enumerate(history,i):
                            x,_,out = step(x,j,n,tag)
                            result.append(out)
                    signatures.add(tuple(result))
                self.assertEqual(len(signatures),counts["widths"][i])

    def test_wire(self):
        for name in ("hia","c"):
            self.assertEqual(replay(self.ops[name],201,True)[0],
                             dict(bytes=21,steps=3,terminal=2,partial=0))
            self.assertEqual(replay(self.ops[name],201,interrupted=True)[0],
                             dict(bytes=3,steps=0,terminal=None,partial=2))
