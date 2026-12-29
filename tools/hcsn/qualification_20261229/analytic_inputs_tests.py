"""Positive and incomplete historical input fixtures. No model execution."""
from pathlib import Path
import tempfile
import unittest
import run_cpu as driver


class AnalyticInputs(unittest.TestCase):
    def test_both_named_observations(self):
        report = {}
        self.assertTrue(driver.bind_analytic_inputs(driver.ROOT, report))
        state = report["analytic_preflight"]
        observed = state["observed_sha256"]
        self.assertEqual(len(observed), 13)
        self.assertIn("theta_edit_selection_20261229/SELECTION.lock.json", observed)
        names = ["old_files_before_sha256", "old_files_after_sha256"]
        full = {name: dict(observed) for name in names}
        self.assertTrue(driver.analytic_receipt_matches(state, full))
        for key in names:
            for path in observed:
                with self.subTest(record=key, path=path):
                    reduced = {name: dict(observed) for name in names}
                    reduced[key].pop(path)
                    self.assertFalse(driver.analytic_receipt_matches(state, reduced))

    def test_missing_lock_before_numerics(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            lock = "theta_edit_selection_20261229/SELECTION.lock.json"
            for name in driver.ANALYTIC_INPUTS:
                if name != lock:
                    p = root / "tools/hcsn" / name
                    p.parent.mkdir(parents=True, exist_ok=True)
                    p.write_bytes(name.encode())
            report = {}
            self.assertFalse(driver.bind_analytic_inputs(root, report))
            self.assertEqual(report["analytic_preflight"]["missing"], [lock])
