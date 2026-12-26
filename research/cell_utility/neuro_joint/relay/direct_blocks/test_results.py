import json
from unittest import TestCase

from prefix import DOMAINS
from ..teacher_transfer.streams import ARMS,TEACHERS
from .fit import FIELDS,MODES,TIMES
from .lock import HERE,PRIOR
from .scoring import summary
from .solver import METHODS,PRIMARY
from .wire import PATH,VALIDATION,allocation


def read(name):
    return json.loads((HERE/(name+".json")).read_text())


class Receipts(TestCase):
    def test_paths(self):
        old = json.loads((PRIOR/"frozen.json").read_text())
        reference = read("../direct_shards/frozen")
        frozen = read("frozen")
        self.assertEqual(frozen["source"],read("source"))
        self.assertEqual(tuple(frozen["fields"]),FIELDS)
        self.assertEqual(tuple(frozen["penalties"]),PATH)
        self.assertEqual(len(frozen["panels"]),24)
        for key,variants in frozen["panels"].items():
            panel = reference["panels"][key]
            rows = [(None,range(n)) for n in panel["owners"]]
            self.assertEqual(set(variants),set(METHODS))
            for name,v in variants.items():
                kind,block,warm = METHODS[name]
                plan = allocation(rows,panel["bytes"]["raw"],kind,block,warm)
                self.assertEqual(v["plan"],plan)
                self.assertEqual("fresh" in v,plan["minimum"]<=plan["cap"])
                self.assertEqual("strict" in v,plan["path_minimum"]<=plan["cap"])
                if "fresh" not in v:
                    continue
                self.assertEqual(v["root"],8*(321*(8+int(not warm))+65**2*int(block)))
                for mode in ("fresh","strict"):
                    if mode not in v:
                        continue
                    total = 0
                    for i,values in enumerate(v[mode]):
                        row = dict(zip(FIELDS,values,strict=True))
                        start = plan["again" if i and mode=="strict" else "first"]
                        self.assertLessEqual(row["rounds"],plan[mode])
                        self.assertLessEqual(row["iterations"]+int(warm),row["rounds"])
                        self.assertLessEqual(row["distance"],row["coefficients"]+1e-10)
                        self.assertLessEqual(row["measured_gap"],row["objective"]+1e-10)
                        self.assertEqual(row["spent"],start+row["rounds"]*plan["exchange"]+VALIDATION)
                        total += row["spent"]
                        if mode=="fresh":
                            extra = plan["first"]-plan["again"] if i else 0
                            self.assertEqual(v["cached_bytes"][i],row["spent"]-extra)
                            if not block and i==0:
                                baseline = old["panels"][key][name]
                                for k in ("spent","iterations","rounds","distance","measured_gap"):
                                    self.assertEqual(baseline[k],row[k])
                                for k,val in baseline["certificate"].items():
                                    self.assertEqual(val,row[k])
                    self.assertLessEqual(total,plan["cap"]*(3 if mode=="fresh" else 1))

    def test_summary(self):
        result,frozen = read("results"),read("frozen")
        self.assertEqual(result["primary"],PRIMARY)
        self.assertEqual(result["stamp"],frozen["stamp"])
        keys = [f"{d}_{t}_{a}" for d in DOMAINS for t in TEACHERS for a in ARMS]
        panels = {k:result["panels"][k] for k in keys}
        for table,pair in (("all_arms",False),("mixtures",True)):
            for name,records in result[table].items():
                for mode,values in records.items():
                    expected = [summary(panels,frozen["panels"],name,mode,i,pair)
                                for i in range(len(PATH))]
                    self.assertEqual(values,expected)

    def test_clocks(self):
        record = read("timing")["fit"]
        self.assertEqual(tuple(record["nanoseconds"]),TIMES)
        for panel in record["panels"].values():
            self.assertEqual(len(panel["integer_bytes"]),8)
            for name in METHODS:
                for mode,clocks in panel[name].items():
                    self.assertIn(mode,MODES)
                    self.assertEqual(len(clocks),3)
                    for values in clocks:
                        self.assertEqual(sum(values[:-1]),values[-1])
