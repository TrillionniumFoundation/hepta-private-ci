from hashlib import sha256
from pathlib import Path
import unittest
import json


class Review(unittest.TestCase):
    def test_coverage(self):
        here = Path(__file__).resolve().parent
        r = json.loads((here/"refine.json").read_bytes())
        for k,v in r["sources"].items():
            self.assertEqual(v,sha256((here/k).read_bytes()).hexdigest())
        for name,n,fallback,errors in (("airline",26526,2,0),("retail",99666,6,2)):
            records = [row for fold in r[name] for row in fold.values()]
            self.assertEqual(len(records),30)
            self.assertEqual(sum(row["count"] for row in records),n)
            self.assertEqual(sum(row["fallback"] for row in records),fallback)
            self.assertEqual(sum(row["changed"] for row in records),errors)
            for row in records:
                self.assertEqual(row["accepted_errors"]+row["rejected"],0)
                self.assertEqual(row["count"],row["fallback"]+row["narrow"])
                self.assertEqual(row["fallback"],len(set(row["indices"])))
                self.assertEqual(row["changed"],row["narrow_errors"])
                self.assertEqual(row["changed"]==0,row["first"]==row["last"])
