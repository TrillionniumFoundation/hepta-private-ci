from fractions import Fraction as F
from hashlib import sha256
import json
from unittest import TestCase

from . import integrate as i


class Audit(TestCase):
    def test_all_laws(self):
        data = json.loads((i.HERE/"results.json").read_bytes())
        for path,expected in data["files"].items():
            self.assertEqual(sha256((i.HERE/path).read_bytes()).hexdigest(),expected)
        self.assertEqual(data["denominator"],i.p.TOTAL)
        self.assertEqual(data["independent"],i.p.audit())
        self.assertEqual(set(data["results"]),{"1","2","3"})
        for cap,item in data["results"].items():
            controls = item["controls"]
            self.assertEqual(set(item["table"]),set(i.old.ARMS))
            self.assertEqual(set(controls),set(i.p.CHANNELS))
            upper = F(controls["base"]["net"])
            for row in (*controls.values(),*item["table"].values()):
                self.assertEqual(F(row["net"]),F(row["correct"])-F(row["reads"])/50)
                self.assertLessEqual(F(row["reads"]),int(cap))
                self.assertLessEqual(F(row["groups"]["blind"]["correct"]),F(1,2))
                for key in ("net","reads","correct"):
                    self.assertEqual(F(row[key]),sum(F(v[key]) for v in row["groups"].values())/5)
            for record in item["table"].values():
                self.assertGreaterEqual(F(record["gap"]),0)
                self.assertEqual(F(record["net"])+F(record["gap"]),upper)
            for k in ("query","item","both"):
                row = controls[k]
                fee = row["price"]
                self.assertGreaterEqual(F(fee["reoptimized"]),F(fee["fixed"]))
                self.assertEqual(F(row["net"])-F(row["bits"])*F(fee["fixed"]),upper)
                self.assertEqual(F(fee["steps"][-1]["net"]),upper)
                self.assertEqual(F(fee["reoptimized"]),F(fee["steps"][-1]["fee"]))
