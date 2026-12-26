"""Independent synthetic tests for chronology, serialization and merged evidence."""
from collections import Counter
import unittest
import numpy as np

from .. import fit
from .explore import setup,pack,unpack,sweep,scores,evidence,CAPS


class Test(unittest.TestCase):
    def test_causal_prefix(self):
        reports = {name:dict(counts=list(range(9))) for name in ("gpt","claude")}
        groups,orders = setup(1,reports)
        self.assertFalse(set(groups[0]) & set(groups[1]))
        x = np.array([[bool(i&(1<<j)) for j in range(8)] for i in range(41)])
        for name in ("G","C","B","V"):
            for adaptive in (False,True):
                def attempt(change):
                    visits = []
                    counts = Counter()
                    def response(i,m):
                        counts[i] += 1
                        visits.append((i,m))
                        return (m==fit.hand(x[i]))^(change and len(visits)>16*41)
                    history = sweep(x,response,orders[name],adaptive)
                    self.assertEqual(len(set(visits)),24*41)
                    self.assertEqual(set(counts.values()),{24})
                    return visits,history
                visits,records = attempt(False)
                other,mutated = attempt(True)
                self.assertEqual(visits[:16*41+1],other[:16*41+1])
                for k in CAPS:
                    result = records[k][0]
                    if k<=16:
                        np.testing.assert_array_equal(result,mutated[k][0])
                    for i,v in enumerate(result):
                        target = fit.hand(x[i])
                        self.assertEqual(v,target if (i,target) in visits[:41*k] else -1)

    def test_exact_evidence(self):
        x = np.random.default_rng(67).integers(0,2,(82,8)).astype(bool)
        y = np.array([fit.hand(row) for row in x])
        combined = evidence(x,y)
        a,b = (unpack(pack(evidence(x[j::2],y[j::2]))) for j in (0,1))
        np.testing.assert_array_equal(a & b,combined)
        d = fit.dictionary(x)
        trial = scores(d,combined,np.arange(512))
        self.assertTrue((trial[np.arange(82),y]==1).all())
        zero = np.zeros_like(combined)
        self.assertFalse(scores(d,zero,np.arange(512)).any())

    def test_gradient_shapes_and_stopping(self):
        from .jobs import adam
        from .score import network,first_candidate
        x = np.random.default_rng(71).integers(0,2,size=(5,8)).astype(bool)
        labels = np.array([fit.hand(row) for row in x])
        packets = {k:np.frombuffer(v,dtype="<f8") for k,v in adam(x,labels)}
        self.assertEqual(set(packets),{12,120,600})
        trained,layers = fit.neural(x,fit.BITS[labels])
        np.testing.assert_array_equal(packets[600],np.concatenate([p.ravel() for p in layers]))
        y = np.array([trained.choose(row) for row in x])
        np.testing.assert_array_equal(network(x,packets[600],9),y)
        np.testing.assert_array_equal(network(x,packets[600],4),y%16)
        self.assertTrue((first_candidate(fit.dictionary(x),np.ones((9,18),bool))==-1).all())
        self.assertTrue((network(x,None,9)==-1).all())
        chosen = first_candidate(fit.dictionary(x),evidence(x,labels)[:4])
        np.testing.assert_array_equal(chosen,labels%16)

    def test_state_match_and_refusal_accounting(self):
        from .score import record
        tests = np.array([True,True,False])
        match = np.array([True,False,True])
        reported = record(tests,match,np.array([1,2,3]),30,5)
        self.assertEqual(reported,dict(accepted=3,rejected=2,passed=1,changed=1,failed=1,
                                       reads=30,writes=6,checks=3,calls=39))
