"""Analytic fixtures and tamper checks. No hidden tasks or compiler required."""
from fractions import Fraction
import json
import unittest
import numpy as np

from .ordered import Ordered,graph,reference,Q
from .proof import compute
from .review import reconstruct,float_oracle,mixture,weights
from .control import Cheap
from .tasks import latent,T
from .run import ROOT,LOCK,freeze,compare


class StructureTests(unittest.TestCase):
    def test_interaction(self):
        data = compute()
        self.assertEqual(data["mixed"],"2878750/36248111")
        self.assertEqual(Fraction(data["uniform_error_lower_bound"])*4,Fraction(data["mixed"]))
        obs = np.zeros((4,T,4),"<f4")
        for i,(a,b,_) in enumerate(data["probabilities"]):
            obs[i,1,0],obs[i,2,1],obs[i,3,2] = a,b,1
        lag = np.zeros((4,4),int)
        exact = float_oracle(obs,lag)[:,3,3]
        estimate = reconstruct(obs,lag)[0][:,3,3]
        for n,(_,_,q) in enumerate(data["probabilities"]):
            self.assertAlmostEqual(float(Fraction(q)),exact[n],places=14)
            self.assertAlmostEqual(float(Fraction(q)),estimate[n],places=5)
        self.assertGreater(estimate@[1,-1,-1,1],.079)

    def test_integer_edges(self):
        s = np.array([[Q,Q,-1,-5*Q//8,7*Q//8],[-Q,-Q,1,5*Q//8,7*Q//8],
                      [-Q,Q,0,5*Q//8,7*Q//8]],"<i8")
        # Sender and crossed target have opposite signs in this test.
        s[0,0] = -Q
        self.assertEqual(reference(s)[:,0].tolist(),[-7*Q//8]*3)

    def test_late_replay(self):
        panel = latent(14,4,1)
        n = len(panel.delay)
        moves = np.random.default_rng(901).integers(0,5,(n,32),dtype="i1")
        seq = [panel.frame(moves[:,:t]) for t in range(32)]
        obs = np.stack([f[0] for f in seq],axis=1)
        self.assertGreater((np.count_nonzero(obs,axis=2)>1).sum(),0)
        q,ind,static = reconstruct(obs,panel.delay)
        predicted = dict(ordered=q,independent=ind,static=static,float_bayes=float_oracle(obs,panel.delay),
                         change=mixture(obs,panel.delay))
        for name,p in predicted.items():
            law = Cheap(n,name)
            got = np.stack([law.score(frame) for frame in seq],axis=1)
            want = p*panel.discount[:,None]/65536-panel.charges/65536
            self.assertLess(np.max(np.abs(got-want)),1e-12)

    def test_only_selected_arrived_events(self):
        panel = latent(24,4,1)
        moves = np.zeros((len(panel.delay),10),"i1")
        moves[:,2] = 4
        for t in range(11):
            known = panel.frame(moves[:,:t])[0]
            self.assertFalse(np.any(known[:,:3]))
            self.assertTrue(np.array_equal(known[:,3]!=0,panel.delay[:,3]==t-3))

    def test_reject_malformed(self):
        v = np.zeros((1,4))
        l = np.zeros((1,4),int)
        with self.assertRaises(ValueError):
            Ordered(1,-graph())
        with self.assertRaises(ValueError):
            Ordered(1,graph()).observe(v,l+6)
        with self.assertRaises(ValueError):
            Ordered(1,graph()).observe(v+1,l)
        o = Ordered(1,graph())
        o.observe(v,l)
        with self.assertRaises(ValueError):
            o.observe(v+1,l)

    def test_gate(self):
        x = np.ones(12,dtype="i8")
        self.assertTrue(compare(x,4)["robust"])
        x[-1] = -2
        self.assertFalse(compare(x,4)["robust"])
        self.assertFalse(compare(x*0,4)["robust"])

    def test_archived(self):
        self.assertEqual(LOCK.read_bytes(),freeze())
        archive = json.loads((ROOT/"payloads.json").read_bytes())
        info = json.loads((ROOT/"summary.json").read_bytes())
        target,num = weights(info,archive)
        self.assertGreater(num,0)
        self.assertEqual(target.shape,(3,4,1029))
        archive["restored"] = archive["edited"]
        with self.assertRaises(ValueError):
            weights(info,archive)


if __name__=="__main__":
    unittest.main()
