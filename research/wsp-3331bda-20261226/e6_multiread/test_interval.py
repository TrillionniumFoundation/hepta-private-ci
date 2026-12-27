from reduced import F,HERE,json
from singleton import enclosing,P,B,verify
from sparse import sparse
from decimal import Decimal,localcontext
import unittest


class Intervals(unittest.TestCase):
    def test_signs_and_extreme_inputs(self):
        with localcontext() as c:
            c.prec=100
            for i in (-256*P,-12*P,-P,-11,0,1,P//3,3*P,100*P):
                lo,hi=enclosing(i)
                x=(2*Decimal(i)/P).exp()
                target=(x-1)/(x+1)
                self.assertLessEqual(Decimal(lo)/B,target)
                self.assertLessEqual(target,Decimal(hi)/B)

    def test_recompute_exclusions(self):
        report=json.loads((HERE/'singleton.json').read_bytes())
        self.assertEqual(verify(),report)
        self.assertEqual(report['first_layer_coordinates'],48*86)

    def test_recompute_sparse_witness(self):
        rows=sparse()['results']
        best=min(rows,key=lambda r:r['n'])
        self.assertEqual(best['n'],11)
        self.assertGreaterEqual(best['gap'],2**-15)
        self.assertLess(F(best['cost']),F(25,64))
        self.assertTrue(best['restored'])


if __name__=='__main__':
    unittest.main()
