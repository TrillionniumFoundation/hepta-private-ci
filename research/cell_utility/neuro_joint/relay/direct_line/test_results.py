import json
from unittest import TestCase

from prefix import DOMAINS
from ..teacher_transfer.streams import ARMS,TEACHERS
from .fit import FIELDS
from .lock import HERE
from .scoring import summary
from .solver import METHODS,PRIMARY
from .wire import wire_plan


def read(name):
    return json.loads((HERE/(name+".json")).read_text())


class Audit(TestCase):
    def test_training(self):
        frozen = read("frozen")
        costs = read("../direct_rows/results")["panels"]
        self.assertEqual(frozen["source"],read("source"))
        self.assertEqual(tuple(frozen["fields"]),FIELDS)
        self.assertEqual(len(frozen["panels"]),24)
        for key,row in frozen["panels"].items():
            self.assertEqual(row["cap"],costs[key]["cap"])
            self.assertEqual(set(row["variants"]),set(METHODS))
            for start,item in row["anchors"].items():
                plan = wire_plan(int(start),8,False,row["cap"])
                self.assertEqual(item["spent"],plan["setup"])
            for name,v in row["variants"].items():
                params = METHODS[name]
                plan = wire_plan(*params,row["cap"])
                self.assertEqual(plan,v["plan"])
                if plan["rounds"]==0:
                    self.assertNotIn("steps",v)
                    continue
                self.assertEqual(len(v["steps"]),plan["rounds"])
                self.assertEqual(v["spent"],plan["setup"]+plan["rounds"]*plan["step"])
                self.assertEqual(v["spent"],sum(v["costs"].values()))
                self.assertLessEqual(v["spent"],row["cap"])
                loss = row["anchors"][str(params[0])]["loss"]
                for step in v["steps"]:
                    self.assertLessEqual(step[3],step[4])
                    self.assertEqual(step[1],step[4]<0)
                    self.assertAlmostEqual(step[2],loss,places=8)
                    self.assertAlmostEqual(step[5],loss+(step[3] if step[1] else 0),places=8)
                    loss = step[5]
                    self.assertLessEqual(loss-row["center"]["loss"],step[8]+1e-9)
                self.assertAlmostEqual(v["gap"],loss-row["center"]["loss"],places=8)
                self.assertLessEqual(v["distance"],v["steps"][-1][9]+1e-9)

    def test_replay(self):
        results,frozen = read("results"),read("frozen")
        self.assertEqual(results["primary"],PRIMARY)
        self.assertEqual(results["stamp"],frozen["stamp"])
        keys = [f"{d}_{t}_{a}" for d in DOMAINS for t in TEACHERS for a in ARMS]
        for heading,pair in (("all_arms",False),("mixtures",True)):
            panels = {k:results["panels"][k] for k in keys if not pair or k.endswith("_pair")}
            for method,value in results[heading].items():
                self.assertEqual(summary(panels,frozen["panels"],method),value)

    def test_clocks(self):
        for item in read("timing")["fit"]["panels"].values():
            self.assertEqual(len(item["integer_bytes"]),8)
            for name in METHODS:
                clock = item[name]
                if clock:
                    self.assertGreaterEqual(clock["total"],sum(v for k,v in clock.items() if k!="total"))
