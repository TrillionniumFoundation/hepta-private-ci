from unittest import TestCase

import numpy as np

from ..direct_line.fit import gaps
from ..direct_line.solver import METHODS,PRIMARY,solve
from ..direct_native.test_native import oracle
from ..direct_pcg.solver import partition
from ..direct_shards.fit import solve_model,stats
from ..direct_shards.wire import N
from .adapter import Packed,kept
from .bench import benchmark
from .checks import validate


def guarded(*args):
    return 100 if not 16<=args[5]<=16*512 else oracle(*args)


class Conversion(TestCase):
    def test_dual(self):
        self.assertEqual(validate(guarded),dict(matrix_cases=30,rejected=5,old_stopped=[0,513],
                                               vector_fallback=True))

    def test_heights(self):
        a = np.eye(2,N,dtype="<f4")
        y = np.zeros(2)
        item = Packed(a,y,guarded)
        with self.assertRaises(ValueError):
            item.gradient(([1],0))
        with self.assertRaises(ValueError):
            item.residual(np.ones(N+1))
        size = kept([item])
        self.assertGreater(size,item.cost["retained_bytes"])
        item.fallback()
        self.assertGreater(kept([item]),size)

    def test_identity(self):
        rng = np.random.default_rng(923445)
        x = np.zeros((40,N-1),"<f4")
        x[:,:64] = rng.integers(0,2,(len(x),64))
        x[:,64:72] = rng.uniform(-.25,.25,(len(x),8))
        y = rng.integers(0,2,len(x)).astype("<f4")
        rows = partition(x,y,np.repeat(np.arange(8),5))
        center = solve_model(stats(x,y))[0]
        pair,record,_ = solve(rows,13580,*METHODS[PRIMARY])
        record.update(gaps(rows,pair[-1],center))
        expected = dict(variants={PRIMARY:record},cap=13580)
        report,_ = benchmark(rows,1,center,expected,pair[-1],dict(c=guarded,hia=guarded))
        self.assertEqual(report["steps"],1)
        self.assertEqual(report["max_owner"],5)
        self.assertEqual(len(report["methods"]),5)
        for row in report["methods"].values():
            self.assertEqual((row["residuals"],row["gradients"]),(24,8))
