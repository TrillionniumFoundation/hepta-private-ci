import unittest
import numpy as np
from . import order_editor as o


class OrderChecks(unittest.TestCase):
    def test_context(self):
        for d,x in enumerate([0,0,1,2,3,3]):
            self.assertEqual(o.context([d]*6),x)
        with self.assertRaises(ValueError):
            o.context([])
    def test_hia(self):
        for i in range(8):
            x=[o.LIMIT]*8
            x[i]-=1
            self.assertEqual(o.decision(x),i)
        self.assertEqual(o.decision([o.LIMIT]*8),0)
    def test_all_4(self):
        pairs=list(zip(*np.triu_indices(4,1)))
        for k in range(64):
            e=frozenset((int(i)+1,int(j)+1) for z,(i,j) in enumerate(pairs) if k>>z&1)
            result=o.replay(4,e)
            self.assertEqual(result.shape,(9,2))
            self.assertLessEqual(result[0,0],result[-1,0])
    def test_random(self):
        r=np.random.default_rng(2200)
        for n in (12,19,24,33,64):
            pairs=np.nonzero(np.triu(r.random((n,n))<3/n,1))
            e=frozenset((int(i)+1,int(j)+1) for i,j in zip(*pairs))
            a=o.replay(n,e)
            self.assertLessEqual(a[0,0],a[-1,0])
    def test_limits(self):
        v=np.zeros((4,8),int)
        for t in range(47):
            v=o.update(v,2,[0,320]*4)
        self.assertEqual(v.max(),o.LIMIT)
        with self.assertRaisesRegex(ValueError,"horizon"):
            o.update(v,2,[0,320]*4)
        with self.assertRaisesRegex(ValueError,"core"):
            o.solve([6]*12,lambda i,j: 0,"left")
    def test_offset(self):
        v=np.zeros((4,8),int)
        self.assertTrue(np.array_equal(o.update(v,1,list(range(8))),
                           o.update(v,1,list(range(21,29)))))
