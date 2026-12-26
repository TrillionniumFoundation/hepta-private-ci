from unittest import TestCase
import json
from .run import HERE,CALENDAR,lock,digest
from .end import KEYS,RULES
from .report import summary


class Recorded(TestCase):
    def test_bills(self):
        data,baseline = [json.loads((d/"results.json").read_bytes()) for d in (HERE,CALENDAR)]
        self.assertEqual(data["source"],lock())
        self.assertEqual(data["calendar"],digest(baseline))
        for role in ("original","exchanged"):
            self.assertEqual(data[role]["physical"],baseline[role]["physical"])
            panels,prior = [v[role]["observed"]["panels"] for v in (data,baseline)]
            self.assertEqual(len(panels),17)
            for p,b in zip(panels,prior,strict=True):
                for key in KEYS:
                    methods = p["methods"][key]
                    right = methods["deadline"]["record"]
                    self.assertEqual(right,b["methods"][key]["deadline"]["record"])
                    self.assertEqual(methods["broadcast"],methods["expired"])
                    for mode in RULES:
                        v = methods[mode]
                        e,w,z,q,u = v["record"]
                        self.assertEqual(q,right[3])
                        self.assertEqual(u,0)
                        self.assertEqual(w,sum(v["prices"])+v["control"])
                        self.assertEqual(e&~right[0],0)
                        self.assertEqual((right[0]&~e).bit_count(),v["details"].get("missed",0))
                        if mode not in ("wrong","deadline"):
                            self.assertEqual(e,right[0])
                            self.assertEqual(v["changed"],methods["broadcast"]["changed"])
                            self.assertEqual(v["control"],methods["broadcast"]["control"])
                            self.assertLessEqual(w,methods["broadcast"]["record"][1])
            for key in KEYS:
                a = summary(panels,key,"buyer")
                b = summary(panels,key,"wrong")
                self.assertEqual(a[0]-b[0],b[-1])
