"""Small numerical checks independent of the public benchmark cache."""
import unittest
import numpy as np
from bias_intervals import intervals, rank, real, MIN, MAX, choose, predict
from bias_objective import train


def independent_ce(z,y,b):
    v = z[y != -1].astype(np.float64)
    v[:,3] += b
    v -= np.max(v, axis=-1, keepdims=True)
    log_probs = v - np.log(np.exp(v).sum(-1, keepdims=True))
    return -log_probs[np.arange(len(v)),y[y != -1]].mean()


class TestScalar(unittest.TestCase):
    def test_representations(self):
        for x in (-32.,-1.,-0.,0.,1.,32.):
            self.assertEqual(np.float32(x).tobytes(),real(rank(x)).tobytes())

    def test_optimum(self):
        rng = np.random.default_rng(713)
        for _ in range(12):
            logits = [rng.standard_normal((size,3,7)).astype(np.float32) for size in [11,19]]
            labels = [v.argmax(-1) for v in logits]
            labels[0][0,0] = 3
            labels[1][0,0] = 4
            labels[1][1,1] = -1
            rows = [dict(y=y) for y in labels]
            x = train(logits,rows,-1.4)
            for method,entry in x.items():
                b = entry["bias"]
                def f(point):
                    return independent_ce(np.concatenate(logits), np.concatenate(labels),point)
                self.assertAlmostEqual(entry["train_ce"], f(b), places=11)
                deriv = (f(b+1e-5)-f(b-1e-5))/2e-5
                self.assertAlmostEqual(entry["derivative"],deriv,places=8)
                if method == "ce_min":
                    self.assertLess(f(b), min(f(b-.01),f(b+.01)))
            pairs = [intervals(z,y) for z,y in zip(logits,labels)]
            fitted = choose(pairs,True)
            # Enumerate boundary representatives and score the predictions
            # directly. This check does not reuse the event-counting routine.
            scores = []
            for k in set([MIN,MAX] + [int(i) for p in pairs for side in p for i in side]):
                if not MIN <= k <= MAX:
                    continue
                b = real(k)
                n,o = [int(np.all((predict(z,b)[0]==y)|(y==-1),axis=1).sum())
                       for z,y in zip(logits,labels)]
                scores.append((n+o,o))
            self.assertEqual((fitted["new"]+fitted["old"],fitted["old"]),max(scores))

    def test_retention_rule(self):
        # 992 old rows survive for b below 1. The 8 others never pass.
        old = np.full(1000,MIN),np.array([rank(1.)]*992+[MIN]*8)
        new = np.array([rank(-1.),rank(1.)]),np.array([MAX+1]*2)
        c = choose([new,old],False)
        self.assertEqual((c["new"],c["old"]),(1,992))
        self.assertLess(c["bias"],1.)


if __name__ == "__main__":
    unittest.main()
