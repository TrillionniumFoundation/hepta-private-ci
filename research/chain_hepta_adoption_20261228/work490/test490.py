"""Independent arithmetic checks for the radical ordering used by verify490."""
from decimal import Decimal, localcontext
from itertools import product
from pathlib import Path
import runpy
import unittest

v=runpy.run_path(str(Path(__file__).with_name('verify490.py')))
order=v['sign_sum']
class Check(unittest.TestCase):
    def test_squares(self):
        for x,y,z in product(range(1,8),repeat=3):
            for k in range(-9,10):
                self.assertEqual(order(x*x,y*y,z*z,k),v['sign'](x+y-z-k))
    def test_cancellation(self):
        for n in range(1,40):
            for k in range(1,10):
                self.assertEqual(order(n,k*k,n,k),0)
                self.assertEqual(order(n,n,4*n,0),0)
                self.assertEqual(order(n,n,4*n,-k),1)
    def test_nonintegral(self):
        with localcontext() as ctx:
            ctx.prec=70
            root={i:Decimal(i).sqrt() for i in range(1,32)}
            for x,y,z in product((2,3,5,6,13,21,31),repeat=3):
                for k in range(-8,9):
                    delta=root[x]+root[y]-root[z]-k
                    self.assertGreater(abs(delta),Decimal('1e-40'))
                    self.assertEqual(order(x,y,z,k),v['sign'](delta))
    def test_frozen(self):
        out=v['verify']()
        self.assertEqual([x['joint_equal'] for x in out['grid']['by_nonzero_tv']],[3]*12)
        self.assertEqual(out['grid']['nonzero_unordered_after_profile_normalization'],8190)
        self.assertEqual(out['comparison']['older_hybrid_gate_pass'],0)
        self.assertEqual(out['illustration']['regret'],['0','7/24'])

if __name__=='__main__':unittest.main()
