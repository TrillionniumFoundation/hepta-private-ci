from io import BytesIO
import json
from pathlib import Path
from unittest import TestCase

import numpy as np

from .audit import edges, prefix, selection, verify_live
from .choose import BOUNDARY, K, N, SERVICE, assignment, choose, pack
from .endpoint import coordinate, receive
from .run_pipes import execute
from ...runtime.test_runtime import panel
from ...runtime.worker import HEADER, send


class ProtocolTests(TestCase):
    def test_quantization_and_symmetric_cost(self):
        losses = prefix(panel(114))
        q = [pack(row) for row in losses]
        v = np.stack([np.frombuffer(x, dtype="<u2") for x in q]) / 65535.
        self.assertLessEqual(np.max(np.abs(v - losses / BOUNDARY)), .5 / 65535 + 1e-15)
        logits = -.5 * BOUNDARY * v
        p = np.exp(logits)
        p /= p.sum(axis=1, keepdims=True)
        cycle, report = choose(q)
        symmetric = sum((p[i] - p[j]) @ (np.log(p[i]) - np.log(p[j]))
                        for i, j in edges(cycle))
        self.assertAlmostEqual(report["cost"], symmetric / (.5 * BOUNDARY))
        for bad in (q[:-1], [*q[:-1], q[-1][:-1]]):
            with self.assertRaises(ValueError):
                choose(bad)
        with self.assertRaises(ValueError):
            pack(np.full(K, np.nan))

    def test_selector_never_requests_suffix(self):
        data = panel(114)
        class Prefix:
            def __getitem__(self, key):
                if key != slice(None, BOUNDARY):
                    raise AssertionError("requested suffix")
                return data[key]
        ring, summary = selection(Prefix())
        self.assertIsNotNone(ring)
        self.assertEqual(summary["renamings"], 16)

    def test_selector_wire_schema(self):
        key = b"x" * 8
        streams = {}
        q = [pack(row) for row in prefix(panel(114))]
        for i, row in enumerate(q):
            raw, out = BytesIO(), BytesIO()
            send(raw, b"C", key, i, SERVICE, BOUNDARY, row)
            self.assertEqual(raw.tell(), HEADER.size + 24)
            raw.seek(0)
            streams[i] = raw, out
        coordinate(key, streams)
        ring, _ = choose(q)
        for i, (raw, out) in streams.items():
            self.assertEqual(raw.read(), b"")
            self.assertEqual(out.tell(), HEADER.size + 2)
            out.seek(0)
            self.assertEqual(receive(out, b"R", key, SERVICE, i, BOUNDARY), assignment(ring, i))

    def test_duplicate_summaries_deploy_no_ring(self):
        tasks = [[batch[0]] * N for batch in panel(114)]
        ring, info = selection(tasks)
        self.assertIsNone(ring)
        self.assertEqual(info["distinct"], 1)
        run = execute(tasks, "learned")
        _, audit = verify_live(tasks, "learned", ring, run)
        self.assertEqual(audit["frames"], 0)
        self.assertEqual(audit["exchange"], 512)


class PublishedTests(TestCase):
    def test_complete_coverage(self):
        doc = json.loads(Path(__file__).with_name("results.json").read_bytes())
        self.assertEqual((doc["prefix_tasks"], doc["suffix_tasks"]), (57, 57))
        self.assertTrue(doc["flipped_suffix"]["same_ring"])
        self.assertEqual(doc["audit"]["cycles"], 2520)
        self.assertTrue(doc["choice"]["posthoc_quantization"]["same_unique_optimum"])
        self.assertGreater(doc["choice"]["posthoc_quantization"]["worst_adjusted_margin"], 0)
        self.assertLess(doc["audit"]["max_probability_error"], 1e-12)
        for name, expected in (("learned", 44672), ("original", 44160),
                               ("periodic", 45080), ("self", 0)):
            run = doc["runs"][name]
            self.assertEqual(run["exchange"], expected)
            self.assertTrue(run["trajectory_match"])
            self.assertLess(run["max_error"], 1e-12)
