from fractions import Fraction as F
import json
import unittest

import numpy as np

import calibrate as c
import calibrate_data as g
import calibrate_run as r


def exact(k,n,b,q):
    if not 0<b<4096 or 100*b>=q*4096 or n*b>4096*k:
        return False
    return q**k*(100-q)**(n-k)*4096**n>=1440*100**n*b**k*(4096-b)**(n-k)


class Feedback(unittest.TestCase):
    def test_log(self):
        for n in (1,2,3,4,17,51,100,409599):
            a,b = c.log_bounds(n)
            self.assertLess(b-a,1000)
            if n==1:
                self.assertLessEqual(a,0)
                self.assertGreaterEqual(b,0)
        for n in range(25):
            for k in range(n+1):
                for q in c.ALTS:
                    for b in (1,234,1600,3000,3481,3600,3686,4095):
                        self.assertEqual(c.wins(k,n,b,q),exact(k,n,b,q))
                b = c.lower(k,n)
                self.assertTrue(b==0 or any(exact(k,n,b,q) for q in c.ALTS))
                self.assertFalse(any(exact(k,n,b+1,q) for q in c.ALTS))

    def test_anytime_small(self):
        # Exact first crossing probability across all prefixes without computing every path.
        for p in (F(1,2),F(3,4),F(7,8)):
            paths = {0:1}
            for n in range(1,49):
                mid = {k:paths.get(k-1,0)+paths.get(k,0) for k in range(n+1)}
                paths = {k:w for k,w in mid.items() if F(c.lower(k,n),4096)<=p}
            failure = 1-sum(w*p**k*(1-p)**(n-k) for k,w in paths.items())
            self.assertLessEqual(failure,F(1,20*6*2))

    def test_packets(self):
        reader = c.Receiver()
        row = [500,512,503,512]
        with self.assertRaises(ValueError):
            reader.push(0,0,0,row)
        self.assertTrue(reader.push(1,0,0,row))
        self.assertFalse(reader.push(2,0,0,row))
        with self.assertRaises(ValueError):
            reader.push(2,0,0,[499,512,503,512])
        with self.assertRaises(ValueError):
            reader.total(2,"1",1)
        with self.assertRaises(ValueError):
            reader.total(3,"2",1)
        self.assertEqual(reader.total(3,"1",1),tuple(row))
        reader.revoke(0)
        with self.assertRaises(ValueError):
            reader.total(3,"1",1)
        with self.assertRaises(ValueError):
            reader.push(4,0,0,row)
        with self.assertRaises(ValueError):
            reader.push(9,1,1,[True,512,503,512])

    def test_callback(self):
        for obs in (False,True):
            for ok in (False,True):
                truth = obs if ok else not obs
                counts = g.callback(np.full(1024,obs),np.full(1024,ok))
                vals = [1024*ok,1024]
                self.assertEqual(counts,[0,0]+vals if truth else vals+[0,0])

    def test_reduction(self):
        result = json.loads((r.HERE/"calibrate_result.json").read_bytes())
        h,counts = r.trial(r.data())
        self.assertEqual(result["counts"],counts)
        native = json.loads((r.HERE/"deadline_local.json").read_bytes())
        self.assertEqual(native["native"]["object"],result["hia"]["object"])
        self.assertEqual(result["fixed"],r.value(3636))
        for name,states in h.items():
            group = result["cohorts"][name]
            self.assertEqual(group["sequence"],[list(v) for v in states])
            score = group["checks"]["64"]
            self.assertEqual(score,r.value(states[-1][0]))
            self.assertLess(score["read"]-score["submit"]*.84,.05)
            self.assertGreater(1-score["submit"]*.84,.05)
        self.assertLess(result["cohorts"]["16"]["checks"]["64"]["shift"],0)
