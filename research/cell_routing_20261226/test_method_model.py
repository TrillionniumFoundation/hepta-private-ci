import unittest

import numpy as np

from method_data import (Action,Encoder,events,join,relation,normalize,terms,WIDTH,WORDS,
                         HISTORY,Q,OUT,MULTI,NONE)
from method_model import sufficient,ridge,lexical,losses,score,forward,CLIP,assess


def example():
    fields = lambda a:tuple(normalize(s) for s in (a,"find "+a,"name","day time","cost"))
    return (Action("A_1","BookA",True,fields("room")),
            Action("A_2","BookA",True,fields("hotel")),
            Action("B_1","Search",False,fields("taxi")),
            Action("B_1","Buy",True,fields("ride")))


class Model(unittest.TestCase):
    def test_normalization(self):
        self.assertEqual(normalize("BookRide_Taxi12"),("book","ride","taxi"))
        self.assertEqual(terms(["door"],True),{"^doo","door","oor$"})

    def test_current_reply_is_hidden(self):
        ids = {a.pair:i for i,a in enumerate(example())}
        def run(s,calls):
            reply = dict(speaker="SYSTEM",utterance=s,
                         frames=[dict(service=a,service_call={"method":b}) for a,b in calls])
            user = dict(speaker="USER",utterance="a room",frames=[dict(service="private")])
            end = dict(speaker="SYSTEM",utterance="ok",frames=[])
            return list(events(dict(turns=[user,reply,user,end,user,end]),ids))
        a = run("Here is a room",[("A_2","BookA")])
        b = run("No rooms",[])
        self.assertEqual(a[0][:2],b[0][:2])
        self.assertEqual((a[0][-1],b[0][-1]),(1,NONE))
        self.assertEqual(a[1][1],1)
        self.assertEqual(a[1][0][3],())
        self.assertEqual(a[2][0][3],a[1][0][1])
        self.assertEqual(b[1][1],NONE)
        self.assertEqual(run("",[("C","Buy")])[0][2],OUT)
        self.assertEqual(run("",[("C","Buy"),("A_2","BookA")])[0][2],MULTI)

    def test_equivariance(self):
        cat = example()
        rng = np.random.default_rng(52831)
        p = [rng.normal(size=WIDTH),rng.normal(size=(WIDTH,16)),rng.normal(size=16)]
        docs = [(("find","taxi"),("room",),(),()), ((),(),(),()), (("name",),(),(),("cost",))]
        def evaluate(c,prev):
            raw = Encoder(c).encode(docs)
            return join(raw,relation(c),prev)
        x = evaluate(cat,np.array([1,2,NONE]))
        inds = [2,3,0,1]
        y = evaluate(tuple(cat[j] for j in inds),np.array([3,0,NONE]))
        np.testing.assert_array_equal(x[:,inds],y)
        for model in (p,lexical()):
            np.testing.assert_array_equal(score(x,model)[:,inds],score(y,model))
        z = np.zeros((3,4,WIDTH),np.uint16)
        self.assertEqual(assess(z,np.array([1,2,0]),p)["ties"],3)

    def test_reference_and_shards(self):
        n,m = 107,7
        rng = np.random.default_rng(52832)
        x = rng.integers(0,Q+1,(n,m,WIDTH),dtype=np.uint16)
        labels = rng.integers(m,size=n)
        g,b = sufficient(x,labels)
        parts = [sufficient(x[i::5],labels[i::5]) for i in range(5)]
        np.testing.assert_array_equal(g,sum(u for u,v in parts))
        np.testing.assert_array_equal(b,sum(v for u,v in parts))
        for j in range(5):
            np.testing.assert_array_equal(g-parts[j][0],sum(parts[t][0] for t in range(5) if t!=j))
        y = np.eye(m)[labels]-1/m
        a = x.astype(float)/Q
        a -= a.mean(axis=1,keepdims=True)
        for method in ("direct","no_action","no_overlap"):
            v = a.copy()
            if method=="no_action":
                v[:,:,-HISTORY:] = 0
            if method=="no_overlap":
                v[:,:,:WORDS] = 0
            v = v.reshape(n*m,WIDTH)
            target = np.linalg.solve(v.T@v+np.eye(WIDTH),v.T@y.ravel())
            np.testing.assert_allclose(ridge(g,b,m,1,method)[0],target,atol=2e-13,rtol=0)

    def test_gradients(self):
        rng = np.random.default_rng(52833)
        x = rng.normal(size=(9,7,WIDTH))
        y = rng.integers(7,size=9)
        for name in ("bp","softmax"):
            p = [rng.normal(size=WIDTH)/5]
            if name=="bp":
                p += [rng.normal(size=(WIDTH,16))/5,rng.normal(size=16)/5]
            f,g = losses(x,y,p,name)
            for j,z in enumerate(p):
                d = rng.normal(size=z.shape)
                h = 1e-6
                p[j] = z+h*d
                right = losses(x,y,p,name)[0]
                p[j] = z-h*d
                left = losses(x,y,p,name)[0]
                p[j] = z
                self.assertAlmostEqual((right-left)/(2*h),np.sum(g[j]*d),places=6)

    def test_range(self):
        x = np.zeros((7,4,WIDTH),np.uint16)
        x[3,2,1] = Q+1
        with self.assertRaises(ValueError):
            sufficient(x,np.zeros(7,int))
        with self.assertRaises(ValueError):
            join(x[:,:,:-HISTORY],relation(example()),np.full(7,-2))
