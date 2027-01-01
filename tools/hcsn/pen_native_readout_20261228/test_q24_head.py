"""Synthetic-only tests for the stateless Q24 adapter."""
from fractions import Fraction
from hashlib import sha256
import unittest

if __package__:
    from . import q24_head as q
else:
    import q24_head as q


def stats(c,examples):
    features=[u+[q.Q] for u,v in examples]
    targets=[v for u,v in examples]
    columns=list(zip(*features,strict=True))
    g=[sum(i*j for i,j in zip(x,y,strict=True)) for x in columns for y in columns]
    b=[sum(q.Q*t for t,y in zip(x,targets,strict=True) if y==k)
       for k in range(10) for x in columns]
    return dict(profile="hepta.head-learning.moments.q48.v1",sample_count=len(examples),
                contract_digest=q.contract_digest(c),gram_q48_decimal=list(map(str,g)),
                rhs_q48_decimal=list(map(str,b)))


class Q24Head(unittest.TestCase):
    def setUp(self):
        self.c=q.contract("01"*32,"02"*32)
        self.data=[([q.Q]+[0]*47,0),([-q.Q]+[0]*47,1)]
        self.m=stats(self.c,self.data)

    def test_integer_rounding(self):
        for a in range(-150,151):
            for b in range(1,12):
                self.assertEqual(q.nearest_even(a,b),round(Fraction(a,b)))

    def test_legacy_rust_head_digest(self):
        head=dict(cell_id="cell:semantic",action_width=2,
                  weights_q24=[q.Q,0,0,q.Q,0,0,0,0],bias_q24=[0]*4,abstain_threshold_q24=q.Q)
        self.assertEqual(q.head_digest(head,sha256(b"features-v1").hexdigest(),width=2),
                         "65f97b121419499ec4def7ad59c0db2d5ff229905da1ca0bf762c681d146a031")

    def test_two_observations(self):
        h=q.candidate("cell:demo",self.m,self.c,2)
        k=q.nearest_even(q.Q,3)
        self.assertEqual(h["weights_q24"],[k]+[0]*47+[-k]+[0]*527)
        self.assertEqual(h["bias_q24"],[q.Q//2,q.Q//2]+[0]*9+[q.Q])
        self.assertGreater(h["bias_q24"][-1],h["abstain_threshold_q24"])

    def test_constant_features(self):
        rows=[([q.Q]*48,1)]*3
        h=q.candidate("cell:demo",stats(self.c,rows),self.c,3)
        self.assertEqual(h["weights_q24"],[0]*576)
        self.assertEqual(h["bias_q24"][1],q.Q)

    def test_binding_change(self):
        with self.assertRaises(ValueError):
            q.candidate("cell:demo",self.m,q.contract("03"*32,"02"*32),2)

    def test_wrong_count(self):
        with self.assertRaises(ValueError):
            q.candidate("cell:demo",self.m,self.c,3)

    def test_current_prior_only(self):
        self.c["prior_digest"]="04"*32
        with self.assertRaises(ValueError):
            q.candidate("cell:demo",stats(self.c,self.data),self.c,2)

    def test_exact_linear_solution(self):
        a=[[4,1],[1,3]]
        b=[[-4,3],[9,7]]
        self.assertEqual(q.solve_system(a,b),([[-21,2],[40,25]],11))

    def test_order_independent(self):
        h=q.candidate("cell:demo",self.m,self.c,2)
        self.assertEqual(h,q.candidate("cell:demo",stats(self.c,self.data[::-1]),self.c,2))

    def test_pgx_conversion(self):
        try:
            if __package__:
                from . import exact_ridge as er
            else:
                import exact_ridge as er
            import numpy as np
        except ImportError:
            self.skipTest("optional paired PGX1 module and NumPy needed")
        x=np.array([a for a,b in self.data],dtype="<f4")/np.float32(q.Q)
        y=np.array([b for a,b in self.data],dtype=np.int64)
        self.assertEqual(q.pgx_moments(er.contribute(x,y),er),q.read_moments(self.m,self.c,2))


if __name__=="__main__":
    unittest.main(verbosity=2)
