import unittest
import numpy as np
from .matched import train,record,project,adapted,trajectory,rollout
from .model import design
from .stack import history


class Match(unittest.TestCase):
    def test_training(self):
        rng = np.random.default_rng(797)
        x = rng.normal(size=(30,769))
        x[:,-1] = 1.
        y = np.arange(30)%3
        for name in ("ridge","plain83","skip41"):
            model,t = train(x,y,name)
            self.assertEqual(t,0 if name=="ridge" else 8)
            self.assertEqual(record(model,t),record(*train(x,y,name)))

    def test_varying_batch(self):
        rng = np.random.default_rng(377)
        n = np.array([3,4])
        y = np.array([0,1,2,1,1,0,1])
        d = project(dict(signal=tuple([rng.normal(size=(7,3)) for i in range(3)]+[np.arange(7)]),
            sizes=n,y=y,prev=np.array([3,0,1,3,1,1,0]),pos=np.r_[0:3,0:4],hist=history(n,y,3)))
        w = ((None,np.zeros((16,5,3)),np.zeros((16,5,3)),None),np.zeros((4,4,3)))
        args = (w,d["signal"],d["pos"],d["prev"],*d["hist"].T,"main")
        x = d["transform"](*args)
        for name in ("plain41","skip41"):
            model,t = train(x,y,name)
            q,_ = adapted(d,model)
            z = q["transform"](*args)
            np.testing.assert_allclose(z,design(x.astype(np.float32),model[0],name.startswith("skip")),
                                       atol=2e-6)
            f,c,m = trajectory(d,w,model)
            for i,price in enumerate(f):
                out = rollout(d,w,model,price)["free"]
                self.assertEqual(c[i].tolist(),[out[k] for k in ("complete","hits","false_call","correct")])
