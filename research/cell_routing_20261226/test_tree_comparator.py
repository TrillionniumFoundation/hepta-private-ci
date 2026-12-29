import json
import unittest
from pathlib import Path
from suffix_inputs import body
from tree_comparator import comparable

class Comparator(unittest.TestCase):
    def test_durations_may_change(self):
        ref = Path(__file__).with_name("tree_runs.json").read_bytes()
        obj = json.loads(ref)
        row = obj["records"][-1]
        row["fit_ns"] += 100
        comparable(ref,body(obj))
        for k in row:
            old = row[k]
            row[k] = -1 if k.endswith("_ns") else None
            with self.subTest(field=k),self.assertRaises((ValueError,RuntimeError,AssertionError)):
                comparable(ref,body(obj))
            row[k] = old
        obj["metrics"].reverse()
        with self.assertRaises((ValueError,RuntimeError,AssertionError)):
            comparable(ref,body(obj))


if __name__=="__main__":
    unittest.main()
