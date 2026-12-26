from unittest import TestCase
import json
from .recurrent import HERE,SEEDS,ALL


class RecurrentLedger(TestCase):
    def test_evidence(self):
        d,c = [json.loads((HERE/f"recurrent{suffix}.json").read_bytes()) for suffix in ("","_cost")]
        for seed in SEEDS:
            rec,t = d[str(seed)],c[str(seed)]
            self.assertEqual(set(rec["scores"]),set(ALL))
            for k,z in rec["scores"].items():
                for panel,n in (("start",1180),("rolling",8245),("end",4700)):
                    pair = z[panel]
                    o,p = pair["observed"],pair["feedback"]
                    self.assertEqual(o["all"]["rows"],n)
                    self.assertEqual(p["all"]["rows"],n)
                    for group in ("all","legacy","novel"):
                        self.assertEqual(o[group]["complete"],p[group]["complete"])
                    self.assertLessEqual(abs(p["all"]["correct"]-o["all"]["correct"]),pair["changed"])
                    self.assertLessEqual(pair["affected"],n-o["all"]["complete"])
                    if panel=="end":
                        self.assertEqual(p["requested"],[278,839,121])
                self.assertEqual(len(t["predict"][k]),12)
                if k!="closed":
                    self.assertEqual(len(t["fit"][k]),8)
                    self.assertEqual([sum(v) for v in zip(*t["fit"][k])],t["total"][k])
            a,b,u = [rec["scores"][k]["end"]["feedback"] for k in ("joint","bp","closed")]
            gates = dict(covered=min(a["correct"])>0,actions=sum(a["correct"])>sum(b["correct"]),
                         protected=u["legacy"]["complete"]-a["legacy"]["complete"]<=41,
                         whole=a["all"]["complete"]>b["all"]["complete"])
            self.assertEqual(gates,rec["checks"])
            self.assertEqual(t["faster"],t["total"]["joint"][0]<t["total"]["bp"][0])
            self.assertEqual(t["passed"],t["faster"] and all(gates.values()))
            self.assertFalse(t["passed"])
