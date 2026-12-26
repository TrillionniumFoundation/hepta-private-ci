from unittest import TestCase
import json
from .run import HERE,RANKED,lock,digest
from .report import KEYS,MODES,VARIANTS,summary


class Recorded(TestCase):
    def test_bill(self):
        data,baseline = [json.loads((d/"results.json").read_bytes()) for d in (HERE,RANKED)]
        self.assertEqual(data["source"],lock())
        self.assertEqual(data["ranked"],digest(baseline))
        for role in ("original","exchanged"):
            a,b = [v[role]["observed"]["panels"] for v in (data,baseline)]
            self.assertEqual(len(a),17)
            for p,q in zip(a,b,strict=True):
                for key in KEYS:
                    for mode in MODES:
                        x,y = [row["methods"][key][mode] for row in (p,q)]
                        for field in ("old","record","saved"):
                            self.assertEqual(x[field],y[field])
                        self.assertEqual(x["prices"],y["fields"]["quotes"])
                        self.assertEqual(x["frames"],1848)
                        self.assertEqual(x["mixed"],y["fields"]["mixed"])

    def test_timers(self):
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
                        self.assertEqual(len(rows),17)
                        for p,r in zip(panels,rows,strict=True):
                            self.assertEqual(r["setup"][9],p["methods"][key][mode]["prices"])
                            self.assertGreater(r["setup"][8],0)
                            for name in VARIANTS:
                                self.assertEqual(r[name+"_held"][4:],[0]*5)
                                self.assertEqual(len(r[name+"_auto"]),9)
                        v = summary(panels[1:],rows[1:],key,mode)
                        for suffix in ("auto","held"):
                            row = v[suffix]
                            self.assertEqual(row["excess"][1],row["cpu"][2]-row["cpu"][0]+v["setup"][1])
