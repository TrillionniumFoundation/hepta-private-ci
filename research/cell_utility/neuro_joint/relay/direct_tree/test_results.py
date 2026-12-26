from hashlib import sha256
import json
from unittest import TestCase

from .lock import HERE
from .network import ORDERS,STAGES,amounts,initial
from .replay import ARMS


class Results(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((HERE/"results.json").read_text())
        cls.prior = json.loads((HERE/"../direct_bitpack/results.json").read_text())["panels"]

    def test_binding(self):
        self.assertEqual(self.data["stages"],list(STAGES))
        self.assertEqual(self.data["arms"],{k:list(v) for k,v in ARMS.items()})
        source = json.loads((HERE/"source.json").read_text())
        self.assertEqual(source,self.data["source"])
        for name,h in source["code"].items():
            self.assertEqual(h,sha256((HERE/name).read_bytes()).hexdigest())
        self.assertEqual(set(self.data["panels"]),set(self.prior))

    def check_path(self,prior,root,case,k,trail):
        mode,scheme,paid = ARMS[k]
        active = initial(root,mode)
        ids = [j for j in range(8) if j!=root]
        star = mode=="star"
        budget,low,stop = 0,None,0
        self.assertEqual(len(trail["waves"]),4)
        for t,wave in enumerate(trail["waves"]):
            self.assertEqual(ORDERS[wave["order"]],active)
            old = prior["waves"][t]
            lengths = [old["frames"]["prefix"][i][-1][0] for i in ids]
            if mode in ("long","short") and t!=3:
                sign = -1 if mode=="long" else 1
                ranked = sorted(range(7),key=lambda i:(sign*lengths[i],i))
                target = ranked[:3]+sorted(ranked[3:],key=lambda i:(-sign*lengths[i],i))
            else:
                target = list(active)
            ordered = [ids[j] for j in active]
            active = ORDERS[wave["next"]]
            self.assertEqual(list(active),target)
            expected = {(root,i) for i in (ids if star else ordered[:3])}
            if not star:
                expected |= {(ordered[i],ordered[j]) for i,j in ((0,3),(0,4),(1,5),(2,6))}
            self.assertEqual({tuple(row[:2]) for row in wave["edges"]},expected)
            d = amounts(wave["edges"],root)
            self.assertEqual(d["stages"][1],1148)
            self.assertEqual(d["stages"][3],301+14*paid)
            self.assertEqual(d["stages"][4],147+7*paid)
            self.assertEqual(d["hops"],5 if star else 10)
            self.assertTrue(d["critical"]<=621 if star else d["critical"]>=(792 if paid else 786))
            if star:
                self.assertEqual(d["bill"],old["bills"]["prefix"]["python"][root][1]-63+21*paid)
                self.assertEqual(wave["types"],[0,0])
            else:
                self.assertLessEqual(max(wave["types"]),3)
                if scheme=="bundle":
                    extra = sum(lengths[i]-20 for i in ORDERS[wave["order"]][3:])+28
                    self.assertEqual(d["stages"][0],sum(lengths)+extra)
                    self.assertEqual(wave["types"][0],0)
                if scheme!="both":
                    self.assertEqual(d["stages"][2],437)
                    self.assertEqual(wave["types"][1],0)
                else:
                    self.assertTrue(324<=d["stages"][2]<=437)
            c = old["bills"]["prefix"]["python"][root][0]
            self.assertEqual(c,case["credits"][t])
            if not stop:
                budget += c-d["bill"]
                low = budget if low is None else min(low,budget)
                if budget<0:
                    stop = t+1
        self.assertEqual(trail["stop"],[stop,low])

    def test_routes(self):
        for key,group in self.data["panels"].items():
            self.assertEqual(len(group),8)
            for root,case in enumerate(group):
                self.assertEqual(set(case["routes"]),set(ARMS))
                for k,trail in case["routes"].items():
                    self.check_path(self.prior[key],root,case,k,trail)

    def test_timing(self):
        for name in ("timing.json","timing_repeat.json"):
            clock = json.loads((HERE/name).read_text())
            self.assertEqual(set(clock["panels"]),set(self.prior))
            for panel in clock["panels"].values():
                self.assertEqual(len(panel["roots"]),8)
                for row in panel["roots"]:
                    self.assertEqual(set(row),set(ARMS))
                    self.assertGreater(min(row.values()),0)
