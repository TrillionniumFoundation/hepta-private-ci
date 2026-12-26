from unittest import TestCase

import numpy as np

from ..direct_line.fit import gaps
from ..direct_line.solver import METHODS,PRIMARY,solve
from ..direct_native.operations import invoke
from ..direct_native.test_native import oracle
from ..direct_pcg.solver import partition
from ..direct_shards.fit import solve_model,stats
from ..direct_shards.wire import N
from .bench import benchmark
from .checks import cases
from .word import source


class Word(TestCase):
    def test_structure(self):
        for inline in (False,True):
            code = source(inline)
            self.assertEqual(code.count("buffer.load.u64.le"),5)
            self.assertEqual(code.count("buffer.store.u64.le"),2)
            self.assertEqual(code.count("buffer.load("),4)
            self.assertEqual(code.count("call("),2 if inline else 4)
            self.assertEqual("fn highword" in code,not inline)

    def test_tails(self):
        seen = set()
        for label,args,out in cases():
            if not out[0]:
                self.assertEqual(invoke(oracle,*args),out)
                seen.add(len(args[1])%8)
            else:
                self.assertEqual(args[3],out[1])
        self.assertEqual(seen,{0,2,4,6})

    def test_solver(self):
        rng = np.random.default_rng(178531)
        x = np.zeros((24,N-1),"<f4")
        x[:,:64] = rng.integers(0,2,(len(x),64))
        x[:,64:72] = rng.uniform(-.25,.25,(len(x),8))
        y = rng.integers(0,2,len(x)).astype("<f4")
        rows = partition(x,y,np.repeat(np.arange(8),3))
        center = solve_model(stats(x,y))[0]
        pair,record,_ = solve(rows,13580,*METHODS[PRIMARY])
        record.update(gaps(rows,pair[-1],center))
        expected = dict(variants={PRIMARY:record},cap=13580)
        calls = dict.fromkeys(("hia","c","word","inline"),oracle)
        report,clocks = benchmark(rows,1,center,expected,pair[-1],calls)
        self.assertEqual(report["steps"],1)
        self.assertEqual(len(report["methods"]),5)
        for times in clocks.values():
            for p in times["pairs"]:
                self.assertTrue(all(t["cpu_with_audit"]>0 for t in p.values()))
