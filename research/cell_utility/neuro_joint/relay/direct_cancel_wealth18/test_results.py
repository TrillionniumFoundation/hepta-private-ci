import json
from math import log,log1p
from unittest import TestCase
from .run import HERE,lock
from .weights import Q,W,RULES


class Test(TestCase):
    def test_literal_updates(self):
        selection = json.loads((HERE/"selection.json").read_bytes())
        self.assertEqual(selection["source"],lock())
        choice = selection["choice"]
        self.assertEqual(len(choice["updates"]),48)
        self.assertEqual(sum(choice["reads"].values()),3440)
        for group in choice["updates"].values():
            for support,updates in group.items():
                self.assertEqual(set(updates),set(RULES))
                for key,policy in updates.items():
                    if key=="uniform":
                        self.assertEqual(policy["changes"],0)
                    if key!="gradient":
                        self.assertGreater(policy["low"],0)
                    self.assertLessEqual(policy["high"],W)
                    if policy["changes"]:
                        self.assertLess(policy["low"],W//len(support))
                        self.assertGreater(policy["high"],W//len(support))

    def test_centered_gradient_and_rounding(self):
        from fractions import Fraction as F
        from .weights import reserve
        w = (W-3,1,1,1)
        identical = ((Q,0,0),)*4
        self.assertEqual(reserve(w,identical,1),(W-122,41,41,40))
        for rows in (identical,((Q,0,0),(0,Q,0),(0,0,Q),(1,2,Q-3))):
            for label in range(3):
                for d in (2,4):
                    p = [F(sum(a*b for a,b in zip(w,col)),W*Q) for col in zip(*rows)]
                    gradient = [2*sum((p[j]-int(label==j))*F(v,Q) for j,v in enumerate(q))
                                for q in rows]
                    shift = sum(F(a,W)*b for a,b in zip(w,gradient))
                    exact = [F(a,W)*(1+(shift-b)/(2*d)) for a,b in zip(w,gradient)]
                    direct = [F(a,W)*(1+sum((int(label==j)-p[j])*(F(x,Q)-p[j])
                              for j,x in enumerate(q))/d) for a,q in zip(w,rows)]
                    self.assertEqual(exact,direct)
                    updated = reserve(w,rows,label,d)
                    tv = sum(abs(v-F(u,W)) for v,u in zip(exact,updated))/2
                    self.assertLessEqual(tv,F(9,d*Q))

    def test_reports(self):
        r = json.loads((HERE/"results.json").read_bytes())
        self.assertEqual(r["choice"],json.loads((HERE/"selection.json").read_bytes())["choice"])
        for label,row in r["evaluation"]["panels"].items():
            self.assertEqual(row["receivers"],16 if label.endswith("unseen") else 8)
            for support,methods in row["supports"].items():
                for rule,a in methods["rules"].items():
                    self.assertEqual(a["best"],min(a["gross"]))
                    self.assertEqual(a["best_priced"],min(a["net"]))
                    self.assertEqual(a["in_support"],min(a["gross"][int(i)] for i in support))
                    for i,charge in enumerate(row["bytes"]):
                        self.assertEqual(sum(a["receiver"][i][:3]),row["receivers"])
                        self.assertLessEqual(abs(a["gross"][i]-a["net"][i]-
                             (methods["bytes"]-charge)*10**7),1)
                    if rule in ("step4","step8"):
                        k = len(support)
                        t = row["tasks"]
                        h = 4 if rule=="step4" else 8
                        cap = h*(row["receivers"]*log(k)-t*log1p(-6/Q))+4*t/Q
                        self.assertLessEqual(-a["receiver_oracle"]/Q**2,cap)
