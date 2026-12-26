import json
import os
from pathlib import Path
import tempfile
import unittest

import numpy as np
import tiny_story as t
from tiny_verify import GREEDY, PROBES


class Story(unittest.TestCase):
    def test_verify_report(self):
        d = json.loads(Path(__file__).with_name("tiny_verify.json").read_bytes())
        self.assertEqual((d["pins"], d["expected_greedy_sha256"]), (t.PINS, GREEDY))
        self.assertEqual((d["parameters"], d["positions"]), (260032, 762))
        self.assertEqual([v["tokens"] for v in d["original"]][1:],
                         [v["tokens"] for v in d["rank_one"]])
        self.assertEqual(len(d["original"]), len(PROBES))
        for item in d["original"]+d["rank_one"]:
            self.assertLess(max(item["max_absolute"].values()), 0.001)

    def test_pin(self):
        with tempfile.TemporaryDirectory() as root:
            for name in t.PINS:
                (Path(root)/name).write_bytes(b"wrong")
                self.assertRaises(ValueError, t.checked, root, name)

    def test_heads(self):
        q = np.zeros((3, 64))
        k = np.zeros((3, 32))
        v = np.arange(96).reshape(3, 32)
        result = t.attend(q, k, v)
        for i in range(3):
            expected = v[:i+1].mean(axis=0).reshape(4, 8).repeat(2, axis=0)
            np.testing.assert_allclose(result[i], expected.ravel())

    def test_rope(self):
        x = np.arange(2048).reshape(32, 64)
        np.testing.assert_allclose(np.linalg.norm(t.rotate(x), axis=-1),
                                   np.linalg.norm(x.reshape(32, 8, 8), axis=-1))

    @unittest.skipUnless(os.getenv("TINY"), "requires pinned public inputs")
    def test_causality_and_edit(self):
        root = os.environ["TINY"]
        m, tok = t.Network(root), t.Tokens(root)
        self.assertRaises(ValueError, tok.encode, "no\0")
        for bad in ([1]*513, [1, 512], [-1], [], [[0]], [2.0], [False]):
            self.assertRaises(ValueError, m.forward, bad)
        ids = tok.encode(PROBES[1])
        x, h = m.forward(ids)
        self.assertRaises(ValueError, m.forward, ids, np.zeros((64, 172)))
        d = np.random.default_rng(67).normal(0, .01, (172, 64))
        a, b = m.forward(ids+[2, 1], d)
        np.testing.assert_allclose(a[:-2], x, atol=1e-12)
        np.testing.assert_allclose(b[:-2], h+x @ d, atol=1e-12)
        np.testing.assert_equal(m.forward(ids)[1], h)
