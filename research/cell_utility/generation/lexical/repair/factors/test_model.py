"""Finite synthetic tests for exact pooling and the scope of the certificate."""
from fractions import Fraction
import unittest
import numpy as np

from ..fit import dictionary,hand
from .model import consensus,errors,estimate,propose,transport


class Model(unittest.TestCase):
    def test_arithmetic(self):
        rng = np.random.default_rng(123)
        for _ in range(16):
            x = rng.integers(2,size=(41,8)).astype(bool)
            y = rng.integers(512,size=41)
            a,b = errors(x[:20],y[:20]),errors(x[20:],y[20:])
            np.testing.assert_array_equal(transport(a)+transport(b),errors(x,y))
            models = propose(x[:2],a,b)
            for i,d in enumerate(dictionary(x[:2])):
                def exact(err):
                    z = [Fraction(1,4**int(e)) for e in err]
                    return sum(w*v for w,v in zip(z,d.tolist()))/sum(z)
                for j in range(9):
                    p = exact(a[j])
                    q = exact(b[j])
                    self.assertEqual((models["average"][0][i]>>j)&1,int(p+q>1))
                    self.assertEqual((models["merged"][0][i]>>j)&1,int(exact(a[j]+b[j])>Fraction(1,2)))

    def test_empty_and_intersection(self):
        x = np.vstack([np.zeros(8,bool),np.eye(8,dtype=bool)])
        y = np.array([hand(row) for row in x])
        a,b = errors(x[:5],y[:5]),errors(x[5:],y[5:])
        all_x = np.array([[bool(i&(1<<j)) for j in range(8)] for i in range(256)])
        d = dictionary(all_x)
        full = consensus(d,a+b)
        np.testing.assert_array_equal(full,[hand(row) for row in all_x])
        self.assertTrue((consensus(d,np.zeros_like(a))==-1).all())
        self.assertTrue(((consensus(d,a)<0)&(consensus(d,b)<0)&(full>=0)).any())
        self.assertTrue((estimate(d,np.zeros_like(a)).guess==0).all())

    def test_false_labels_not_certified_truth(self):
        x = np.vstack([np.zeros(8,bool),np.eye(8,dtype=bool)])
        actual = np.array([hand(row) for row in x])
        wrong = actual^1
        cert = consensus(dictionary(x),errors(x,wrong))
        np.testing.assert_array_equal(cert,wrong)
        self.assertTrue((cert!=actual).all())

class Budget(unittest.TestCase):
    def test_locality_and_matching(self):
        from .training import local,draw,CAPS,PAIRS,LOC,budget,LAYOUTS
        counts = {k:dict(counts=list(range(9))) for k in ("gpt","claude")}
        groups,order = draw(24123300,counts)
        self.assertFalse(set(groups[0])&set(groups[1]))
        rng = np.random.default_rng(12)
        x = rng.integers(2,size=(82,8)).astype(bool)
        success = rng.integers(2,size=(82,len(PAIRS))).astype(bool)
        for cap in CAPS:
            for name in LAYOUTS:
                for g,t in zip(groups,name):
                    prefix = order[t][:cap]
                    expected = local(x,success,g,prefix)
                    changed = ~success
                    selection = np.ix_(g,[LOC[i] for i in prefix])
                    changed[selection] = success[selection]
                    for a,b in zip(expected,local(x,changed,g,prefix)):
                        np.testing.assert_array_equal(a,b)
                    self.assertEqual(41*sum(m.bit_count() for m in prefix),budget(41,cap)["writes"])

    def test_first_candidate_and_rejection(self):
        from .score import metrics
        target = np.array([1,3,7])
        guesses = np.array([1,3,2])
        used = np.array([True,False,True])
        outcome = np.full((3,512),-1)
        outcome[0,1] = 1
        outcome[2,2] = 0
        result,ok = metrics(guesses,used,target,outcome)
        self.assertEqual(result,dict(raw=2,bit_errors=2,accepted=2,passed=1,failed=1,calls=19))
        self.assertEqual(ok.tolist(),[True,False,False])
