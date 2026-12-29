"""Small synthetic checks for exclusion counting, future isolation and cache shape."""
import math
import unittest
import numpy as np
from bounds import H,bounds,Local,NAME_PRIOR
from verify_cache import consume
from grammar import authored


def counts(local):
    rows=list(local.parser.query().contexts)
    buf=local.parser.raw
    for k in range(6,min(16,len(buf))+1):
        rows.append(local.long.get(buf[-k:],{}))
    used=set()
    total=0
    for row in reversed(rows):
        active=row.keys()-used
        total+=sum(row[x] for x in active)
        used.update(active)
    return total


class Cases(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        mapping,p=authored()
        cls.weights=(mapping,p,p,p.max(axis=1)>.9)

    def test_disjoint(self):
        rng=np.random.default_rng(11)
        for block in (bytes(385),(b'a_b1_a0'*55),rng.integers(0,13,size=385,dtype=np.uint8).tobytes()):
            local=Local(block[:64],self.weights)
            for t in range(320):
                local.observe(block[64+t])
                self.assertLessEqual(counts(local),65+t)
                row,laws=local.experts()
                self.assertTrue((laws.min(2)>=bounds(1e-4)).all())
                np.testing.assert_allclose(laws.sum(2),1,atol=1e-13,rtol=0)

    def test_amgm(self):
        for k in (6,17):
            for m in range(1,k+1):
                self.assertLessEqual(m*math.log(2*H/m),k*math.log(2*H/k))
        self.assertGreater(bounds(1e-4).min(),math.exp(-71))
        self.assertGreater(NAME_PRIOR.min(),0.)

    def test_degenerate_role(self):
        roles=np.full((1,320),3,np.uint8)
        p=np.ones((1,320,2,9))
        p[...,0]=bounds(1e-4).min()
        minimum,span,weights=consume(roles,p)
        self.assertAlmostEqual(minimum,math.log(p[0,0,0,0])*(1-.97**320)/.03,places=8)
        self.assertLess(minimum,-2300)
        self.assertGreater(span,745)
        self.assertEqual(weights[0,0],0.)
        for x in (np.nan,np.inf,-1.,0.,1.1):
            p[0,0,0,0]=x
            with self.assertRaises(ValueError):consume(roles,p)

    def test_future_mutation(self):
        a=Local(bytes(64),self.weights)
        b=Local(bytes(64),self.weights)
        for x in b'  a_name = int.add(':
            a.observe(x)
            b.observe(x)
        before=a.experts()[1]
        b.observe(12)
        np.testing.assert_array_equal(before,a.experts()[1])
        self.assertFalse(np.array_equal(before,b.experts()[1]))


if __name__=='__main__':unittest.main()
