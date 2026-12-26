from unittest import TestCase
from .report import stats,runtime
from .run import HERE,TARGET,lock,digest
from .meter import KEYS,MODES
import json


class Recorded(TestCase):
    def test_charges(self):
        data,base = [json.loads((d/"results.json").read_bytes()) for d in (HERE,TARGET)]
        self.assertEqual(data["source"],lock())
        self.assertEqual(data["target"],digest(base))
        for role in ("original","exchanged"):
            self.assertEqual(data[role]["physical"],base[role]["physical"])
            panels,before = [d[role]["observed"]["panels"] for d in (data,base)]
            self.assertEqual(len(panels),17)
            for panel,old in zip(panels,before,strict=True):
                for key in KEYS:
                    pair = panel["methods"][key]
                    for mode in MODES:
                        q = pair[mode]
                        self.assertEqual(q["old"],old["methods"][key][mode]["record"])
                        e,w,z,n,r = q["record"]
                        self.assertEqual([e,w+q["saved"],z,n,r],q["old"])
                        d = q["fields"]
                        self.assertEqual(d["frames"],132*14)
                        self.assertGreaterEqual(d["quotes"],d["occupied"])
                        self.assertGreaterEqual(d["occupied"],max(d["single"],d["wide"],d["mixed"]))
                        for prefix in ("old","new"):
                            self.assertEqual(d[prefix],d[prefix+"_up"]+d[prefix+"_down"])
                        self.assertLessEqual(d["new_up"],d["old_up"])
                        self.assertLessEqual(d["new_down"],d["old_down"])
                        self.assertEqual(q["saved"],d["old"]-d["new"])
                    full,narrow = [pair[k]["fields"] for k in MODES]
                    self.assertEqual([full[k] for k in ("support","old_up","new_up")],
                                     [narrow[k] for k in ("support","old_up","new_up")])

    def test_measurement(self):
        data = json.loads((HERE/"results.json").read_bytes())
        for i,name in enumerate(("time.json","time_repeat.json")):
            v = json.loads((HERE/name).read_bytes())
            self.assertEqual(v["reverse"],i)
            for role in ("original","exchanged"):
                for key in KEYS:
                    for mode in MODES:
                        rows = v[role]["pricing"][key][mode]
                        self.assertEqual(len(rows),17)
                        savings = stats(data[role]["observed"]["panels"][1:],key,mode)[2]
                        self.assertTrue(0<=savings[1]<=savings[2]<=savings[3])
                        for entry in runtime(rows[1:],savings[0]).values():
                            self.assertGreater(min(entry[:4]),0)
                            self.assertEqual(entry[-1] is None,entry[4]<=0)
