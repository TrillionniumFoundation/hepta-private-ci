from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from unittest import TestCase

HERE = Path(__file__).parent


class Audit(TestCase):
    def setUp(self):
        self.lock = json.loads((HERE/"sealed.json").read_bytes())
        self.r = json.loads((HERE/"results.json").read_bytes())
        self.t = json.loads((HERE/"time.json").read_bytes())

    def test_inputs(self):
        for k,v in self.lock["source"].items():
            self.assertEqual(sha256((HERE/k).read_bytes()).hexdigest(),v)
        self.assertEqual(sha256((HERE/"sealed.json").read_bytes()).hexdigest(),self.r["lock"])
        self.assertEqual((HERE/"seed.txt").read_text().strip(),self.lock["seed"])
        self.assertEqual(self.lock["examples"],0)
        self.assertEqual(self.lock["pool"]["overlap"],0)
        self.assertEqual(self.lock["pool"]["chosen"],512)
        self.assertEqual(sum(v["valid"] for v in self.lock["banks"]),512)

    def test_ledger(self):
        self.assertEqual(len(self.r["banks"]),16)
        for gate,methods in self.r["rows"].items():
            flags = {}
            for k,row in methods["analytic"].items():
                for m,v in row.items():
                    amount = sum(bank[gate]["main"][k].get(m,0) for bank in self.r["banks"])
                    self.assertAlmostEqual(amount,v,places=11)
                positive = k in ("registered","rewrite")
                key = "hits" if positive else "kept"
                ref = sum(bank[gate]["adam"][k] for bank in self.r["banks"])
                self.assertEqual(ref,methods["adam"][k][key])
                flags[k] = (row[key]>=max(ref,(.75 if k=="rewrite" else .95)*row["count"])
                            and row.get("sum_kl",0)<=.005*row["count"] and row["short"]==row["failed"]==0)
            self.assertEqual(self.r["summary"][gate],dict(flags=flags,complete=all(flags.values())))
            self.assertEqual(self.r["checked"],sum(row["count"] for row in methods["analytic"].values()))
        self.assertGreaterEqual(self.r["minimum"]["analytic"],1.)
        self.assertLess(self.r["drift"],.005)

    def test_costs(self):
        t = self.t
        components = Counter()
        for bank in t["rebuild"]["banks"]:
            components.update({k:v["cpu_ms"] for k,v in bank.items()})
        c = t["cpu_ms"]
        common = c["trunk"]+c["tokenize"]+c["lexical"]+components["lexical"]
        table = t["account"]["totals"]
        for k,total in table.items():
            extra = 0 if k in ("raise","project") else components["adam" if k=="adam" else "direction"]
            if k in ("analytic","plain"):
                extra += components["prepare"]
            self.assertAlmostEqual(common+extra+c[k],total)
        for k in ("adam","bisect"):
            field = "faster_than_"+("adam" if k=="adam" else "bisection")
            self.assertEqual(table["analytic"]<table[k],t["account"][field])
