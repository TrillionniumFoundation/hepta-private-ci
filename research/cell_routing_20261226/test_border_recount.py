"""Behavioral tests for the public-data feature-growth recount."""
from copy import deepcopy
import unittest

import numpy as np

from border_recount import backprop,dictionary,full,pairs,search
from border_fit import adam,features,grow,objective


class Checks(unittest.TestCase):
    def test_coincident_but_no_new_span(self):
        x=np.array([[2.],[-1.],[3.]])
        target=x.copy()
        w,a=full(x,target)
        design=np.column_stack([x,x])
        v,b=full(design,target)
        self.assertEqual(np.linalg.matrix_rank(design),1)
        self.assertLess(b,a)
        np.testing.assert_allclose(w,[[14/15]])
        np.testing.assert_allclose(v,[[14/29],[14/29]])

    def test_regression_and_tallies(self):
        rng=np.random.default_rng(142)
        x=rng.normal(size=(154,21))
        v=rng.normal(size=(154,13))
        for k,w in backprop(x,v).items():
            np.testing.assert_allclose(w,adam(x,v,int(k[2:])),atol=1.e-12,rtol=0.)
        a=np.array([1,1,0,0,0,2,2])
        b=np.array([0,1,1,2,1,0,1])
        y=np.array([1,1,1,1,-1,2,-2])
        self.assertEqual(pairs(a,b,y,y>=0),[4,2,1])
        self.assertEqual(pairs(a,b,y,np.ones_like(a,dtype=bool)),[6,2,1])

    def test_dictionary(self):
        r=np.random.default_rng(51)
        x=r.standard_normal((180,32))
        p=r.standard_normal((15,32))
        y=np.repeat(np.arange(15),12)
        query=r.standard_normal((53,32))
        q=dict(x=x,p=p,y=y)
        t,data,design=dictionary(q,np.arange(15))
        np.testing.assert_array_equal(t,np.eye(15)[y])
        np.testing.assert_allclose(data,np.column_stack(features(x,y,p)),atol=1.e-14)
        np.testing.assert_allclose(design(query),np.column_stack(features(x,y,p,query)),atol=1.e-14)

    def test_refuse_fabrication(self):
        r=np.random.default_rng(81)
        raw=r.standard_normal((180,32))
        p=r.standard_normal((15,32))
        targets=np.repeat(np.arange(15),12)
        y,x,_=dictionary(dict(x=raw,y=targets,p=p),np.arange(15))
        design,_,w,row,states=grow(raw,targets,p,"rebuild",None,True)
        arms=dict(base=states[0][1],refit=w,native=w,bp16=adam(design,y,16),bp128=adam(design,y,128))
        row.update(objective={k:objective(design[:,:len(v)],v,y) for k,v in arms.items()})
        search(y,x,row)
        for key in ("selected","estimates","objective"):
            with self.subTest(key=key):
                bad=deepcopy(row)
                if key=="objective":
                    bad[key]["native"]+=.01
                else:
                    bad[key][0]+=1
                with self.assertRaisesRegex(ValueError,dict(selected="exhaustive ranking",
                        estimates="evidence",objective="native")[key]):
                    search(y,x,bad)


if __name__=="__main__":
    unittest.main()
