from fractions import Fraction as F
from unittest import TestCase
import numpy as np
from .train import dictionary,HERE,read,source
from .evaluate import report


class Summary:
    def metrics(self,p,calls,mass):
        mean = sum(k*v for k,v in p.items())
        risk = -min(p)
        return dict(J=mean-risk/4-calls/100,mean=mean,pooled_CVaR95=risk,calls=calls)

    def interval(self,x):
        return [float(x)]*2


class Locked(TestCase):
    def test_training(self):
        data = read(HERE,"train.json")
        self.assertEqual(source(),data["source"])
        self.assertEqual(len(data["models"]),32)
        self.assertEqual(data["counts"]["compressed"],94)
        for k,ids in data["groups"].items():
            self.assertEqual(len(set(ids)),32 if k=="all" else 8)
            self.assertTrue(set(ids)<=set(range(32)))
        cert = data["proof"]["original"]
        self.assertEqual(cert["bytes"],sum(s["up"]+s["down"] for s in cert["steps"]))
        self.assertEqual(cert["steps"][-1]["objective"],data["proof"]["objectives"]["marginal"])
        self.assertLessEqual(cert["steps"][-1]["objective"],cert["upper"])

    def test_dictionary(self):
        data = np.stack(list(dictionary(F(1,2))))
        self.assertEqual(data.shape,(32,3,49))
        self.assertFalse(data[:8,:,:48].any())
        self.assertEqual(len(set(map(tuple,np.sign(data[:8,:,-1])))),8)
        np.testing.assert_allclose(np.linalg.norm(data.reshape(32,-1),axis=1),.4999995)

    def test_totals(self):
        def row(x,n):
            return dict(payoff={F(x):F(1)},mean=F(x),calls=F(n))
        a,b = row(0,1),row(-1,2)
        out = report({"base":[a,a],"new":[a,b]},Summary(),True)
        self.assertEqual(out["changes"]["new"],dict(changed=1,J_down=1,mean_down=1,calls_up=1))
