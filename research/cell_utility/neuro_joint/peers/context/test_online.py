from copy import deepcopy
import json
from pathlib import Path
import unittest

import numpy as np

from transfer_domain.freeze import features
from .online import Client,play,project_keys


class ContextTests(unittest.TestCase):
    def test_projection(self):
        x = []
        for r in ("user","tool"):
            for k in (4,5):
                for name in ("","get"):
                    x.append(features(r,[name]*k,1,2,1,False))
        z = np.zeros((8,12))
        z[0,1]=.5
        result = project_keys(np.array(x),z)
        self.assertEqual([u[0] for u in result],list(range(8)))
        self.assertEqual(result[0][1][1][1],1)
        with self.assertRaises(ValueError):
            project_keys(np.array(x),z+1)

    def test_counts(self):
        c = Client(1,2)
        k = [(3,1,2)]
        stale = np.zeros((2,8))
        p = c.forecast(k,stale)
        np.testing.assert_allclose(p[0][0],[.5,.5,.5,.5,.25,.25,.25,.25])
        c.settle(k,p,np.ones(1))
        self.assertEqual(c.send()[3],.6)
        self.assertTrue((np.delete(c.send(),3)==.5).all())
        q = c.forecast(k,stale)
        self.assertAlmostEqual(q[0][0,2],.68)
        self.assertAlmostEqual(q[3][0,0],.8)
        self.assertAlmostEqual(q[3][0,1],.48)
        self.assertEqual(q[3][0,3],0)
        self.assertLess(q[3][0,2],.48)
        r = c.forecast([(3,9,2)],stale)
        self.assertEqual(r[0][0,2],.6)
        self.assertAlmostEqual(r[0][0,3],.68)

    def test_barrier(self):
        tasks = [[([(0,0,0)],np.zeros(1)) for _ in range(2)] for t in range(9)]
        other = deepcopy(tasks)
        other[6][0][1][0] = 1
        a,b = [play(t,trace=True)[-1] for t in (tasks,other)]
        np.testing.assert_array_equal(a[:7],b[:7])
        np.testing.assert_array_equal(a[7][1],b[7][1])
        self.assertFalse(np.array_equal(a[7][0],b[7][0]))
        np.testing.assert_array_equal(a[8][1][:,:4],b[8][1][:,:4])
        self.assertNotEqual(a[8][1][0,5],b[8][1][0,5])

    def test_task_normalization(self):
        c = Client(1,2)
        k = [(0,0,1),(0,0,1),(1,1,2)]
        stale = np.zeros((2,8))
        p = c.forecast(k,stale)
        c.settle(k,p,np.array([0,1,1]))
        np.testing.assert_allclose(c.loss[:,0],np.tile([1/3,1/6],(3,1)))
        np.testing.assert_allclose(c.loss[:,1],np.tile([1/3,1/12],(3,1)))
        self.assertEqual(c.coarse[0].tolist(),[2,1])

    def test_stored(self):
        r = json.loads(Path(__file__).with_name("results.json").read_bytes())
        self.assertEqual((r["n"],r["stats"]["relay"]),(23897,14*12*11*64))
        self.assertFalse(r["passes"])
        for u in r["panels"].values():
            s = u["suffix"]
            self.assertLess(s["network_minus"]["equal"]["interval"][1],0.)
            self.assertLess(s["raw"]["brier"],s["context"]["brier"])
