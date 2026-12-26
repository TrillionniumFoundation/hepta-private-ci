import unittest

import numpy as np

from . import core as c


class Intervals(unittest.TestCase):
    def test_discrete(self):
        rng=np.random.default_rng(7721)
        for total in (1,3,7):
            old=rng.integers(-5,6,size=(19,total))
            base=rng.integers(-5,6,size=(19,total))
            i,j=np.triu_indices(total,1)
            step=j-i
            sign=np.sign(old[:,i]-old[:,j])
            chosen=old.argmax(axis=1)
            target=(sign,step,chosen[:,None]==i,chosen[:,None]==j,chosen)
            h=base[:,i]-base[:,j]
            lo,hi=c.allowed(h,target).transpose(2,0,1)
            for p in range(13):
                scores=base-p*np.arange(total)
                new=np.sign(scores[:,i]-scores[:,j])
                winners=scores.argmax(axis=1)==chosen
                strict=((sign==new)|(sign==0)).all(axis=1)
                truth=np.stack([strict,winners,strict&winners,(sign==new).all(axis=1)],axis=1)
                self.assertTrue(np.array_equal(truth,(lo<=p)&(p<=hi)))

    def test_intersection(self):
        info=np.array([[1,3,1],[2,8,8],[4,4,4]])
        out=c.stats(info,np.array([0,9,4]),np.ones(3,dtype=bool))
        self.assertEqual(out["common"],[1,-1])
        self.assertEqual(out["l1"],2)

    def test_ties(self):
        s=np.array([[0]])
        t=s,np.array([2]),s==0,s!=0,None
        options=c.allowed(np.array([[-1]]),t)
        self.assertEqual(options.tolist(),[[[0,c.C],[1,c.C],[1,c.C],[1,0]]])
        self.assertEqual(c.install(options,np.array([0]),np.array([True]))[0,:,2].tolist(),[0,1,1,-1])
        self.assertTrue((c.install(options,np.array([0]),np.array([False]))[:,:,2]==-1).all())

    def test_projection(self):
        rng=np.random.default_rng(15)
        keys=[((0,rng.integers(0,5,size=(size,85)).tolist()),None) for size in (1,3,7,7,3)]
        heads=rng.integers(-1,2,size=(10,85))
        p=np.arange(10)
        table=c.z.project(keys)
        target=c.labels(table,heads,p)
        result=c.install(c.allowed(c.raw(table,heads),target),p,np.ones(10,dtype=bool))
        self.assertTrue((result[:,:,2]==p[:,None]).all())
        c.certify(result,c.raw(table,heads),target,p,np.ones(10,dtype=bool))
