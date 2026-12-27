import json
import os
from pathlib import Path
from unittest import TestCase,skipUnless

import numpy as np

from .model import BYTES
from .scoring import HERE, PAIRS, assess, evaluate


class TestScores(TestCase):
    def test_reconstruct(self):
        saved = json.loads((HERE/"results.json").read_text())
        frozen = json.loads((HERE/"frozen.json").read_text())
        self.assertEqual(saved["fitted"],frozen["archive"])
        self.assertEqual(saved["serial_bytes_per_graph"],BYTES*saved["corpus"]["steps"])
        for l,r in PAIRS:
            delta = saved["paired"][l+"_"+r]
            for k in ("hit","brier"):
                left,right = (saved["aggregate"][tag][k] for tag in (l,r))
                self.assertAlmostEqual(left-right,delta[k][0],places=13)
            self.assertAlmostEqual(np.mean(delta["per_seed"]),delta["brier"][0],places=13)
        self.assertEqual(assess(frozen,saved["seeds"],saved["paired"]),saved["checks"])
        self.assertEqual(set(saved["seeds"]),set(frozen["trained"]))
        self.assertEqual(saved["corpus"]["files"],34)
        self.assertEqual(saved["corpus"]["steps"],42297)

    @skipUnless(os.environ.get("RELAY_WORK") and os.environ.get("SGD_TREE"),"needs local fit and test")
    def test_test_replay(self):
        folder = Path(os.environ["RELAY_WORK"])
        actual = evaluate(os.environ["SGD_TREE"],folder)
        self.assertEqual(actual,json.loads((HERE/"results.json").read_text()))
