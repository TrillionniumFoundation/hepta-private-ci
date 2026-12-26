from unittest import TestCase

import numpy as np

from ..direct_line.dyadic import prepare
from ..direct_pcg.solver import partition
from ..direct_roots.search import rotation as baseline
from ..direct_shards.fit import solve_model,stats
from ..direct_shards.wire import N
from .audit import schema
from .metric import K,METHODS,PRIMARY,blocks,proxy
from .search import rotation


class Prior(TestCase):
    def test_structure(self):
        seen = set()
        for name in METHODS[2:]:
            chains,exclusive = blocks(name)
            self.assertEqual((len(chains),len(exclusive)),(8,8))
            ids = np.concatenate([*chains,exclusive])
            self.assertEqual(len(set(ids)),48)
            self.assertNotIn(0,ids)
            seen.add(tuple(ids))
        self.assertEqual(len(seen),4)

    def test_second_moments(self):
        d = np.zeros(K)
        d[0] = 100
        d[9:14] = 95,90,40,10,5
        d[49:53] = 40,25,20,10
        a,cut,norm = proxy(d,100,blocks(PRIMARY))
        self.assertTrue(np.array_equal(np.diag(a),d))
        self.assertEqual((cut,norm),(0,0))
        self.assertAlmostEqual(a[9,12],10.)
        self.assertAlmostEqual(a[0,9],95.)
        self.assertAlmostEqual(a[10,49],36.)
        self.assertEqual(a[49,50],0.)
        self.assertGreater(np.linalg.eigvalsh(a)[0],-1e-10)
        b,cut,norm = proxy(np.full(K,101.),100,blocks(PRIMARY))
        self.assertEqual((cut,norm),(K,1))
        self.assertGreater(np.linalg.eigvalsh(b)[0],-1e-10)
        with self.assertRaises(ValueError):
            proxy(-d,100,blocks(PRIMARY))

    def test_replay(self):
        rng = np.random.default_rng(220149)
        x = np.zeros((48,N-1),"<f4")
        x[:,:64] = rng.integers(0,2,(len(x),64))
        chains,exclusive = blocks(PRIMARY)
        for chain in chains:
            x[:,chain-1] = np.minimum.accumulate(x[:,chain-1],axis=1)
        x[:,exclusive-1] = np.eye(8)[rng.integers(0,8,len(x))]
        x[:,64:72] = rng.uniform(-.25,.25,(len(x),8))
        y = rng.integers(0,2,len(x)).astype("<f4")
        rows = partition(x,y,np.repeat(np.arange(8),6))
        center = solve_model(stats(x,y))[0]
        integer = [prepare(a,v) for a,v in rows]
        cap = 19425
        prior,expected = {},{}
        frozen,_ = baseline(rows,integer,cap,0,center,prior,"arm",expected)
        models,steps,observed = {},{},{}
        result,_ = rotation(rows,integer,cap,0,center,models,"arm",steps,
                            frozen,prior,expected,observed)
        self.assertEqual(result["spent"],cap)
        self.assertEqual(set(result["variants"]),set(METHODS))
        self.assertEqual(len(observed),6)
        for k,r in observed.items():
            self.assertGreaterEqual(r[5],1.)
            self.assertEqual(len(steps[k]),2)
        rows[0][0][0,9:11] = 0.,1.
        with self.assertRaises(ValueError):
            schema(rows)
