from hashlib import sha256
from unittest import TestCase
import json
from .run import HERE,lock
from .rows import PRIMARY,BASIC,TAGS,ARMS,Q,SETUP
from .replay import ORDERS
from .score import (BASE_IDS,PRIMARY_ID,SCOPES,GROUPS,READ,BYTE,UNIT,FACTOR)


class Test(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fit = json.loads((HERE/"fit.json").read_bytes())
        raw = (HERE/"selection.json").read_bytes()
        cls.selection = json.loads(raw)
        cls.receipts = cls.selection["choice"]["prices"]
        result = json.loads((HERE/"results.json").read_bytes())
        if result["selection"]!=sha256(raw).hexdigest():
            raise ValueError("choice")
        cls.evaluation = result["evaluation"]

    def test_freeze(self):
        self.assertEqual(self.fit["source"],lock())
        self.assertEqual({k:self.selection[k] for k in self.fit},self.fit)
        self.assertEqual(self.selection["choice"]["tags"],list(TAGS))
        self.assertEqual(self.evaluation["primary"],PRIMARY)
        self.assertEqual(self.evaluation["compared"],list(BASIC))
        self.assertEqual(self.evaluation["observations"],22208)
        data = self.fit["fit"]
        self.assertEqual(data["dates"],30)
        self.assertEqual(data["booked"]+data["new"],9000)
        for k,r in data["panels"].items():
            if k!="full":
                self.assertEqual(r["number_overlap"],0)
            for order in ORDERS:
                receipt = self.receipts[order+"/"+k]
                self.assertEqual(receipt["rounds"],max(r["loads"]))
                self.assertEqual(receipt["network"]["wire"],644*(max(r["loads"])//8))
                self.assertEqual(receipt["calls"]["queries"],sum(r["loads"]))
                self.assertEqual(receipt["calls"]["cold"],sum(min(n,8) for n in r["loads"]))
                self.assertGreaterEqual(receipt["calls"]["gradient_checks"],18*r["count"])

    def test_components(self):
        rows = self.evaluation["scenarios"]
        for order in ORDERS:
            prefix = order+"/"
            sides = [rows[prefix+k] for k in ("side0","side1")]
            combined = rows[prefix+"combined"]
            for key in ("paid","free_or_matched","bytes","total_cost","hits"):
                self.assertEqual(combined[key],[a+b for a,b in zip(*(v[key] for v in sides),strict=True)])
            for g in GROUPS:
                self.assertEqual(combined["loss"][g],[a+b for a,b in
                                 zip(*(v["loss"][g] for v in sides),strict=True)])
            self.assertEqual(combined["groups"]["total"],5552)
            self.assertEqual(combined["loss"]["total"][-1],rows[prefix+"full"]["loss"]["total"][-1])

    def test_cost(self):
        rows = self.evaluation["scenarios"]
        self.assertEqual(len(rows),8)
        self.assertEqual(self.evaluation["success"],all(r["paid_min"]>0 for r in rows.values()))
        for tag,row in rows.items():
            order,scope = tag.split("/")
            members = SCOPES[scope]
            count = row["groups"]["total"]
            self.assertEqual(row["reads"],count+len(members)*5320)
            wire = sum(self.receipts[order+"/"+s]["network"]["wire"] for s in members)
            expected = [len(members)*SETUP[p]+(wire if s else 0) for p,s,k,m in ARMS]+[0]
            self.assertEqual(row["bytes"],expected)
            total = row["loss"]["total"]
            all_costs = [FACTOR*x+expected[i]*BYTE+READ*row["reads"] for i,x in enumerate(total)]
            self.assertEqual(row["total_cost"],all_costs)
            self.assertEqual(row["paid"],[v-all_costs[PRIMARY_ID] for v in all_costs])
            self.assertEqual(row["paid_min"],min(row["paid"][i] for i in BASE_IDS))
            self.assertEqual(row["matched_min"],FACTOR*(min(total[i] for i in BASE_IDS)-total[PRIMARY_ID]))
            self.assertEqual(row["free_calendar"],FACTOR*total[-1]-all_costs[PRIMARY_ID])
            self.assertTrue(all(0<=v<=2*Q*Q*count for v in total))
            self.assertTrue(all(sum(v)==count for v in row["paired"]))
            self.assertEqual(row["paired"][PRIMARY_ID],[0,count,0])
            self.assertEqual(UNIT,Q**2*FACTOR)
