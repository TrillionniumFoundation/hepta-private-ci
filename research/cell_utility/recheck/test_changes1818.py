from fractions import Fraction as F
import json
import unittest
from .changes1818 import HERE,ledger


class Followup(unittest.TestCase):
    def setUp(self):
        self.x=json.loads((HERE/"changes1818.json").read_bytes())

    def test_blobs(self):
        for k,counts in (("hepta",[861,607,12687957,223,2]),("chain",[200,192,4322697,65,0])):
            values=self.x[k].values()
            self.assertEqual([sum(row.get(n,0) for row in values)
                              for n in ("paths","read","bytes","json","invalid_json")],counts)
        self.assertEqual(len(self.x["invalid"]),2)
        self.assertEqual(self.x["coordinator"]["files"],60)
        self.assertEqual(self.x["coordinator"]["bytes"],790718)

    def test_price(self):
        part=self.x["choices"]
        self.assertEqual(part["regret"],360)
        self.assertEqual(part["best"],{"logged":"bp/bp","self":"bp/softmax"})
        a,b=(part["frontier"][k] for k in ("newton","bp"))
        p=F(part["price_of_failure"])
        self.assertEqual(p,F(209,70))
        self.assertEqual(a[0]+p*a[1],b[0]+p*b[1])
        for w,d in part["choice"].values():
            self.assertTrue(any(w>=x and d>=y for x,y in (a,b)))

    def test_learning(self):
        data=self.x["learning"]
        self.assertEqual(data["effect"],-975203)
        self.assertEqual(data["excess"],max(data["control_gaps"].values()))
        self.assertEqual(data["control_gaps"]["follow"],0)
        self.assertEqual(data["control_gaps"]["learners_0"],-640406)
        self.assertEqual(self.x["cost"]["direct_beats_cg"],[11,11,12,10])
        self.assertEqual(self.x["cost"]["passed"],dict(direct=16,bp=4,cg=16))

    def test_withdraw(self):
        entry=dict(average_gain="1",aligned=["1"]*6,withdrawal_sum="3",
                   contributions=dict(prefix=[0,1,1,-1],withdraw=[0,1,1,1]))
        self.assertEqual(ledger({"test":entry})["test"]["withdrawal_minus_gain"],"2")
        entry["contributions"]["prefix"]=[0,1,1,1]
        self.assertRaises(ValueError,ledger,{"test":entry})
        self.assertEqual(self.x["shares"]["perfect"]["withdrawal_minus_gain"],"23/6")
