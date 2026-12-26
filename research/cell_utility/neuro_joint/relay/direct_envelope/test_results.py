import json
from unittest import TestCase

from prefix import DOMAINS
from ..direct_roots.metric import METHODS,PRIMARY
from ..teacher_transfer.streams import ARMS,TEACHERS
from .lock import HERE
from .scoring import SCORES,tables
from .search import FIELDS,TIMES
from .wire import plan


def read(name):
    return json.loads((HERE/(name+".json")).read_text())


class Evaluation(TestCase):
    def test_ledger(self):
        frozen,baseline = read("frozen"),read("../direct_roots/frozen")
        self.assertEqual(frozen["source"],read("source"))
        self.assertEqual(tuple(frozen["fields"]),FIELDS)
        self.assertEqual(len(frozen["panels"]),24)
        for k,elements in frozen["panels"].items():
            self.assertEqual(len(elements),8)
            for i,entry in enumerate(elements):
                old = baseline["panels"][k]["roots"][i]
                bill = plan(old["plan"]["cap"])
                self.assertEqual(entry["plan"],bill)
                self.assertEqual(set(METHODS),set(entry["methods"]))
                count = bill["prior"]["rounds"]
                expected = {}
                for mode,step in (("prior",5845),("offer",5509),("observed",5656)):
                    limit = bill[mode]["rounds"]
                    self.assertLessEqual(7735+limit*step,bill["cap"])
                    self.assertGreater(7735+(limit+1)*step,bill["cap"])
                    self.assertGreaterEqual(limit,count)
                    expected[mode] = str(limit)
                for name,points in entry["methods"].items():
                    self.assertEqual(set(points),set(expected.values()))
                    for n,v in points.items():
                        data = dict(zip(FIELDS,v,strict=True))
                        self.assertLessEqual(data["gap"],data["objective"]+1e-9)
                        self.assertLessEqual(data["distance"],data["coefficients"]+1e-9)
                        self.assertLessEqual(data["accepted"]+data["extra_rejects"],int(n))
                        self.assertGreaterEqual(data["max_slack"],0.)
                        self.assertGreaterEqual(data["max_correction"],0.)
                        if n==expected["prior"] and data["same_prefix"]:
                            self.assertEqual(data["gap"],old["variants"][name][2])

    def test_report(self):
        frozen,scored = read("frozen"),read("results")
        self.assertEqual(frozen["stamp"],scored["stamp"])
        self.assertEqual(tuple(scored["fields"]),SCORES)
        self.assertEqual(PRIMARY,scored["primary"])
        keys = [f"{d}_{t}_{a}" for d in DOMAINS for t in TEACHERS for a in ARMS]
        rows = {k:scored["panels"][k] for k in keys}
        ref = read("../direct_roots/results")["panels"]
        self.assertEqual(tables(frozen["panels"],rows,ref),scored["comparisons"])

    def test_clocks(self):
        elapsed = read("timing")["fit"]
        frozen = read("frozen")["panels"]
        self.assertEqual(tuple(elapsed["fields"]),TIMES)
        for key,info in elapsed["panels"].items():
            for i,row in enumerate(info["roots"]):
                for name in METHODS:
                    steps = frozen[key][i]["plan"]["offer"]["rounds"]
                    self.assertEqual(len(row[name]),steps)
                    self.assertTrue(all(len(v)==len(TIMES) and min(v)>=0 for v in row[name]))
