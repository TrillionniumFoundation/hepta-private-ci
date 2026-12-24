import json
from fractions import Fraction
from pathlib import Path
import numpy as np
from unittest import TestCase
from .continuation import S,wire,gather,reference,cases,index,levels,evaluate
from generation.teachers.fit import table


class NativeContinuation(TestCase):
    def test_normalization(self):
        bank = index(levels(table([[b'abab'],[b'abc',b'cc']])))
        contexts = np.r_[bank[5][2],0]
        queries = (contexts[:,None]*512+np.arange(257)).ravel()
        p = evaluate(bank,queries,.75)[0]
        t = gather(bank,queries)
        a = reference(t)
        self.assertEqual(len(wire(t)),8+68*len(t))
        self.assertLessEqual(np.max(np.abs(a/S-p)),3/S+1e-15)
        self.assertLessEqual(np.abs(a.reshape(-1,257).sum(axis=1)-S).max(),771)

    def test_exact_ties_and_extreme(self):
        f,_,_,v = cases()['legal']
        data = np.frombuffer(f[8:],dtype='<u4').astype(np.int64).reshape(-1,17)
        self.assertEqual(v[2],0)
        for row,y in zip(data.tolist(),v):
            p = Fraction(256*row[0]+1,256*row[1]+257)
            for j in range(2,17,3):
                c,n,t = row[j:j+3]
                if n:
                    p = (max(0,4*c-3)+3*t*p)/(4*n)
            self.assertGreater(p,0)
            self.assertLessEqual(abs(p*S-int(y)),3)
        first = data[-1].copy()
        first[-3:] = 0
        numerator = 3*int(reference(first[None,:])[0])
        denom = 4*int(data[-1,-2])
        self.assertEqual(numerator%denom,denom//2)
        self.assertEqual(v[-1],numerator//denom+1)

    def test_record(self):
        r = json.loads(Path(__file__).with_name("continuation_results.json").read_bytes())
        self.assertFalse(r["identity"]["build"]["fallback_used"])
        self.assertFalse(r["identity"]["build"]["python_emitter_used"])
        self.assertEqual({k:v[2] for k,v in cases().items()},r["smoke"])
        self.assertEqual(sum(m['rows'] for m in r['panels'].values()),546176)
        self.assertEqual(sum(m['targets'] for m in r['panels'].values()),5795655)
        for x in r['panels'].values():
            for a in [x,x['alphabet']]:
                self.assertEqual(a['wire'],8*a['batches']+68*a['rows'])
                self.assertEqual(a['output'],a['rows']*8)
            self.assertEqual(x['alphabet']['rows'],64*257)
            self.assertLessEqual(x['max_abs'],3/S+1e-15)
            self.assertEqual(x['zero_targets'],0)
            self.assertGreater(x['min_word'],0)
            self.assertLessEqual(x['max_normalization_units'],771)
