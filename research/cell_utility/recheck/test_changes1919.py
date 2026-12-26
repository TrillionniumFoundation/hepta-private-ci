import unittest
import json
from fractions import Fraction as F
from .changes1919 import HERE,verify_value


class Independent(unittest.TestCase):
    def setUp(self):
        self.z=json.loads((HERE/"changes1919.json").read_bytes())

    def test_counts(self):
        for k,counts in (("hepta",[477,310,5642973,170,0]),("chain",[164,159,1085266,36,0])):
            self.assertEqual([sum(r.get(n,0) for r in self.z[k].values())
                              for n in ("paths","read","bytes","json","invalid_json")],counts)

    def test_games(self):
        self.assertEqual(self.z["games"]["limited/perfect"],
                         dict(gain=112,peak=146,forced="57",optional="217/5"))
        self.assertTrue(all(0<F(a["optional"])<=F(a["forced"]) for a in self.z["games"].values()))
        v=[0]+[5]*31
        x=dict(values=v,full=5,shapley=["1"]*5,optimum=dict(
               allocation=["1"]*5,average="5",tight=[1,2,4,8,16],
               dual={str(1<<k):"1/5" for k in range(5)},epsilon="4"))
        self.assertEqual(verify_value(v,x),"4")
        x["optimum"]["dual"]={"1":"1"}
        self.assertRaises(ValueError,verify_value,v,x)

    def test_limits(self):
        a=self.z["rank"]
        self.assertGreater(a["rank_miss"],.05)
        self.assertLess(a["rank_miss"],a["old_miss"])
        self.assertLess(a["size"],.001)
        self.assertGreater(a["power"],.9635)
        x=self.z["dense"]
        self.assertEqual(x["entries"],36)
        self.assertLess(x["false"],10**29)
        self.assertGreater(x["old"],10**29)
        self.assertEqual(self.z["use"]["received"],4)
        self.assertIsNone(self.z["use"]["rate"])

    def test_transfer(self):
        self.assertEqual(self.z["london"]["parent"],[-27384608,646,38])
        self.assertEqual(self.z["london"]["D"],[132629,-14,17])
        for call,total,relative in self.z["ratios"]:
            self.assertTrue(call>total>1>relative)
        self.assertEqual(self.z["ndu"],110)
