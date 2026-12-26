import unittest

import numpy as np

from . import rankcheck as a
from . import rank as b


class Check(unittest.TestCase):
    def test_rank(self):
        rng=np.random.default_rng(932)
        for _ in range(40):
            x=rng.integers(-5,6,size=(10,5))
            z=x@rng.integers(-3,4,size=(5,8))
            self.assertEqual(b.rowrank(z,8),a.rational_rank(z))

    def test_verify(self):
        q=np.zeros((1,85),np.int64)
        q[0,:3]=[5,3,7]
        x=np.zeros((2,85),np.int64)
        x[0,:2]=[1,-1]
        x[1,2]=1
        h=np.array([0,1])
        u=np.zeros(85,np.int64)
        u[2]=1
        out=q.copy()
        out[0,0]=3
        info=dict(status=dict(fallback=0),direction=u.tolist(),pivots=[0],profile=b.g.description(q,out,x,h))
        state=a.validate(x,h,q,out,u,info,[0],1)
        self.assertEqual(state["steps"],[0,0])
        out[0,0]+=1
        with self.assertRaises(Exception):
            a.validate(x,h,q,out,u,info,[0],1)
