from pathlib import Path
import json
import unittest

import numpy as np

import hybrid as h
from .. import clinc as c
from . import corpus, study


class FitReceipt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frozen = json.loads((Path(__file__).parent/"freeze.json").read_bytes())

    def test_training_receipt(self):
        item = self.frozen["identity"]
        self.assertEqual(item["revision"], corpus.REV)
        self.assertEqual(item["blobs"], corpus.BLOBS)
        self.assertEqual(item["sources"], study.source_digests())
        self.assertEqual(item["training_hash"], c.digest(c.canonical(study.non_time(self.frozen["training"]))))
        self.assertEqual(item["raw_rows"], item["used"]+item["withheld_rows"]+
                         item["malformed"]+item["other"])
        self.assertEqual(item["used"], sum(item["class_counts"]))
        self.assertEqual(item["eligible"], 37)
        self.assertEqual(item["novel"], 10)
        self.assertEqual(item["split"]["threshold"], 60)
        for group in item["split"]["groups"].values():
            self.assertEqual(group["withheld"], [min(group["train_counts"], key=c.key)])

    def test_seed_order_and_selection(self):
        records = self.frozen["training"]["seeds"]
        identity = self.frozen["identity"]
        for seed in h.SEEDS:
            trial = records[str(seed)]
            self.assertEqual(trial["order"], np.random.default_rng(16010+seed).permutation(study.METHODS).tolist())
            self.assertEqual(set(identity["models"][str(seed)]), set(study.METHODS))
            chosen = trial["scores"]["projection"]
            self.assertEqual(len(chosen["profile"]), 49)
            self.assertEqual(len(chosen["candidates"]), 12)
            self.assertEqual(chosen["selected"], np.argmin([r["loss"] for r in chosen["candidates"]]))
            self.assertEqual(chosen["loss"], chosen["candidates"][chosen["selected"]]["loss"])
            self.assertLess(chosen["setup_ms"]+chosen["selection_ms"], chosen["ms"])
        self.assertEqual(len({run["linear"] for run in identity["models"].values()}), 1)
