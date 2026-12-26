from unittest import TestCase
import json
from .run import HERE,PRIOR_TABLE,lock,digest
from .report import KEYS,MODES,VARIANTS,DEMAND,summary


class Recorded(TestCase):
    def test_bill(self):
        data,control = [json.loads((d/"results.json").read_bytes()) for d in (HERE,PRIOR_TABLE)]
        self.assertEqual(data["source"],lock())
        self.assertEqual(data["table"],digest(control))
        for role in ("original","exchanged"):
            self.assertEqual(data[role],control[role])
            self.assertEqual(len(data[role]["observed"]["panels"]),17)

    def test_profile(self):
        data = json.loads((HERE/"results.json").read_bytes())
        for i,file in enumerate(("time.json","time_repeat.json")):
            clock = json.loads((HERE/file).read_bytes())
            self.assertEqual(clock["reverse"],i)
            self.assertGreater(clock["final_cleanup"][1],0)
            for role in ("original","exchanged"):
                panels = data[role]["observed"]["panels"]
                for key in KEYS:
                    for mode in MODES:
                        rows = clock[role]["pricing"][key][mode]
                        items = [p["methods"][key][mode] for p in panels]
                        self.assertEqual(len(rows),17)
                        for p,r in zip(items,rows,strict=True):
                            first,_,_,_,later,*_ = r["profile"]["literal"]["packet"]
                            self.assertLessEqual(first+later,p["prices"])
                            self.assertLessEqual(first,132)
                            for name in VARIANTS:
                                self.assertEqual(r[name+"_held"][2:],[0]*5)
                                self.assertEqual(len(r[name+"_auto"]),7)
                                v = r["profile"][name]
                                self.assertEqual(v["packet"][::4],[first,later])
                                if name not in DEMAND:
                                    continue
                                self.assertEqual(len(v["counts"]),8)
                                builds,hits = [a[0] for a in v["access"]]
                                self.assertEqual(sum(a for a,b in v["counts"]),2*(first+later))
                                self.assertEqual(sum(b for a,b in v["counts"]),hits)
                                self.assertEqual(builds+hits,2*(first+later))
                                self.assertEqual(v["counts"][0],[first+later,0 if name=="cold" else later])
                                if name=="cold":
                                    self.assertEqual(hits,0)
                                else:
                                    self.assertEqual(v["counts"],r["profile"]["index"]["counts"])
                                    self.assertLessEqual(builds,8*first)
                        v = summary(items[1:],rows[1:])
                        for suffix in ("auto","held"):
                            a = v[suffix]
                            for n in VARIANTS:
                                self.assertEqual(a[n]["excess"],a[n]["times"][1]-a["literal"]["times"][1])
