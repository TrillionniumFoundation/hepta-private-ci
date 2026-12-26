import copy
import json
import os
from pathlib import Path
import subprocess
import unittest

import numpy as np

from prefix import root
from .run import ARMS, encode, invoke, reference, verify_paths
from .summarize import compare, summarize


def tiny():
    x = np.zeros((5, 65), dtype=np.int64)
    x[:, -1] = 1
    x[::2, 0] = 1
    x[3, -2] = 1
    y = np.ones(len(x), dtype=np.int64)
    w = np.zeros((8, 2, 65), dtype=np.int64)
    w[0, 0, -1] = 10
    w[1:, 1, -1] = np.arange(1, 8)
    w[4, 0, -2] = 5
    exact, _ = reference(x, y, w)
    task = dict(reset=True, bits=encode(x).tolist(), labels=y.tolist(), exact=exact.tolist())
    return dict(encoder=root(["binary-visible-actions", 1]), weights=w.tolist(),
                tasks=[task, dict(task, reset=False), task])


class DispatchTests(unittest.TestCase):
    def test_pack_preserves_low_and_high_bits(self):
        task = tiny()["tasks"][0]
        self.assertEqual(task["bits"], [1, 0, 1, 2**63, 1])
        x = np.ones((1, 65), np.int64)
        self.assertEqual(encode(x).item(), 2**64 - 1)
        x[0, 7] = -1
        with self.assertRaises(ValueError):
            encode(x)

    def test_ties_are_errors_for_both_actions(self):
        _, err = reference(np.ones((2, 65), np.int64), np.array([0, 1]),
                           np.zeros((8, 2, 65), np.int64))
        self.assertEqual(err.tolist(), [2] * 6)

    def test_preregistered_threshold_is_strict_and_paired(self):
        b = [10] * 7
        self.assertFalse(compare([11]*7, b)["passes_threshold"])
        self.assertFalse(compare([20]*5 + [9]*2, b)["passes_threshold"])
        self.assertTrue(compare([20]*6 + [9], b)["passes_threshold"])

    def test_published_run(self):
        r = json.loads(Path(__file__).with_name("results.json").read_bytes())
        self.assertEqual(r["meta"]["tasks"], 588)
        self.assertEqual(r["meta"]["rows"], 29823)
        s = summarize(r)
        self.assertEqual(len(s["rates"]), 48)
        self.assertEqual(len(s["pairs"]), 30)
        self.assertEqual(len(s["granularity"]), 24)
        for k in ARMS:
            self.assertEqual(sum(r["paths"][k]["visits"]), 29823)
        self.assertEqual(r["paths"]["Cycle"]["switches"], 29821)
        self.assertEqual(r["paths"]["Single"]["visits"][2], 29823)
        for a, b in (("Both", "Split"), ("Six", "Serve"), ("Eight", "Serve"),
                     ("CycleEight", "Cycle")):
            for key in ("switches", "visits"):
                self.assertEqual(r["paths"][a][key], r["paths"][b][key])
        for a, metrics in r["meta"]["audit"].items():
            prior = json.loads(Path(__file__).parents[1].joinpath("visible_stream.json").read_bytes())
            self.assertEqual(metrics["top_one"], prior[a]["gate"]["top_one"])
            self.assertEqual(metrics["fixed"], prior[a]["gate"]["fixed"])


BINARY = Path(os.getenv("CELL_BIN", ".")) / "dispatch"


@unittest.skipUnless(BINARY.is_file(), "compile dispatch and set CELL_BIN")
class NativeDispatchTests(unittest.TestCase):
    def test_causal_replay_and_reset(self):
        packet = tiny()
        r, _ = invoke(packet, BINARY)
        self.assertEqual(r["choices"], [0, 1, 0])
        self.assertEqual(r["errors"], [[5, 0, 0, 0, 0, 0]]*3)
        self.assertEqual(r["paths"]["Split"]["visits"], [0, 0, 0, 0, 0, 6, 9, 0])
        self.assertEqual(r["paths"]["Cycle"]["switches"], 13)
        self.assertEqual(r["paths"]["Serve"]["visits"], [10, 5, 0, 0, 0, 0, 0, 0])
        self.assertEqual(len(r["rounds"]), 7)
        verify_paths(packet, r["choices"], r["paths"])
        altered = copy.deepcopy(r["paths"])
        altered["Serve"]["visits"][:2] = [5, 10]
        with self.assertRaisesRegex(ValueError, "physical selection"):
            verify_paths(packet, r["choices"], altered)
        changed = copy.deepcopy(packet)
        changed["tasks"][0]["labels"] = [0]*5
        after, _ = invoke(changed, BINARY)
        self.assertEqual(after["choices"], [0, 0, 0])

    def test_reject_cross_checks(self):
        p = tiny()
        p["tasks"][0]["exact"][0][3][0] += 1  # off-role head
        self.reject(p, "wrong integer reference")
        p = tiny()
        p["tasks"][0]["reset"] = False
        self.reject(p, "stream size or reset")
        p = tiny()
        p["tasks"][0]["labels"] = [2]*5
        self.reject(p, "task shape or label")
        p = tiny()
        p["tasks"][0]["bits"] = []
        self.reject(p, "task shape or label")
        p = tiny()
        p["weights"][1][1].pop()
        self.reject(p, "head shape")

    def reject(self, packet, reason):
        r = subprocess.run([str(BINARY.resolve())], input=json.dumps(packet).encode(), capture_output=True)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn(reason, r.stderr.decode())
        self.assertFalse(r.stdout)
