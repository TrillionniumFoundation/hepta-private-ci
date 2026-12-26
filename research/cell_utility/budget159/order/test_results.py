from hashlib import sha256
import json
from pathlib import Path
from unittest import TestCase


HERE = Path(__file__).parent


class ReplayPanel(TestCase):
    def test_scope(self):
        for name in ("exposed","results"):
            data = json.loads((HERE/(name+".json")).read_bytes())
            for k,digest in data["source"].items():
                self.assertEqual(sha256((HERE/k).read_bytes()).hexdigest(),digest)
            self.assertEqual(data["exposed"],name=="exposed")
            self.assertEqual(data["overlap"]["unique"],128)
            self.assertEqual(data["overlap"]["common"],0)
            self.assertEqual(data["overlap"]["overlap_writeback"],128 if name=="exposed" else 0)
            self.assertEqual(data["adoptions"],0)
            self.assertTrue(data["passed"] and data["extra"])
            for k,m in data["stats"].items():
                self.assertEqual(m["checked_archives"],m["proposals"] if data["exposed"] else m["accepted"])
                self.assertEqual(m["accepted"]+m.get("fallback",0),m["proposals"])
            for report in data["panels"].values():
                self.assertTrue(all(report["gates"].values()))
                self.assertGreater(report["changed"]["dual"],report["changed"]["direct"])
                self.assertGreater(report["dual_minus"]["direct"]["J"][0],0)
                self.assertLessEqual(report["dual_minus"]["hinge"]["J"][0],0)
                self.assertGreaterEqual(report["dual_minus"]["hinge"]["J"][1],0)
