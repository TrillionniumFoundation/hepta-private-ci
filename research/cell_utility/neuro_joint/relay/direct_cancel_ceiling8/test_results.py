from fractions import Fraction as F
import json
from unittest import TestCase
from .run import HERE,lock
from .limit import BYTE,READ,QUANT,LAW,prices
from .analysis import QUOTAS


class TestResults(TestCase):
    def setUp(self):
        outcome = json.loads((HERE/"results.json").read_bytes())
        self.assertEqual(outcome["source"],lock())
        self.data = outcome["scenarios"]
        self.assertEqual(len(self.data),8)

    def test_laws(self):
        for tag,entries in self.data.items():
            deploy = 2 if tag.endswith("/combined") else 1
            for k in QUOTAS:
                row = entries[str(k)]
                A,W = row["calls"],row["wire"]
                self.assertEqual(row["deployments"],deploy)
                for view,group in row["views"].items():
                    n = A if view=="paid" else row["events"]
                    self.assertEqual(n,sum(row["bits"][view].values()))
                    self.assertEqual(group["pool"]["fixed"],group["iid"]["fixed"])
                    for law,r in group.items():
                        B,L,S = (F(*r[v]) for v in ("fixed","local","sync"))
                        self.assertLessEqual(B,L)
                        self.assertLessEqual(L,S)
                        if law!="pool":
                            self.assertEqual(L,S)
                        if law=="iid":
                            self.assertEqual(B,S)
                        self.assertLessEqual(S,2*n)
                        t = prices(r,A,W)
                        self.assertEqual(W*t["byte_increment"],S-L)
                        self.assertEqual(A*t["read_sync"]+W*BYTE,S)
                        self.assertEqual(A*READ+W*t["byte_sync"],S)
                        e = F(n,2*QUANT**2)
                        test = r["tests"]
                        if test["extra"]=="yes":
                            self.assertGreater(S-L-W*BYTE,e)
                        if test["extra"]=="no":
                            self.assertTrue(S==L or S-L-W*BYTE<=-e)
                        for arm,g,c in (("local",L,0),("sync",S,W*BYTE)):
                            fee = A*READ+c
                            for field,d in (("free",fee),("reads_free",c),("with_census",fee+deploy*2000*READ)):
                                actual = test[arm][field]
                                self.assertEqual(actual=="yes",g>d+e)
                                self.assertEqual(actual=="no",g<=d)

    def test_sides(self):
        for order in ("fixed","reverse"):
            for k in QUOTAS:
                a,b,c = (self.data[order+"/"+v][str(k)] for v in ("side0","side1","combined"))
                for field in ("calls","events","wire"):
                    self.assertEqual(c[field],a[field]+b[field])
                for view in ("paid","all"):
                    for law in LAW:
                        for field in ("fixed","local","sync"):
                            x,y,z = [F(*row["views"][view][law][field]) for row in (a,b,c)]
                            self.assertEqual(x+y,z)
