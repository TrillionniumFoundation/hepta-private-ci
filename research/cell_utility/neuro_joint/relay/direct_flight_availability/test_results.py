from unittest import TestCase
import json
from .run import HERE,DESK,lock,digest
from .agent import proof
from .report import RULES,FEES,KEYS,expectations,sensitivity


class Replay(TestCase):
    def test_identical(self):
        data,desk = [json.loads((v/"results.json").read_bytes()) for v in (HERE,DESK)]
        self.assertEqual(data["source"],lock())
        self.assertEqual(data["desk"],digest(desk))
        for role in ("original","exchanged"):
            current,original = [d[role]["observed"]["panels"] for d in (data,desk)]
            self.assertEqual(len(current),17)
            for p,b in zip(current,original,strict=True):
                self.assertEqual(p["pre_exercise"],b["pre_exercise"])
                for key in KEYS:
                    q = p["methods"][key]
                    self.assertEqual(q["proof"],proof(q["rows"]))
                    previous = b["methods"][key]["methods"]["next"][0]
                    self.assertEqual(len(q["rows"]),previous[7])
                    self.assertEqual(sum(x[3] for x in q["rows"]),previous[5])
                    self.assertEqual(sum(x[2] for x in q["rows"]),previous[6])

    def test_weighted(self):
        data = json.loads((HERE/"results.json").read_bytes())
        for role in ("original","exchanged"):
            for key in KEYS:
                schedules = [p["methods"][key]["rows"] for p in data[role]["observed"]["panels"]]
                n = sum(map(len,schedules))
                for fee in FEES:
                    for v in expectations(schedules,fee):
                        stats = v["totals"]
                        self.assertEqual(stats["none"][0],0)
                        self.assertEqual(stats["all"][2],64*n*v["p"])
                        for name,counts in stats.items():
                            self.assertEqual(counts[1],counts[2]+counts[3])
                            self.assertEqual(counts[1]+counts[4],256*n)
                            self.assertEqual(counts[0],counts[5]-sum(counts[6:9])-fee*counts[1])
                            self.assertEqual(counts[2]*4,counts[1]*v["p"])
                            self.assertLessEqual(counts[0],v["hindsight"])
                    for small,large,low,high in sensitivity(schedules,fee).values():
                        self.assertLessEqual(low,high)
