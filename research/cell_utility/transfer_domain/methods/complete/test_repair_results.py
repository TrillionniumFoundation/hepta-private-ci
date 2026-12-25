import json
import unittest
from .model import HERE


class Changes(unittest.TestCase):
    def test_accounting(self):
        item = json.loads((HERE/"repair.json").read_bytes())
        s = json.loads((HERE/"screen.json").read_bytes())["policies"]["products"]
        base = item["screen"]["assessment"]
        self.assertEqual(base,s["assessment"])
        for name,v in item["policies"].items():
            r = v["assessment"]
            c = v["changes"]
            self.assertEqual(r["correct"]-base["correct"],c["rescued"]-c["lost"])
            self.assertEqual(r["wrong"]-base["wrong"],c["extra_errors"]-c["avoided_errors"])
            self.assertEqual(r["net"]-base["net"],v["paired"]["net_change"])
            self.assertEqual(c["both_accepted"],c["unchanged"])
            self.assertLessEqual(v["paired"]["interval"][0],0)
            self.assertEqual(r["passed"],name=="preserve")
        self.assertFalse(item["passed"])
