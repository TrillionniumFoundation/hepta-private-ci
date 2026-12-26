import json
from unittest import TestCase
from .run import HERE,DESK,lock,digest
from .report import MODES,stats,timing


class Records(TestCase):
    def test_wire(self):
        data,prior = [json.loads((path/"results.json").read_bytes()) for path in (HERE,DESK)]
        self.assertEqual(data["source"],lock())
        self.assertEqual(data["desk"],digest(prior))
        for role in ("original","exchanged"):
            panels = data[role]["observed"]["panels"]
            self.assertEqual(len(panels),17)
            self.assertEqual(data[role]["observed"]["interruption"],
                             {"incomplete":"missing scheduler confirmation"})
            for current,before in zip(panels,prior[role]["observed"]["panels"],strict=True):
                m = current["methods"]
                ref = before["methods"]["matched"]
                self.assertEqual(set(m),set(MODES))
                for k,v in m.items():
                    row = ref["full"] if k=="full" else ref["methods"]["late" if k=="loss" else k][0][:5]
                    self.assertEqual(v["record"],row)
                    self.assertEqual(m["full"]["sales"],v["sales"])
                    self.assertEqual(v["statuses"],v["phases"]["map"][1])
                    self.assertEqual(v["positive"],0 if k=="loss" else v["statuses"])
                    self.assertEqual(v["support"],m["full"]["support"])
                    self.assertEqual(v["fixed"],m["full"]["fixed"])
                    self.assertEqual(v["total"],[sum(row[j]+row[j+2] for row in v["loads"]) for j in (0,1)])
                    self.assertEqual(v["total"],[sum(v["support"])+v["record"][1]+v["fixed"][0],
                                                2016+v["record"][2]+v["fixed"][1]])
                self.assertEqual(m["now"]["total"][0],m["next"]["total"][0])
                self.assertEqual(m["now"]["total"][1]-m["next"]["total"][1],m["now"]["statuses"])
                self.assertEqual(m["full"]["prices"],m["loss"]["prices"])
            self.assertEqual(stats(panels,"next")["accepted"],stats(panels,"loss")["statuses"])

    def test_cpu(self):
        for i,name in enumerate(("time.json","time_repeat.json")):
            clock = json.loads((HERE/name).read_bytes())
            self.assertEqual(clock["reverse"],i)
            total = 0
            for role in ("original","exchanged"):
                for key in MODES:
                    rows = clock[role][key]
                    self.assertEqual(len(rows),17)
                    for r in rows:
                        self.assertEqual(r["total_cpu"],r["complete"][1]+r["child_cpu"])
                        total += r["child_cpu"]
                        self.assertLessEqual(r["desk"]["mapping"][1],r["desk"]["exchange"][1])
                    self.assertGreater(timing(rows)["instrumentation_bytes"],0)
            self.assertGreaterEqual(clock["child_cpu"],total-1000)
