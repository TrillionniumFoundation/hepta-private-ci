import unittest

import numpy as np

from method_data import Batch,Encoder,relation,NONE,OUT,MULTI,WIDTH,HISTORY,Q
from method_eval import first_calls,paired,replay,stats,timeline
from test_method_model import example


class Causal(unittest.TestCase):
    def test_closed_inputs(self):
        c = example()
        rows = [(("room",),(),(),()),(("taxi",),(),(),()),((),(),(),()),
                (("taxi",),(),(),()),(("room",),(),(),())]
        x = Encoder(c).encode(rows)
        w = np.zeros(WIDTH)
        w[0] = 1
        w[-HISTORY+4] = 4
        group = np.array([0,0,0,1,1])
        depth = np.array([0,1,2,0,1])
        gate = np.array([True,False,True,True,True])
        sc,prior = replay(x,relation(c),group,depth,[w],gate=gate)
        np.testing.assert_array_equal(prior,[-1,0,0,-1,2])
        np.testing.assert_array_equal(sc.argmax(axis=1),[0,0,0,2,2])
        sc2,other = replay(x,relation(c),group,depth,[w],history=np.array([-1,1,2,-1,1]))
        np.testing.assert_array_equal(sc2.argmax(axis=1),[0,1,2,2,1])
        with self.assertRaises(ValueError):
            replay(x,relation(c),group,depth,[w],gate=gate,history=prior)
        for ds in ([0,0,1,0,1],[0,1,3,0,1],[1,2,3,0,1]):
            with self.assertRaises(ValueError):
                timeline(group,np.array(ds))

    def test_counts(self):
        c = example()
        group = np.array([0,0,0,1,1,2,2,2])
        y = np.array([0,OUT,MULTI,NONE,1,2,NONE,NONE])
        data = Batch(c,None,np.full(8,-1),y,group,None)
        gate = np.array([1,1,0,1,1,1,0,0],bool)
        np.testing.assert_array_equal(first_calls(y!=NONE,group),[1,0,0,0,1,1,0,0])
        s = np.eye(4,dtype=np.int64)[[0,0,0,1,0,2,0,0]]
        item,q = stats(data,{"A_1"},s,data.prev,gate)
        self.assertEqual([item[k] for k in ("fp","fn","wrong","correct","perfect")],[1,1,2,4,1])
        self.assertEqual(item["raw"]["all"]["method"],3)
        self.assertEqual(item["raw"]["all"]["service"],2)
        self.assertEqual(item["raw"]["all"]["first"],2)
        self.assertEqual(item["raw"]["seen"]["n"],1)
        self.assertEqual(item["raw"]["unseen"]["n"],2)
        self.assertAlmostEqual(item["balanced"],(2/3+2/5)/2)
        z = np.tile(q,(32,1))
        self.assertEqual(paired(z,z)["estimate"],[0,0])
