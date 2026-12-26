from itertools import product
import unittest

import numpy as np

from action_edge import ALL,BITS,Control,MASKS,WEIGHT
from edge_credit import SEED,UNIVERSE,advance,increment,unpack,permit,summary,sweep


class Bucket(unittest.TestCase):
    def test_conservation(self):
        for s in range(7):
            for n in range(1,10):
                for pattern in product((0,1),repeat=n):
                    out = permit(pattern,2,s)
                    self.assertTrue(all(a<=k for a,k in zip(out[1:],pattern,strict=True)))
                    self.assertLessEqual(3*sum(out[1:])+out[0],s+n)
                    q = n//2
                    a = permit(pattern[:q],2,s)
                    b = permit(pattern[q:],2,a[0])
                    self.assertEqual(out,b[:1]+a[1:]+b[1:])
        for mask in (-1,65536):
            with self.assertRaises(ValueError):
                permit([1,2],mask)
        with self.assertRaises(ValueError):
            permit([16],3)

    def test_all_balances(self):
        for s in range(7):
            for k in range(16):
                state = tuple(UNIVERSE if j==s else 0 for j in range(7))
                a,p = advance(state,k)
                self.assertEqual(sum(v.bit_count() for v in a),len(MASKS))
                for flag in (0,1):
                    z = permit([k],flag<<k,s)
                    self.assertTrue((a[z[0]]>>(flag<<k))&1)
                    self.assertEqual((p>>(flag<<k))&1,z[1])

    def test_exhaustive(self):
        rng = np.random.default_rng(SEED)
        n = 29
        g = np.repeat(np.arange(n),6)
        key = rng.integers(16,size=len(g))
        pos = np.arange(len(g))
        use = pos%6!=0
        gate = np.ones(len(pos),bool)
        gate[4] = False
        use[4] = False
        y = rng.integers(5,size=len(g))
        base = y.copy()
        base[use&(pos%7==3)] = 3
        active = y.copy()
        active[use&(pos%11==8)] = 2
        c = Control(gate,base,key,use,None,None,None,None)
        cost,perf = sweep(g,y,c,{"name":active})
        ref = np.zeros(len(MASKS),int)
        reads = ref.copy()
        for j in range(4):
            z = np.zeros(len(MASKS),int)
            for group in range(j,n,4):
                ok = np.ones(len(MASKS),bool)
                for t in np.flatnonzero(g==group):
                    if use[t]:
                        z = np.minimum(6,z+1)
                        granted = (z>=3)&(BITS[:,key[t]]!=0)
                        reads += granted
                        z -= 3*granted
                        ok &= np.where(granted,active[t],base[t])==y[t]
                    else:
                        ok &= gate[t] and base[t]==y[t]
                ref += ok
        np.testing.assert_array_equal(cost,reads)
        np.testing.assert_array_equal(perf["name"],ref)
        self.assertEqual(summary(cost,ref)["selected"],
                         min(range(len(ref)),key=lambda i:(-ref[i],reads[i],i.bit_count(),i)))

    def test_counter(self):
        counts = []
        for _ in range(140):
            increment(counts,UNIVERSE)
        np.testing.assert_array_equal(unpack(counts),np.full(len(MASKS),140))

    def test_reset_and_replay(self):
        raw = bytes([0]*19)
        once = permit(raw,1)
        reset = sum(permit(raw[i:i+2],1)[1:].count(1) for i in range(0,len(raw),2))
        self.assertEqual(once[1:].count(1),6)
        self.assertEqual(reset,0)
        self.assertEqual(permit([0],1,2)[1]*3,3)
