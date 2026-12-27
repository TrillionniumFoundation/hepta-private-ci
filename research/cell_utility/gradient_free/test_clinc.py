import json
import unittest
from unittest.mock import patch

import numpy as np

import hybrid as h
from . import clinc as c
from . import g4


class RoutingTests(unittest.TestCase):
    def setUp(self):
        self.groups = {str(i): [f"{i}-{j}" for j in range(15)] for i in range(10)}

    def test_training_only_decodes_selected_bytes(self):
        rows = [['a ]" \\ [ b', "label"]]
        body = b'{"train":'+json.dumps(rows).encode()+b',"test":[["\xff"]]}'
        self.assertEqual(c.array(body, "train"), rows)
        with self.assertRaises(ValueError):
            c.array(body, "test")
        with self.assertRaises(ValueError):
            c.array(body, "val")
        with self.assertRaises(ValueError):
            c.array(b'{"train":[], "train":[]}', "train")

    def test_complete_intents_never_cross(self):
        labels, held = c.partition(self.groups)
        rows = [("toy", label) for label in labels]
        train = c.select(rows, labels, held, 1, False)
        test = c.select(rows, labels, held, 1, True)
        self.assertFalse(set(train) & set(test))
        self.assertEqual(len(test), 30)
        self.assertEqual(len(train), 120)
        for group in self.groups.values():
            self.assertEqual(len(held & set(group)), 3)
        with self.assertRaises(ValueError):
            c.select(rows[:-1], labels, held, 1, True)

    def test_template_and_near_boundary(self):
        train = c.Templates(["please open case 15", "a b c d e"])
        keep, drops = train.indices(["Hi open case 27", "a b c d", "a b c", "Please A b c"])
        self.assertEqual(keep.tolist(), [2])
        self.assertEqual(drops, dict(exact=1, near=1, duplicate=1))

    def test_endpoints_match_original_methods(self):
        x = h.augment(np.random.default_rng(307).normal(size=(110, 9)))
        truth = np.arange(110) % 10
        y = np.eye(10)[truth]
        data = x, y, x[:12], truth[:12]
        for name in c.METHODS:
            if name == "g4_p":
                *_, work = g4.train(data, 11, "P")
            else:
                *_, work = h.train(data, 11, name)
            self.assertEqual(c.model_hash(c.endpoint(x, y, 11, name)), work["state"])

    def test_synthetic_feature_fit_and_blind_scoring(self):
        texts = ["alpha beta row%03d shift%02d" % (i % 151, i % 47) for i in range(410)]
        y = np.eye(10)[np.arange(410) % 10]
        features, x = c.fit_features(texts, y)
        self.assertEqual(len(c.feature_digest(features)), 64)
        self.assertEqual(x.shape, (410, 97))
        rng = np.random.default_rng(621)
        models = {s: {m: (rng.normal(size=(97, 48)), rng.normal(size=(49, 10)))
                      for m in c.METHODS} for s in h.SEEDS}
        labels, held = c.partition(self.groups)
        test = [("unseen "+chr(97+i//26)+chr(97+i % 26), name)
                for i, name in enumerate(sorted(held))]
        report = c.panel(test, labels, (features, h.readout(x, y), models), c.Templates(texts))
        self.assertEqual(report["filtered"]["rows"], 30)
        self.assertFalse(c.decision(report)["passed"])

    def test_changed_state_prevents_test_access(self):
        with patch.object(c, "array", side_effect=AssertionError("test access")):
            with self.assertRaises(ValueError):
                c.evaluate({"identity": "new"}, {"identity": "old"}, None)

    def test_paired_percentiles_and_all_gates(self):
        acc = dict(bp=np.full((5, 30), .4), g4_p=np.full((5, 30), .38),
                   centroid=np.full((1, 30), .32))
        scores = c.aggregate(range(30), acc, np.arange(30) % 10)
        np.testing.assert_allclose(scores["g4_p"]["paired_percentiles"], [-.02, -.02])
        report = dict(filtered=dict(counts=[10]*30, scores=scores))
        self.assertTrue(c.decision(report)["passed"])
        report["filtered"]["counts"][0] = 9
        self.assertFalse(c.decision(report)["passed"])
        report["filtered"]["counts"][0] = 10
        scores["centroid"]["macro"] = .381
        self.assertFalse(c.decision(report)["passed"])
