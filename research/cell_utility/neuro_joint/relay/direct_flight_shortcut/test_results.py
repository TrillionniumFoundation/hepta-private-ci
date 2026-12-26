from unittest import TestCase
import json
from .quick import CODECS
from .run import HERE,RANKED,digest,lock
from .report import KEYS,MODES,summary


class Recorded(TestCase):
    def test_tape(self):
        data,previous = [json.loads((d/"results.json").read_bytes()) for d in (HERE,RANKED)]
        self.assertEqual(data["source"],lock())
        self.assertEqual(data["ranked"],digest(previous))
        for role in ("original","exchanged"):
            self.assertEqual(data[role]["physical"],previous[role]["physical"])
            current,reference = [d[role]["observed"]["panels"] for d in (data,previous)]
            self.assertEqual(len(current),17)
            for p,b in zip(current,reference,strict=True):
                self.assertEqual(p["pre_exercise"],b["pre_exercise"])
                for key in KEYS:
                    for mode in MODES:
                        v = p["methods"][key][mode].copy()
                        n = v.pop("pure")
                        self.assertTrue(0<=n<=1848-v["fields"]["occupied"])
                        self.assertEqual(v,b["methods"][key][mode])

    def test_costs(self):
        data = json.loads((HERE/"results.json").read_bytes())
        for i,file in enumerate(("time.json","time_repeat.json")):
            clock = json.loads((HERE/file).read_bytes())
            self.assertEqual(clock["reverse"],i)
            for role in ("original","exchanged"):
                for key in KEYS:
                    for mode in MODES:
                        rows = clock[role]["pricing"][key][mode]
                        self.assertEqual(len(rows),17)
                        for row in rows:
                            for part in ("all","quotes"):
                                self.assertEqual(row[part].keys(),CODECS.keys())
                                for entry in row[part].values():
                                    self.assertEqual(len(entry),4)
                                    self.assertGreaterEqual(min(entry),0)
                        v = summary(data,clock,role,key,mode)
                        self.assertEqual(v["frames"],29568)
                        self.assertLessEqual(v["slower"],16)
                        t = v["all"]
                        self.assertEqual(t["extra"],t["cpu"][3]-t["cpu"][2])
                        self.assertEqual(t["threshold"] is None,t["extra"]<=0)
