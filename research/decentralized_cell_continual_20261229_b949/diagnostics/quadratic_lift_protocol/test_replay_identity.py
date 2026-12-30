"""Input-join and scoring controls; no actual encoder or new text fit."""
import ast
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import time
import unittest

import numpy as np

from execution_budget import BudgetFailure, WorkBudget
from replay_identity import IdentityFailure, same_array, score_head, validate_windows

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
ORIGINAL = REPO / "research/decentralized_cell_20261229/natural_text_zero_bp"
INPUTS = Path(os.environ.get("HEPTA_QUADRATIC_ORIGINAL_INPUTS",
                            HERE / "recovery_20261230/original_inputs"))


def original_module(name, relative):
    path = ORIGINAL / relative
    requirements = json.loads((HERE / "INPUT_REQUIREMENTS.json").read_bytes())
    pins = {Path(row["path"]).name: row for row in requirements["sources"]}
    require_pin = pins[path.name]
    raw = path.read_bytes()
    if len(raw) != require_pin["bytes"] or hashlib.sha256(raw).hexdigest() != require_pin["sha256"]:
        raise AssertionError("actual original fixture source pin")
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


class ReplayControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.requirements = json.loads((HERE / "INPUT_REQUIREMENTS.json").read_bytes())
        cls.corpus = original_module("fixture_original_corpus",
            "frozen/research/ndu_portfolio_continuation_20261229/natural_inputs/corpus.py")
        cls.ridge = original_module("fixture_original_ridge", "ridge_readout.py")
        source = (ORIGINAL / "run_text_comparison.py").read_bytes()
        pin = next(r for r in cls.requirements["sources"] if r["path"].endswith("/run_text_comparison.py"))
        assert hashlib.sha256(source).hexdigest() == pin["sha256"]
        # Import only this exact pure helper, without importing Torch or main().
        node = next(n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef)
                    and n.name == "array_digest")
        namespace = dict(hashlib=hashlib, json=json, np=np)
        exec(compile(ast.Module(body=[node], type_ignores=[]), "original-array-digest", "exec"), namespace)
        cls.array_digest = staticmethod(namespace["array_digest"])
        source_sha = cls.requirements["required_archive_members"]["private_data/pg11.txt"]["sha256"]
        chapters, _ = cls.corpus.load_book(INPUTS / "private_data/pg11.txt", source_sha)
        cls.chapters = {i: chapters[i] for i in range(1, 11)}
        cls.source_sha = source_sha

    def test_all_four_actual_window_ledgers_match_original_corpus_and_stream(self):
        for pin in self.requirements["seeds"]:
            x, y, receipt = validate_windows(INPUTS, pin, self.chapters,
                                              self.array_digest, self.source_sha)
            self.assertEqual(x.shape, y.shape)
            self.assertEqual(receipt["exact_window_stream_sha256"], pin["exact_window_stream_sha256"])
            self.assertEqual(receipt["target_exposures"], 51200)

    def test_reordered_actual_ledger_is_rejected(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as temporary:
            root = Path(temporary)
            (root / "run").mkdir()
            shutil.copyfile(INPUTS / "run/windows_2941.npz", root / "run/windows_2941.npz")
            ledger = json.loads((INPUTS / "run/window_ledger_2941.json").read_bytes())
            ledger["rows"][0], ledger["rows"][1] = ledger["rows"][1], ledger["rows"][0]
            (root / "run/window_ledger_2941.json").write_text(json.dumps(ledger))
            with self.assertRaisesRegex(IdentityFailure, "original ledger order"):
                validate_windows(root, self.requirements["seeds"][0], self.chapters,
                                 self.array_digest, self.source_sha)

    def test_one_changed_actual_target_rejects_before_any_source_replay(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as temporary:
            root = Path(temporary)
            (root / "run").mkdir()
            with np.load(INPUTS / "run/windows_2941.npz", allow_pickle=False) as values:
                x, y = values["x"].copy(), values["y"].copy()
            y[0, 0, 0] ^= 1
            np.savez(root / "run/windows_2941.npz", x=x, y=y)
            with self.assertRaisesRegex(IdentityFailure, "original window stream"):
                validate_windows(root, self.requirements["seeds"][0], self.chapters,
                                 self.array_digest, self.source_sha)

    def test_array_identity_keeps_dtype_shape_and_signed_zero(self):
        a = np.array([0.0, 1.0], dtype=np.float64)
        self.assertTrue(same_array(a, a.copy()))
        self.assertFalse(same_array(a, np.array([-0.0, 1.0])))
        self.assertFalse(same_array(a, a.astype(np.float32)))
        self.assertFalse(same_array(a, a.reshape(1, 2)))

    def test_raw_loss_and_projected_metrics_share_one_score_call(self):
        scores = np.array([[2., -1., 0.], [.2, .3, .5], [-.5, .5, 1.]])
        labels = np.array([0, 1, 2], dtype=np.int64)
        class Head:
            calls = 0
            def scores(self, hidden):
                self.calls += 1
                return scores.copy()
        class Budget:
            def check(self, phase):
                pass
        head = Head()
        result, retained = score_head(head, [(np.zeros((3, 1)), labels)], 3,
                                      self.ridge, Budget(), "fixture", retain=True)
        raw = ((scores - np.eye(3)[labels]) ** 2).sum(axis=1)
        self.assertEqual(head.calls, 1)
        self.assertAlmostEqual(result["raw_squared_loss"], float(raw.mean()), places=14)
        np.testing.assert_allclose(retained[1][0], raw, rtol=0, atol=2e-15)
        self.assertNotAlmostEqual(result["raw_squared_loss"], result["brier_per_target"], places=4)

    def test_expired_work_budget_preserves_failure_progress_without_sleep(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as temporary:
            root = Path(temporary)
            budget = WorkBudget(root, root, time.monotonic() - 571)
            with self.assertRaisesRegex(BudgetFailure, "provider work deadline"):
                budget.check("controlled-expiry")
            progress = json.loads((root / "quadratic_PROGRESS.json").read_bytes())
            self.assertEqual(progress["resources"]["phase"], "controlled-expiry")
            self.assertEqual(progress["resources"]["forward_attempts"], {})


if __name__ == "__main__":
    unittest.main(verbosity=2)
