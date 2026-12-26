from unittest import TestCase
import json
from .run import HERE,FIXED,CUBE,lock,digest
from .bounds import SHIFTS,OBJECTIVES,FIELDS,select,combine,slots
from .report import report_group


class Recorded(TestCase):
    def test_envelope(self):
        data,prior,cube = [json.loads((d/"results.json").read_bytes()) for d in (HERE,FIXED,CUBE)]
        self.assertEqual(data["source"],lock())
        self.assertEqual(data["fixed"],digest(prior))
        self.assertEqual(prior["cube"],digest(cube))
        for role in ("original","exchanged"):
            item = data[role]["observed"]
            self.assertEqual(data[role]["physical"],prior[role]["physical"])
            self.assertEqual(item["fields"],list(FIELDS))
            self.assertEqual(item["objectives"],list(OBJECTIVES))
            panels,fixed,old = [p[role]["observed"]["panels"] for p in (data,prior,cube)]
            self.assertEqual(len(panels),17)
            for p,q in zip(panels,fixed,strict=True):
                self.assertEqual([e for e,k in p["events"]],q["events"])
                self.assertEqual(len({(e//384,e%8) for e,k in p["events"]}),len(p["events"]))
                base = q["methods"]["matched"]["records"][-1]
                minimum = q["methods"]["local"]["records"][-1][0]
                self.assertEqual(combine(p["rotation"])+[0],base)
                self.assertEqual(len(p["rotation"]),12)
                self.assertEqual(len(p["trials"]),6)
                self.assertEqual(len(p["daily"]),4)
                for arm in [*p["trials"],*p["daily"],p["slot"]]:
                    self.assertEqual(len(arm),12)
                    self.assertEqual(minimum&~combine(arm)[0],0)
                choices = []
                possible = 0
                for d in range(12):
                    rows = [p["trials"][a][d] for a in SHIFTS]
                    self.assertEqual(p["rotation"][d],rows[d%6])
                    self.assertEqual({v[3] for v in rows},{p["slot"][d][3]})
                    delta,actual,union = slots(d,p["events"],rows)
                    possible |= union
                    choices.extend([d,k,a] for k,a in sorted(delta.items()))
                    self.assertEqual(p["slot"][d][0],actual)
                    for j in range(4):
                        self.assertEqual(p["daily"][j][d],rows[select(rows,d,j)])
                self.assertEqual(possible,p["union"])
                self.assertEqual(choices,p["choices"])
            for a,b in ((0,1),(1,17)):
                group = report_group(panels[a:b],fixed[a:b],old[a:b])
                for j in range(4):
                    self.assertGreaterEqual(group["constant"][j],group["common"][j])
                    self.assertGreaterEqual(group["daily"][j],group["constant"][j])
                    self.assertGreaterEqual(group["daily"][j],group["rotation"][j])
                for j,upper in enumerate(group["cheap_bound"],1):
                    self.assertGreaterEqual(upper,group["daily"][j])
                    self.assertGreaterEqual(upper,group["slot"][j])
                self.assertGreaterEqual(group["slot"][0],group["daily"][0])
                self.assertGreaterEqual(group["possible"],group["slot"][0])
                self.assertEqual(len(group["lost"]),group["eligible"]-group["possible"])
