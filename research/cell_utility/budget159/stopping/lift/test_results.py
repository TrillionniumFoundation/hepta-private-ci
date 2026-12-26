from pathlib import Path
from unittest import TestCase
import json
from .run import total,ORDERS


def read(name):
    return json.loads((Path(__file__).parent/name).read_bytes())


def statistics():
    blocks = [b for n in ("times.json","times_repeat.json") for b in read(n)["blocks"]]
    return {a:{k:[sum(b["clocks"][a][k][c]<b["clocks"][z][k][c] for b in blocks)
                  for c in ("cpu_ns","wall_ns")] for k in ("total","compute","select")}
            for a,z in ("AB","CD")}


class Pairing(TestCase):
    def test_material(self):
        records = read("results.json")["records"]
        oracle = read("../incremental/results.json")["artifacts"]["free"]
        for m,row in records.items():
            self.assertEqual(row["model"],oracle)
            self.assertTrue(row["matched"])
            self.assertEqual(row["entries"],328300 if row["full"] else 490)
            self.assertEqual(row["row"],479)
            self.assertLess(row["maximum_error"],1e-13)
        for a,b in ("AB","CD"):
            self.assertEqual(records[a]["planes"],records[b]["planes"])

    def test_timing(self):
        for filename,orders in (("times.json",ORDERS),("times_repeat.json",[v[::-1] for v in reversed(ORDERS)])):
            run = read(filename)
            for b,order in zip(run["blocks"],orders,strict=True):
                self.assertEqual(order,b["order"])
                for x in b["clocks"].values():
                    self.assertEqual(x["compute"],total(x["convert"],x["score"],x["select"]))
                    self.assertEqual(x["total"],total(x["compute"],run["inputs"],x["save"]))
        v = statistics()
        self.assertEqual(v["A"]["total"],[3,3])
        self.assertEqual(v["C"]["total"],[4,4])
        self.assertEqual(v["A"]["select"],[7,7])
        self.assertEqual(v["C"]["select"],[6,6])
