import ctypes
from unittest import TestCase

import numpy as np

from ..direct_line.fit import gaps
from ..direct_line.solver import METHODS,PRIMARY,solve
from ..direct_pcg.solver import partition
from ..direct_shards.fit import solve_model,stats
from ..direct_shards.wire import N
from .bench import benchmark
from .checks import fallback,good
from .operations import END,PAIR,LIMIT,layout,unpack,vector


def oracle(ends,el,pairs,dl,arguments,vl,output,ol):
    values = unpack(arguments)
    result = []
    cursor = 0
    for end, in END.iter_unpack(ends):
        row = 0
        for _ in range(cursor,end):
            i,v = PAIR.unpack_from(pairs,PAIR.size*cursor)
            row += values[i]*v
            cursor += 1
        result.append(row)
    raw = vector(result)
    if (len(ends),len(pairs),len(arguments),len(raw))!=(el,dl,vl,ol):
        raise ValueError("length")
    ctypes.memmove(output,raw,len(raw))
    return 0


class Kernel(TestCase):
    def test_exact_layout(self):
        for rows,x in good():
            offsets,data,largest = layout(rows)
            self.assertEqual(len(offsets),4*len(rows))
            self.assertEqual(len(data),10*sum(map(len,rows)))
            self.assertLess(largest*max(map(abs,x)),LIMIT)
            self.assertEqual(unpack(vector(x)),x)
        self.assertIsNone(layout([[(0,2**63)]]))
        self.assertIsNone(layout([[]]*513))
        self.assertIsNone(layout([[(0,1)]*66049]))
        self.assertEqual(unpack(vector([-LIMIT,LIMIT-1])),[-LIMIT,LIMIT-1])

    def test_fallback(self):
        fallback(oracle)

    def test_protocol(self):
        rng = np.random.default_rng(3192412)
        x = np.zeros((24,N-1),"<f4")
        x[:,:64] = rng.integers(0,2,(24,64))
        x[:,64:72] = rng.uniform(-.25,.25,(24,8))
        y = rng.integers(0,2,len(x)).astype("<f4")
        rows = partition(x,y,np.repeat(np.arange(8),3))
        center = solve_model(stats(x,y))[0]
        pair,record,_ = solve(rows,13580,*METHODS[PRIMARY])
        record.update(gaps(rows,pair[-1],center))
        expected = dict(variants={PRIMARY:record},cap=13580)
        report,_ = benchmark(rows,1,center,expected,pair[-1],dict(c=oracle,hia=oracle))
        self.assertEqual(report["steps"],1)
        self.assertEqual(report["methods"]["hia"]["residuals"],24)
        self.assertEqual(report["methods"]["hia"]["gradients"],8)
