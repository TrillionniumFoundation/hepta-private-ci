"""Numerical consistency between this research branch and its independent comparator."""
from copy import deepcopy
from pathlib import Path
import json
import os
import unittest
import evidence_numeric as en


class Evidence(unittest.TestCase):
    def test_history(self):
        h = en.read("evidence_numeric")
        self.assertEqual(h["history"]["counts"],[446,99])
        self.assertEqual(h["heads"],[5913,434])
        self.assertGreater(h["publication_seconds"],22*3600)
        self.assertEqual(h["arithmetic"]["with_teacher_then_without"],[35,17])
        self.assertEqual(h["transfer"]["heldout_trained"],[402,364,455])
        self.assertEqual(h["transfer"]["reserve_200"],2226)
        self.assertFalse(h["production"])

    def test_archive(self):
        v = en.read("calc_reproduced")
        self.assertEqual(len(v["files"]),14)
        self.assertEqual(sum(k["digest_scope"]=="all bytes" for k in v["files"]),13)
        row = next(t for t in v["files"] if t["file"]=="calc_edit")
        self.assertEqual(len(row["fresh_timings_ns"]),5)
        self.assertFalse(v["production"] or v["external_model"])

    @unittest.skipUnless(os.getenv("CHAIN_TRANSFER"),"second repository")
    def test_joint(self):
        directory = Path(os.environ["CHAIN_TRANSFER"])
        self.assertEqual(en.report(directory),en.read("evidence_numeric"))
        r = en.read("calc_reproduced")
        a = en.audit(r,directory)
        for fn,keys in ((en.arithmetic,["calc_sdk","commands"]),
                        (en.arithmetic,["calc_credit","requests"]),
                        (en.transfer,["calc_external","panels","all","scores","write"]),
                        (en.transfer,["calc_pool","paths","cc","source-11","net"])):
            copy = deepcopy(a)
            node = copy
            for k in keys[:-1]:
                node = node[k]
            node[keys[-1]] += 1
            with self.subTest(path=keys), self.assertRaises(ValueError):
                fn(copy)
        r["files"][0]["archived_sha256"] = "0"*64
        with self.assertRaises(ValueError):
            en.audit(r,directory)
