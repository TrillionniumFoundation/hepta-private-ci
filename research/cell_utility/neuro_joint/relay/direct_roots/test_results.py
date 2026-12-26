import json
from unittest import TestCase

from prefix import DOMAINS
from ..teacher_transfer.streams import ARMS,TEACHERS
from ..direct_line.wire import wire_plan
from .lock import HERE
from .metric import METHODS,PRIMARY
from .scoring import reports
from .search import FIELDS,TIMES


def read(name):
    return json.loads((HERE/(name+".json")).read_text())


class Results(TestCase):
    def test_receipts(self):
        frozen = read("frozen")
        self.assertEqual(frozen["source"],read("source"))
        self.assertEqual(tuple(frozen["fields"]),FIELDS)
        self.assertEqual(len(frozen["panels"]),24)
        prior = read("../direct_line/frozen")
        for key,p in frozen["panels"].items():
            self.assertEqual(len(p["roots"]),8)
            self.assertEqual(len(p["sizes"]),8)
            for i,r in enumerate(p["roots"]):
                old,cap = (sum(v[j] for n,v in enumerate(p["sizes"]) if n!=i) for j in (0,1))
                self.assertEqual(r["old"],old)
                self.assertEqual(r["plan"],wire_plan(8,8,True,cap))
                self.assertEqual(r["failed"],not r["plan"]["rounds"])
                if r["failed"]:
                    continue
                self.assertEqual(r["spent"],sum(r["costs"].values()))
                self.assertEqual(r["spent"],7735+r["plan"]["rounds"]*5845)
                self.assertLessEqual(r["spent"],cap)
                self.assertEqual(set(r["variants"]),set(METHODS))
                for method,v in r["variants"].items():
                    row = dict(zip(FIELDS,v,strict=True))
                    self.assertGreaterEqual(row["minimum"],4.-1e-8)
                    self.assertLessEqual(row["accepted"],r["plan"]["rounds"])
                    self.assertLessEqual(row["gap"],row["objective"]+1e-9)
                    self.assertLessEqual(row["distance"],row["coefficients"]+1e-9)
                    if i==0 and method=="diagonal":
                        base = prior["panels"][key]["variants"]["s8_g8_diag"]
                        self.assertEqual(base["spent"],r["spent"])
                        self.assertEqual(base["gap"],row["gap"])
                        self.assertEqual(base["loss"],row["loss"])

    def test_tables(self):
        frozen,result = read("frozen"),read("results")
        self.assertEqual(result["stamp"],frozen["stamp"])
        self.assertEqual(result["primary"],PRIMARY)
        keys = [f"{d}_{t}_{a}" for d in DOMAINS for t in TEACHERS for a in ARMS]
        panels = {k:result["panels"][k] for k in keys}
        tables = reports(panels,frozen["panels"])
        self.assertEqual(tables["groups"],result["groups"])
        self.assertEqual(tables["by_arm"],result["by_arm"])
        for group in tables["groups"].values():
            for method,stats in group.items():
                self.assertEqual(stats["both"]+stats["lost_transfer"],stats["improved"])
                self.assertLessEqual(stats["both"],stats["wins"])

    def test_timing(self):
        recorded = read("timing")["fit"]
        self.assertEqual(tuple(recorded["fields"]),TIMES)
        for p in recorded["panels"].values():
            self.assertEqual(len(p["integer_bytes"]),8)
            for clock in p["roots"]:
                if clock:
                    for method in METHODS:
                        row = dict(zip(TIMES,clock[method],strict=True))
                        self.assertGreaterEqual(row["search"],sum(clock[method][:5]))
