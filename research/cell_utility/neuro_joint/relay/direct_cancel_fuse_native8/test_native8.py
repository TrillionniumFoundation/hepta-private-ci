from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from ..direct_cancel_wealth_native18.bench import compile_loop
from ..direct_cancel_wealth_native18.native import Trial
from ..direct_cancel_hedge8.blend import reports
from .bench import trial,FRAME,reference
from .kernels import build


class TestNative(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        folder = Path(cls.temp.name)
        cls.fns,_,_ = build(folder)
        cls.lib,_,_ = compile_loop(folder)

    def test_valid(self):
        rows = []
        for t,m in ((0,0),(8,56),(5,1),(1,55),(8,0),(0,56)):
            for c in (0,t):
                for d in (0,m):
                    for s in (1,2):
                        row = (7,t,c,m,d,s)
                        rows.append(row)
                        def counts(y,n):
                            return (y,n-y,0) if s==1 else (y,0,n-y)
                        exact = reports(counts(7,8),counts(c,t),counts(d,m),m)[-1]
                        result = reference(*row)
                        self.assertEqual(result[:3],exact)
                        for fn in self.fns.values():
                            Trial(FRAME.pack(*row),64).invoke(fn,(0,result))
        trial(self.lib,self.fns,rows,False)

    def test_errors(self):
        ok = (4,0,0,0,0,2)
        raw = FRAME.pack(*ok)
        self.assertEqual(len(raw),24)
        for fn in self.fns.values():
            for data in (b"",raw[:-1],raw+b"X"):
                Trial(data).invoke(fn,(102,()))
            Trial(raw,55).invoke(fn,(102,()))
            for i,bad in enumerate(((0,3,5,8),(9,),(1,),(57,),(1,),(0,3))):
                for v in (*bad,2**32-1):
                    invalid = list(ok)
                    invalid[i] = v
                    Trial(FRAME.pack(*invalid)).invoke(fn,(100,()))
