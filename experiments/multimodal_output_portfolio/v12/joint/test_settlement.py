"""CPU solver and checkpoint regression tests. No training or network required."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np

from settle import Table, solve

ROOT = Path(__file__).resolve().parent


class SettleTest(unittest.TestCase):
    def test_solver(self):
        rng = np.random.default_rng(2630)
        p = np.concatenate([rng.dirichlet(np.full(64, a), 128) for a in (.001, .1, 1., 100.)]
                           + [np.eye(64), np.full((1,64),1/64)])
        for costs in (rng.uniform(size=(64,64)), np.ones((64,64)), -np.eye(64),
                      rng.integers(0,4,(64,64))):
            table = Table(costs)
            choice, report, reads = solve(p, table)
            full = p@costs.T
            self.assertIsNone(report["max_replayed_gap"])
            self.assertLessEqual(reads.max(), 64)
            np.testing.assert_allclose(full[np.arange(len(p)),choice], full.min(1), atol=1e-11)

    def test_invalid(self):
        table = Table(np.eye(64))
        for bad in (np.eye(4), np.full((1,64), np.nan), -np.eye(64), np.ones((1,64))):
            with self.assertRaises(ValueError):
                solve(bad,table)

    def test_deployment(self):
        import settle
        with tempfile.TemporaryDirectory() as td:
            for name, extra in (("positive_arm", []), ("positive_policy", ["--stop"])):
                src = subprocess.check_output([sys.executable, "-B", str(ROOT/"repair.py"), *extra])
                (Path(td)/(name+".py")).write_bytes(src)
            sys.path.insert(0, td)
            try:
                from live_check import verify
                actual = verify(ROOT/"checkpoint.json")
                self.assertEqual(actual, {"causal_replays":320,"all_heads_decode_selected":320})
                out = settle.run(ROOT/"checkpoint.json")
                expected = json.loads((ROOT/"settlement.json").read_text())
                self.assertEqual(out["hash"], expected["hash"])
                for split, row in out["cohorts"].items():
                    ref = expected["cohorts"][split]
                    for name, m in row["methods"].items():
                        self.assertEqual(m["sha256"], ref["methods"][name]["sha256"])
                        self.assertAlmostEqual(m["ce"], ref["methods"][name]["ce"],places=10)
                        self.assertAlmostEqual(m["incrementally_charged_ce"],
                                               ref["methods"][name]["incrementally_charged_ce"],places=10)
                        self.assertEqual(m.get("node_counts"),ref["methods"][name].get("node_counts"))
            finally:
                sys.path.pop(0)


if __name__ == "__main__":
    unittest.main()
