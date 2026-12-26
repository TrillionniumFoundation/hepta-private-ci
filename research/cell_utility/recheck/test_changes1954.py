from unittest import TestCase
import json
from .changes1954 import HERE,selection,analyze
from fractions import Fraction as F


class Transfer(TestCase):
    def setUp(self):
        self.z=json.loads((HERE/"changes1954.json").read_text())

    def test_flips(self):
        for a in range(5):
            for b in range(4):
                for c in range(5):
                    plus=selection((a,b,c))
                    minus=selection((c,b,a))
                    self.assertEqual(len(plus),13)
                    for k,p in plus.items():
                        self.assertTrue(0<=p<=1)
                        self.assertEqual(p+minus[k],1)
        self.assertEqual(selection([4,1,4])["clear"],F(1,2))

    def test_losses(self):
        r=self.z["ballot"]
        self.assertEqual([r["laws"],r["metric_checks"]],[624,312])
        self.assertEqual(r["gain_pp"]["own-all/component"]["central"],[.149684,-.108368])
        self.assertEqual(self.z["delta"]["exact"],[408,-56,4])
        self.assertEqual(self.z["delta"]["perfect"],[-9,-6,11])
        self.assertEqual(self.z["other"]["saved"],[2602,-4847,-1646])
        self.assertEqual(self.z["other"]["retention"]["K4"],[714126,22])

    def test_truncation(self):
        self.assertEqual(self.z["plan_sizes"],[4086,5923])
        self.assertRaises(ValueError,analyze,{"partial":b"{}"})
        self.assertRaises(ValueError,analyze,{"partial":b"{,}"})
