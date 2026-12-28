import unittest

import numpy as np

from massive_guard import gate,support
from massive_match_fit import once,scoring
from massive_cell import respond
from menu_direct import collect,decision,fit,head,rank,select,winner


class Readout(unittest.TestCase):
    def setUp(self):
        rng=np.random.default_rng(5)
        self.x=rng.normal(size=(89,64))
        self.x[:,63]=1
        self.y=rng.integers(0,45,len(self.x))
        self.dev=self.x[:30]*.75
        self.dev[:,63]=1
        self.p=rng.normal(size=(64,60))*.05
        self.owner=np.arange(60)%18
        self.params=(.5,1.,.125)

    def test_old_arms_preserved(self):
        live=support(self.y)
        prior=respond(self.dev@self.p,self.owner)
        for k,name,v in (("ridge","R",2),("bp","B",16)):
            m=once(name,[64,v],self.x,self.y,self.p)
            expected=gate(prior,respond(scoring(m,self.dev),self.owner),live)
            a,z=fit(k,self.x,self.y,self.p,self.params).act(self.dev)
            np.testing.assert_array_equal(a,expected)
            self.assertGreaterEqual(z.min(),-6e-9)

    def test_split_and_remove(self):
        one=collect(self.x[:40],self.y[:40],60)
        two=collect(self.x[40:],self.y[40:],60)
        for left,x,y in ((one.combine(two),self.x,self.y),
                         (one.combine(two).combine(one,-1),self.x[40:],self.y[40:])):
            full=fit("direct",x,y,self.p,self.params)
            merged=head(self.p,left,self.params)
            np.testing.assert_allclose(merged.w,full.w,rtol=0,atol=1e-14)
            np.testing.assert_array_equal(full.act(self.dev)[0],merged.act(self.dev)[0])
        with self.assertRaisesRegex(ValueError,"count"):
            one.combine(one,-1).combine(two,-1)

    def test_support_exact_threshold_and_fallback_margin(self):
        x=np.array([[1.,0.,0.]]*4)
        s=np.array([[0.,1/16,0.],[0.,1/8,0.],[0.,.1,1.],[.75,.1,.2]])
        n=np.array([1,4,0])
        a,b=decision(x,s,n,1/8)
        self.assertEqual(a.tolist(),[0,1,0,0])
        self.assertEqual(b.tolist(),[True,False,True,False])
        from menu_direct import margin
        np.testing.assert_allclose(margin(x,s,a,b),[1,.125,1,.55])
        a,b=decision(x,s,np.array([0,4,3]),0.)
        self.assertEqual(a.tolist(),[0]*4)

    def test_no_labels_and_selection(self):
        a=fit("direct",self.x[:0],self.y[:0],self.p,self.params)
        np.testing.assert_array_equal(a.act(self.dev)[0],winner(self.dev@self.p))
        d=select(self.x,self.y,self.p,self.dev,self.y[:30])
        self.assertEqual(len(d["grid"]),90)
        best=max(d["grid"],key=rank)
        self.assertEqual(best[:3],d["params"])
        self.assertGreater(rank([1,.5,.25,10,25,60]),rank([1,.5,0.,10,25,60]))
        self.assertGreater(rank([1,.5,0.,8,9,60]),rank([1,.5,.25,9,25,60]))
        actual=fit("direct",self.x,self.y,self.p,d["params"]).act(self.dev)[0]
        self.assertEqual(d["gain"]+d["prior"],int(np.sum(actual==self.y[:30])))


if __name__=="__main__":
    unittest.main()
