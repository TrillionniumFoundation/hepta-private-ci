"""Single-thread checks on histories, likelihoods and replayable Q24 state."""
import json
import math
from pathlib import Path
import sys
import unittest
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
from run import verify, load_history
from clock import Q, ROOT, HOUR, flow, quantize, step
from factorized import Bank, Stream


class TestClock(unittest.TestCase):
    def test_exact_identity_and_range(self):
        intervals=np.concatenate([[0.], np.geomspace(1e-14,1e6,800)])
        q=quantize(flow(intervals))
        np.testing.assert_array_equal([p[0,0] for p in q],[Q,0,0,Q,0])
        self.assertTrue(np.all(sum(q[:3])<=Q))
        self.assertTrue(np.all(q[3]+q[4]<=Q))
        self.assertTrue(np.all(np.stack(q)>=0))
        self.assertTrue(np.any(q[3] > Q*122//125))

    def test_missing_silence_and_identity(self):
        u=Stream()
        u.observe('1',0,1)
        prior=u.predict(HOUR,1)
        u.observe('2',HOUR//2,None)
        np.testing.assert_array_equal(prior,u.predict(HOUR))
        self.assertFalse(u.observe('2',HOUR//2,None))
        with self.assertRaises(ValueError):
            u.observe('2',HOUR//2,0)
        with self.assertRaises(ValueError):
            u.observe('3',-1,None)
        u.observe('3',HOUR//2,0)
        self.assertEqual(u.pending,0)

    def test_two_clock_independence(self):
        bank=Bank(3)
        for i,y in enumerate([1,1,0,1,0,0,0,1,1]):
            s=bank.assimilate(1 if i else 0,np.array([1000,10*HOUR,0]) if i else 0,y)
            self.assertTrue(np.all(s[:,0]==s[0,0]))
        self.assertGreater(np.ptp(s[:,1]),.01)

    def test_evidence_ratio_and_nonidentifiability(self):
        y=[1,1,0,0,1,0,1,1,0]
        bank=Bank(1)
        identical=Bank(1)
        evidence=np.array([1.,1.])
        mix=1.
        for i,label in enumerate(y):
            p=bank.assimilate(int(i>0), i*4_300_000,label)[0]
            evidence *= p[:2] if label else 1-p[:2]
            mix *= p[2] if label else 1-p[2]
            self.assertAlmostEqual(float(evidence.mean()),float(mix),places=13)
            np.testing.assert_allclose(bank.posterior()[0],evidence/evidence.sum(),atol=1e-13,rtol=0)
            identical.assimilate(int(i>0), HOUR if i else 0,label)
            np.testing.assert_array_equal(identical.posterior(),[[.5,.5]])

    def test_suffix_invariance_and_queries(self):
        x,y=Stream(),Stream()
        for i,label in enumerate([1,0,0,None,1]):
            x.observe(str(i),i*30_000,label)
            y.observe(str(i),i*30_000,label)
            for t in range(30):
                x.predict(i*30_000+t*1000)
        np.testing.assert_array_equal(x.bank.logmass,y.bank.logmass)
        np.testing.assert_array_equal(x.bank.clock_log,y.bank.clock_log)
        np.testing.assert_array_equal(x.predict(150_000),y.predict(150_000))

    def test_history_from_each_individual_stream(self):
        rows,ids,y,old=load_history()
        with np.load(ROOT/'results/history.npz',allow_pickle=False) as f:
            np.testing.assert_array_equal(f['run_id'],ids)
            np.testing.assert_array_equal(f['failure'],y)
            # The stored last-gap controls can be rebuilt using only information
            # available before the next record is entered.
            k=0
            from datetime import datetime
            for row in rows:
                stream=Stream()
                t=[int(datetime.fromisoformat(z).timestamp())*1000 for z in row['t']]
                for i,flag in enumerate(row['y']):
                    if i>=8:
                        estimate=stream.predict(t[i-1]*2-t[i-2],1)
                        self.assertAlmostEqual(f['last_mix'][k],estimate[2],places=13)
                        self.assertAlmostEqual(f['last_gap'][k],estimate[1],places=13)
                        self.assertAlmostEqual(f['event'][k],estimate[0],places=13)
                        k+=1
                    stream.observe(str(row['run_ids'][i]),t[i],1-flag)
            self.assertEqual(k,len(y))
            np.testing.assert_allclose(old['burst'],f['event'],atol=1e-12,rtol=0)

    def test_macro_and_counts(self):
        from hashlib import sha256
        verify()
        rows,ids,y,old=load_history()
        data=json.loads((ROOT/'results/results.json').read_bytes())
        for name,h in data['hashes'].items():
            p=ROOT/'results'/name if name.endswith('npz') else ROOT/name
            self.assertEqual(sha256(p.read_bytes()).hexdigest(),h)
        with np.load(ROOT/'results/history.npz',allow_pickle=False) as f:
            for name,m in data['history']['scores'].items():
                repo={}
                cursor=0
                fp=fn=0
                for row in rows:
                    n=len(row['y'])-8
                    losses=[]
                    for i in range(cursor,cursor+n):
                        p=min(1.,max(0.,float(f[name][i])))
                        target=int(y[i])
                        fp+=int(p>=1/6 and not target)
                        fn+=int(p<1/6 and target)
                        losses.append((p-target)**2)
                    cursor+=n
                    repo.setdefault(row['repo'],[]).append(math.fsum(losses)/n)
                mean=math.fsum(math.fsum(v)/len(v) for v in repo.values())/len(repo)
                self.assertAlmostEqual(mean,m['brier'],places=14)
                self.assertEqual((fp,fn),(m['fp'],m['fn']))


if __name__=='__main__':
    unittest.main()
