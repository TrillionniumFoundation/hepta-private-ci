from fractions import Fraction as F
from hashlib import sha256
import json
from unittest import TestCase

from . import measure as m


class Audit(TestCase):
    def test_net_and_prices(self):
        report = json.loads((m.HERE/"results.json").read_bytes())
        for path,expected in report["files"].items():
            self.assertEqual(sha256((m.HERE/path).read_bytes()).hexdigest(),expected)
        previous = m.verify_inputs()
        self.assertEqual(report["strict"],report["results"]["3"]["prices"][str(m.MAIN)]["strict"])
        for cap,data in report["results"].items():
            self.assertEqual(set(data["prices"]),set(map(str,m.PRICES)))
            last = {}
            for fee in m.PRICES:
                row = data["prices"][str(fee)]
                self.assertEqual(row["strict"],all(F(x)>0 for x in row["gaps"].values()))
                for channel,value in row["optional"].items():
                    bits = F(value["query"])+F(value["items"])
                    self.assertEqual(F(value["net"]),F(value["correct"])-F(value["reads"])/50-fee*bits)
                    self.assertEqual(sum(map(F,value["triggers"].values())),bits)
                    self.assertLessEqual(F(value["reads"]),int(cap))
                    self.assertLessEqual(F(value["items"]),F(value["reads"]))
                    self.assertLessEqual(F(value["query"]),1)
                    if fee:
                        self.assertLessEqual(F(value["net"]),last[channel][0])
                        self.assertLessEqual(bits,last[channel][1])
                    else:
                        self.assertEqual(value["net"],previous[cap]["controls"][channel]["net"])
                    last[channel] = F(value["net"]),bits
                for rule in row["rules"].values():
                    bits = F(rule["query"])+F(rule["items"])
                    self.assertEqual(F(rule["net"]),F(rule["correct"])-F(rule["reads"])/50-fee*bits)
                    self.assertEqual(sum(map(F,rule["triggers"].values())),bits)
                self.assertLessEqual(F(row["gaps"]["full"]),F(row["gaps"]["base"]))
            for name,threshold in data["thresholds"].items():
                self.assertGreaterEqual(F(threshold["reoptimized"]),F(threshold["fixed"]))
                self.assertEqual(threshold["path"][-1]["net"],previous[cap]["controls"]["base"]["net"])
