from copy import deepcopy
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import unittest

import numpy as np

from federated_eval import rounds
from federated_peer import (BITS,D,FINAL,M,MU,NSTAT,Q,SHIFT,certified,decode,digest,
                            equation,merge,nearest,verify)
from federated_ref import bareiss,packet
from federated_verify import check_case
from prefix import HERE


class Federated(unittest.TestCase):
    def test_nearest(self):
        x = np.array([a*SHIFT//2+b for a in range(-12,13) for b in range(-2,3)],np.int64)
        expected = [round(F(int(v),SHIFT)) for v in x]
        self.assertEqual([nearest(int(t),SHIFT) for t in x],expected)
        np.testing.assert_array_equal(rounds(x,BITS-FINAL),expected)

    def test_elimination(self):
        rng = np.random.default_rng(52836)
        for size in (1,4,12,32):
            x = rng.integers(-6000,6000,(130,size))
            s = x.T@x
            a = (M*s+MU*np.eye(size,dtype=np.int64)).tolist()
            b = (Q*x.sum(axis=0)).tolist()
            num,den = bareiss(a,b)
            exact = [round(F(u<<FINAL,den)) for u in num]
            q,z,r = certified(a,b)
            self.assertEqual(q,exact)
            self.assertTrue(verify(a,b,z)[0])
            z[0] += SHIFT
            self.assertFalse(verify(a,b,z)[0])

    def test_ambiguity(self):
        a = [[1<<(FINAL+1)]]
        z = [SHIFT//2]
        self.assertFalse(verify(a,[1],z,1)[0])
        self.assertEqual(nearest(1,2),0)
        self.assertEqual(nearest(-3,2),-2)

    def test_packet(self):
        rng = np.random.default_rng(52837)
        x = rng.integers(-Q,Q,(31,D),dtype=np.int64)
        g = x.T@x
        b = x.sum(axis=0)
        p = packet(g,b)
        for size in (85,95):
            a,v = equation(decode(p,31),size)
            np.testing.assert_array_equal(a,(M*g+MU*np.eye(D,dtype=np.int64))[:size,:size])
            np.testing.assert_array_equal(v,Q*b[:size])
            q,z,report = certified(a,v)
            data = np.frombuffer(p,"<i8")
            check_case(data,"mock",size,np.array(q),report,z,q)
            bad = dict(report,margin=1)
            with self.assertRaises(ValueError):
                check_case(data,"mock",size,np.array(q),bad,z,q)
        for q in [p[:-1],p+b"z",b"\x7f"*len(p)]:
            with self.assertRaises(ValueError):
                decode(q,31)
        with self.assertRaises(ValueError):
            merge({k:p for k in range(4)},{"part":[dict(n=31)]*4},[digest(p)]*4)

    def test_report(self):
        report = json.loads((HERE/"fedverified.json").read_text())
        for name,h in report["code"].items():
            self.assertEqual(h,sha256((HERE/name).read_bytes()).hexdigest())
        self.assertEqual(report["verified"],80)
        self.assertEqual(report["wire"]["single_run"]["operator_total"],8*NSTAT*16)
        self.assertEqual(sum(sum(t["corrections"]) for t in report["models"].values()),8)
        for n in [85,95]:
            rows = json.loads((HERE/"fedev.json").read_text())
            self.assertEqual(rows["versus_float_full"]["all_"+str(n)]["acted"],0)
