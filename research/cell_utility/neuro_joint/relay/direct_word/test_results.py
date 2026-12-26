from hashlib import sha256
from pathlib import Path
from unittest import TestCase

from ..direct_packed.test_results import load,matched,timings
from .bench import METHODS
from .checks import cases
from .word import source


HERE = Path(__file__).resolve().parent


class Evidence(TestCase):
    def test_source_and_panels(self):
        matched(self,HERE,METHODS,True)
        self.assertEqual(load(HERE,"source.json")["prior"],load(HERE,"../direct_packed/source.json"))

    def test_clocks(self):
        timings(self,HERE,METHODS,True)

    def test_words(self):
        record = load(HERE,"source.json")
        standard = record["prior"]["prior"]["installed"]["checks"]
        for name,info in record["v9"].items():
            self.assertEqual(info["image"]["source"],sha256(source(name=="inline").encode()).hexdigest())
            self.assertEqual(info["adapter"],record["prior"]["probes"]["hia"])
            for k in ("outputs","valid","rejected","fallback"):
                self.assertEqual(standard[k],info["checks"][k])
            self.assertEqual(len(info["edges"]),21)
            for label,inputs,output in cases():
                edge = info["edges"][label]
                self.assertEqual(edge["status"],output[0])
                self.assertEqual(edge["lengths"],list(map(len,inputs)))
                self.assertEqual(edge["result"],sha256(output[1]).hexdigest())
                self.assertGreater(edge["steps"],0)

    def test_largest(self):
        budget = load(HERE,"budget.json")
        record = load(HERE,"source.json")
        self.assertEqual(budget["lengths"],[2048,660480,8192,8192])
        self.assertEqual(sum(budget["lengths"]),678912)
        for name,cost in budget["audit"].items():
            self.assertEqual(cost["core"],record["v9"][name]["image"]["core"])
            self.assertEqual(cost["constant"],47)
            self.assertEqual(cost["per_row"],94)
            z = 69 if name=="word" else 64
            self.assertEqual(cost["per_record"],z)
            self.assertEqual(cost["steps"],47+94*512+z*66048)
            for label,item in record["v9"][name]["edges"].items():
                if label.startswith("records_"):
                    count = int(label.split("_")[1])
                    self.assertEqual(item["steps"],47+94*3+z*count)
