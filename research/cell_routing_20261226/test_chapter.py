import copy
import json
import os
from pathlib import Path
from random import Random
import unittest

from chapter_counts import Bank
from chapter_replication import FOLDER,HERE
from chapter_verify import read,report


class Counts(unittest.TestCase):
    def test_split_merge(self):
        r = Random(919)
        rows = [[bytes(r.randrange(13) for _ in range(65)) for _ in range(8)] for _ in range(6)]
        parts = [Bank() for _ in range(3)]
        for i,q in enumerate(parts):
            q.train(rows[i::3])
        for i in (None,0,1,2):
            fresh = Bank()
            fresh.train([z for j,z in enumerate(rows) if j%3!=i])
            combined = Bank()
            for j in (2,0,1):
                if j!=i:
                    combined.merge(parts[j])
            self.assertEqual(combined.inventory(),fresh.inventory())
            self.assertEqual(combined.data,fresh.data)
        with self.assertRaises(ValueError):
            combined.merge(combined)

    def test_interpolation(self):
        b = Bank()
        b.train([[bytes(range(65))]])
        for prefix in (b"\x00",bytes(range(5)),b"\xff"*12):
            predictions = [list(b.scores(prefix+bytes([c])))[-1] for c in range(256)]
            for group in zip(*predictions,strict=True):
                self.assertAlmostEqual(sum(group),1.,places=12)
                self.assertTrue(all(q>0 for q in group))
        with self.assertRaises(ValueError):
            b.train([[b""]])


class Replay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        prior = HERE.parents[1]/FOLDER/"memory_v2/results/MEMORY_AGGREGATE.json"
        cls.args = read(Path(os.environ.get("CHAPTER_REFERENCE",prior)))

    def test_records(self):
        self.assertEqual(report(*self.args),json.loads((HERE/"chapter_summary.json").read_bytes()))

    def test_modified(self):
        for k,v in [("best",0),("targets",2),("windows",""),("updates",1),("changed",False)]:
            args = copy.deepcopy(self.args)
            args[0]["rows"][0][k] = v
            with self.assertRaises(ValueError):
                report(*args)
        args = copy.deepcopy(self.args)
        args[1]["rows"][0]["arms"]["default"]["results"]["reset"]["mixed"] = 100
        with self.assertRaises(ValueError):
            report(*args)
        args = copy.deepcopy(self.args)
        args[2]["rows"][0]["results"][0]["sha"] = ""
        with self.assertRaises(ValueError):
            report(*args)


if __name__=="__main__":
    unittest.main()
