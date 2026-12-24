import unittest
from unittest.mock import patch

import numpy as np

from . import corpus as data, study


def synthetic(domains=11, labels=3, count=40):
    return [("synthetic", f"d{i:02}", f"d{i:02}/a{j:02}")
            for i in range(domains) for j in range(labels) for _ in range(count)]


class Transfer(unittest.TestCase):
    def test_partition_uses_only_training_counts(self):
        rows = synthetic()
        mapping, held, task = data.partition(rows)
        self.assertEqual(task["threshold"], 40)
        self.assertEqual(len(mapping), 30)
        self.assertEqual(len(held), 10)
        self.assertEqual(list(task["groups"]), [f"d{i:02}" for i in range(10)])
        self.assertEqual(data.partition(rows[::-1]), (mapping, held, task))
        known = data.select(rows, mapping, held, False)
        novel = data.select(rows, mapping, held, True)
        self.assertEqual(len(known), 800)
        self.assertEqual(len(novel), 400)
        self.assertTrue(set(k for _, k in known).isdisjoint(k for _, k in novel))
        with self.assertRaises(ValueError):
            data.partition(synthetic(domains=9))

    def test_cutoff_order_and_reproducible_held_intents(self):
        rows = synthetic(labels=2, count=60)
        rows.extend([("synthetic", "d11", "d11/a")]*60)
        rows.extend([("synthetic", "d11", "d11/b")]*99)
        rows.extend([("synthetic", "d12", f"d12/{i}") for i in range(12) for _ in range(60)])
        _, _, task = data.partition(rows)
        self.assertEqual(task["threshold"], 60)
        self.assertIn("d11", task["groups"])
        self.assertEqual(len(task["groups"]["d12"]["withheld"]), 2)
        self.assertNotIn("d08", task["groups"])

    def test_malformed_records_not_fitted(self):
        valid, missing = data.parse(b'{"sentence":"x","scenario":"a","action":"b"}\n'
                                    b'{"sentence":"","scenario":"a","action":"b"}\n'
                                    b'{"sentence":"x","action":"b"}')
        self.assertEqual(valid, [("x", "a", "a/b")])
        self.assertEqual(missing, 2)
        with self.assertRaises(ValueError):
            data.read(None, "devel")

    def test_frozen_receipt_must_match_before_access(self):
        with patch.object(data, "read", side_effect=AssertionError("premature test access")):
            with self.assertRaises(ValueError):
                study.evaluate(None, dict(identity=1), dict(identity=2), None)
            with self.assertRaises(ValueError):
                study.evaluate(None, dict(identity=1, training={"seed": 11}),
                               dict(identity=1, training={"seed": 29}), None)

    def test_coverage_and_degenerate_bootstrap(self):
        groups = [np.array([i]) for i in range(10)]
        labels = np.arange(10)
        pred = {"bp": labels[None], "projection": np.roll(labels, 1)[None]}
        report = study.summarize(groups, labels, pred, labels)
        self.assertTrue(report["complete"])
        self.assertEqual(report["scores"]["projection"]["paired_percentiles"], [-1., -1.])
        groups[0] = np.array([], dtype=int)
        missing = study.summarize(groups, labels, pred, labels)
        self.assertFalse(missing["complete"])
        self.assertIsNone(missing["scores"])

    def test_original_code_matches_archived_clinc(self):
        study.unchanged_sources()
