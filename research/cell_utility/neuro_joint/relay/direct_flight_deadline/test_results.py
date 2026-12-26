from unittest import TestCase
import json
from .retire import KEYS,RULES,price
from .run import HERE,FIXED,CUBE,lock,digest
from .report import summary


class Recorded(TestCase):
    def test_controls(self):
        data,fixed,cube = [json.loads((d/"results.json").read_bytes()) for d in (HERE,FIXED,CUBE)]
        self.assertEqual(data["source"],lock())
        self.assertEqual(data["fixed"],digest(fixed))
        self.assertEqual(fixed["cube"],digest(cube))
        for role in ("original","exchanged"):
            self.assertEqual(data[role]["physical"],fixed[role]["physical"])
            self.assertEqual(data[role]["observed"]["calendar"],price())
            panels,prior,old = [p[role]["observed"]["panels"] for p in (data,fixed,cube)]
            self.assertEqual(len(panels),17)
            for p,q,b in zip(panels,prior,old,strict=True):
                self.assertEqual(set(p["methods"]),set(KEYS))
                for key in KEYS:
                    selected = p["methods"][key]
                    ref = (b if key=="gate" else q)["methods"][key]["records"][255]
                    self.assertEqual(selected["original"]["record"],ref)
                    self.assertEqual(set(selected),set(RULES))
                    for rule,case in selected.items():
                        e,w,z,n,lost = case["record"]
                        self.assertEqual((e,z,lost),(ref[0],ref[2],0))
                        self.assertEqual(case["control"],selected["original"]["control"])
                        self.assertEqual(w,sum(case["prices"])+case["control"])
                        self.assertLessEqual(n,ref[3])
                    self.assertEqual(selected["deadline"]["record"][3]+
                                     selected["deadline"]["retired"].get("omitted",0),
                                     selected["shared"]["record"][3])
                    if key!="matched":
                        self.assertEqual(selected["deadline"],selected["shared"])
            for key in KEYS:
                a = summary(panels[1:],key,"original")[0]
                for rule in RULES:
                    v = summary(panels[1:],key,rule)[0]
                    self.assertEqual(v[0],a[0])
                    self.assertEqual(v[1],1000*v[0]-v[4])
