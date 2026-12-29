"""Stress assumptions, exact matrix products and altered rational evidence."""
from copy import deepcopy
from fractions import Fraction as F
import json
import math
import unittest
from audit_bounds import OUT,validate
from certificate import enclosure,integer_matrix,np,ceiling,encode


class BoundsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original=json.loads((OUT/'RESULT.json').read_bytes())
        validate(cls.original)

    def test_exact_root(self):
        for q in [F(0),F(1,4),F(64,2560),F(2),F(65536)]:
            lo,hi=enclosure(q)
            self.assertLessEqual(lo*lo,q)
            self.assertGreaterEqual(hi*hi,q)
        self.assertEqual(enclosure(F(1,4)),(F(1,2),F(1,2)))

    def test_rounding(self):
        for x in (F(0),F(1,10),F(1,3),F(7,13),F(13,17),F(1,1<<53)):
            y=ceiling(x)
            self.assertGreaterEqual(F(y),x)
            self.assertLess(F(math.nextafter(y,-math.inf)),x)

    def test_integer_table(self):
        data=np.array([[.3,.8,-.125],[0.,-.1,.025]])
        a,den=integer_matrix(data)
        g=a.T@a
        for i in range(3):
            for j in range(3):
                direct=sum(F(float(x[i]))*F(float(x[j])) for x in data)
                self.assertEqual(F(g[i,j],den**2),direct)

    def test_downward_mutation(self):
        r=deepcopy(self.original)
        v=r['cases']['1B']['bound']['quantization']
        v['upper']=math.nextafter(v['upper'],-math.inf)
        with self.assertRaisesRegex(ValueError,'rounding'):validate(r)

    def test_overshoot_root(self):
        r=deepcopy(self.original)
        r['cases']['0.1B']['bound']['projection_multiplier']=encode(F(10000))
        with self.assertRaisesRegex(ValueError,'multiplier'):validate(r)

    def test_wrong_domain(self):
        r=deepcopy(self.original)
        r['includes_network_dynamics']=True
        with self.assertRaisesRegex(ValueError,'scope'):validate(r)


if __name__=='__main__':
    unittest.main()
