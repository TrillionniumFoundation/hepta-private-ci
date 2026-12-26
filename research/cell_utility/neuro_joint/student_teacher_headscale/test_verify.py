import unittest

import numpy as np

from . import verify as v


class Bellman(unittest.TestCase):
    def test_cycle(self):
        graphs=np.full((3,7,7),v.MISSING,np.int64)
        for i in range(6):
            graphs[:,i,i+1]=-1
        graphs[:,6,0]=[6,5,9]
        graphs[2,3,3]=-1
        bad,proof=v.bellman(graphs)
        self.assertEqual(bad.tolist(),[False,True,True])
        self.assertEqual(len(proof[1][0]),8)
        self.assertEqual(proof[2],([3,3],-1))

    def test_cross(self):
        rng=np.random.default_rng(134)
        tables=rng.integers(-5,12,size=(256,7,7))
        tables[rng.random(tables.shape)<0.7]=v.MISSING
        verdict,proof=v.bellman(tables)
        ok,_=v.build.g.closure(np.where(tables==v.MISSING,v.build.g.NONE,tables))
        self.assertTrue(np.array_equal(verdict,~ok))
        self.assertEqual(len(proof),int(verdict.sum()))

    def test_tiny(self):
        weights=np.zeros((4,85),np.int64)
        weights[:,0]=[-3,-1,1,3]
        d=np.zeros(85,np.int64)
        d[0]=1
        x=np.zeros((1,3,85),np.int64)
        x[0,:,0]=[1,2,3]
        terms=v.directed(v.rate([x],weights),v.rate([x],d[None,:]))
        t,ok,pure=v.levels(terms,weights,d)
        self.assertTrue(ok.all())
        self.assertEqual(pure.tolist(),[4,2,0,0])
        self.assertEqual(t.tolist(),[1,1,0,0])
        table=v.edge_table(terms,np.maximum(0,pure-1),0)
        self.assertEqual(v.bellman(table)[0].tolist(),[True,True,False,False])
