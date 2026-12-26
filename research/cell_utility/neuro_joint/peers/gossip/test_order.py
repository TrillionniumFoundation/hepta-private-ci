import json
from pathlib import Path
from unittest import TestCase

import numpy as np

from ..runtime.test_runtime import panel
from .order_study import ALTERNATING, census, cycles, presets, summarize


class OrderTests(TestCase):
    def test_undirected_census_and_controls(self):
        order, crossed, control = cycles()
        edges = {tuple(sorted(tuple(sorted((i, j))) for i, j in zip(o, np.roll(o, 1))))
                 for o in order}
        self.assertEqual(len(edges), 2520)
        self.assertEqual(np.bincount(crossed).tolist(), [0, 0, 288, 0, 1296, 0, 864, 0, 72])
        self.assertEqual(control, [0, 24, 246, 1838])
        self.assertEqual(tuple(order[control[-1]]), ALTERNATING)

    def test_rotation_and_reversal_preserve_source_identities(self):
        order = np.array([ALTERNATING, ALTERNATING[::-1], np.roll(ALTERNATING, 2)])
        tasks = panel(19)
        direct = presets(tasks, order, [0])
        metrics, worst = census(tasks, order, direct)
        self.assertLess(worst[0], 1e-12)
        for k in (1, 2):
            np.testing.assert_allclose(metrics[k], metrics[0], atol=1e-12, rtol=0)
        tie = summarize(metrics, dict(tie=metrics[0]))
        self.assertEqual(tie["vs_tie"]["both"], 0)

    def test_published_coverage(self):
        doc = json.loads(Path(__file__).with_name("order_results.json").read_bytes())
        self.assertEqual(doc["all"]["cycles"], 2520)
        for key in ("vs_self", "vs_periodic"):
            for field in ("o4", "gpt", "both"):
                self.assertEqual(sum(band[key][field] for band in doc["strata"].values()),
                                 doc["all"][key][field])
        self.assertEqual(len(doc["live"]), 4)
        for row in doc["live"]:
            self.assertTrue(row["states"])
            self.assertEqual(row["bytes"], 90160)
            self.assertLessEqual(max(row["audit_error"], row["vector_error"]), 1e-12)
