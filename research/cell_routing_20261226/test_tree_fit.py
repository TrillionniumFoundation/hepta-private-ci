import unittest
from collections import Counter
import numpy as np
from suffix_train import features,EOS,ORDER,RADIX
from tree_fit import Tree


def rows(x):
    return Counter(k for data in x for k in features(data))


def encode(history):
    value = 1
    for i in history:
        value = 32*value+i
    return value


class Solve(unittest.TestCase):
    def setUp(self):
        self.x = [bytes(r) for r in ([0],[2,0,1,1,2,1,0,0],[2,0,1],[3,4,0,0,0,2,2,1,0],[0,1])]
        self.t = Tree(rows(self.x))

    def test_exclusive(self):
        t = self.t
        gold = np.zeros_like(t.count)
        for line in self.x:
            for j,y in enumerate(line+bytes([EOS])):
                key = encode(line[max(0,j-ORDER):j])
                i = list(t.keys).index(key)
                gold[i,y] += 1
        np.testing.assert_array_equal(t.count,gold)
        self.assertEqual(t.n.sum(),sum(len(s)+1 for s in self.x))

    def test_dense(self):
        t = self.t
        for lam in (1.,8.,64.):
            lap = np.eye(t.size)
            lap[np.arange(1,t.size),t.parent[1:]] = -1.
            a = np.diag(t.n)+lam*lap.T@lap
            b = t.count.astype(float)
            b[0] += lam/RADIX
            x = np.linalg.solve(a,b)
            w = t.solve(lam)
            np.testing.assert_allclose(x,w,atol=5e-14,rtol=0)
            self.assertLess(t.verify(w,lam),1e-11)
            self.assertLessEqual(t.objective(w,lam),t.objective(t.forward(8.),lam)+1e-12)

    def test_gradient(self):
        t = self.t
        rng = np.random.default_rng(528630)
        w = t.forward()
        d = rng.normal(size=w.shape)
        x = t.objective(w+d,8.)-t.objective(w-d,8.)
        self.assertAlmostEqual(x,2*np.sum(t.residual(w,8.)*d),places=10)

    def test_backward_lookup(self):
        t = self.t
        for s in self.x+[b"\x01\x03\x04\x00",b"\x02\x01\x05"]:
            i = t.index(np.array([encode(s)&((1<<30)-1)]),len(s))[0]
            while encode(s) not in t.keys:
                s=s[1:]
            self.assertEqual(t.keys[i],encode(s))

    def test_root(self):
        t = Tree({32:3,33:4})
        np.testing.assert_allclose(t.forward(),t.solve(8.))
        t.verify(t.solve(8.),8.)

    def test_malformed(self):
        for v in ({},{32:0},{32:True},{32:1,32*32:2},{32:1,61*32:1},
                  {32+30:1},{32:1,65*32:1},{32:1,1024*32:1}):
            with self.assertRaises(ValueError):
                Tree(v)
        for lam in (0,-1,float("nan"),float("inf")):
            with self.assertRaises(ValueError):
                self.t.solve(lam)

    def test_shard_remove_and_merge(self):
        shard0,shard1 = rows(self.x[:2]),rows(self.x[2:])
        combined = Tree(shard0+shard1)
        np.testing.assert_array_equal(self.t.solve(8.),combined.solve(8.))
        anew = Tree((shard0+shard1)-shard0)
        np.testing.assert_array_equal(anew.solve(8.),Tree(shard1).solve(8.))


if __name__=="__main__":
    unittest.main()
