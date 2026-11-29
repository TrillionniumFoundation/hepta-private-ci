"""Analytic geometry and output-ownership controls, not real-model experiments."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import numpy as np
from policy_geometry import numerical_checks, pair_boundary, promoting_delta

ROOT = Path(__file__).resolve().parent


class GeometryControls(unittest.TestCase):
    def test_analytic_controls_and_iteration_accounting(self):
        work = {}
        result = numerical_checks(work)
        self.assertTrue(result["linear_pair_control"])
        self.assertLess(abs(result["scalar_derivative_finite_difference"]), 1e-8)
        self.assertEqual(work["scalar_bisection_iterations"], 64)

    def test_outside_sufficient_convexity_is_unknown(self):
        self.assertIsNone(pair_boundary(np.array([6., 0., 0., .1]), 1, 5))

    def test_terminal_pair_tie_uses_action_index(self):
        result = pair_boundary(np.array([.1, .2, .3, .4]), 5, 4)
        self.assertEqual((result["distance"], result["competitor_wins_pair_tie"]), (.4, True))

    def test_rank_one_Q_promotion_and_protected_rows(self):
        h = np.zeros(49); h[-1] = 1
        logits = np.array([.1, .2, .3, .4])
        belief_score = np.tanh(.2)
        scores = np.array([0., .1, .2, .3, -belief_score, belief_score])
        delta, family, row = promoting_delta(logits, scores, np.ones(6, dtype=bool), 1, h)
        updated = logits + delta @ h
        self.assertEqual((family, row, int(np.count_nonzero(delta))), ("Q", 0, 1))
        self.assertGreater(updated[0], scores[2:].max())
        np.testing.assert_array_equal(updated[1:], logits[1:])


class OutputOwnershipControls(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.code = self.root / "code"; self.code.mkdir()
        for name in ("policy_geometry.py", "run_policy_cell_audit.py"):
            shutil.copyfile(ROOT / name, self.code / name)
        self.original = self.root / "original.json"
        self.original.write_text(json.dumps({"fit_ids": [11, 23, 37, 53, 71]}))
        self.pinned = self.root / "pinned"; self.pinned.mkdir()
        fixtures = {
            "study_io.py": "def gen_items(*args):\n    raise RuntimeError('owned-attempt sentinel')\n",
            "value_graph.py": "WORK = {}\n",
            "data_contract.py": "import json\nfrom pathlib import Path\ndef read(path):\n    return json.loads(Path(path).read_text())\n"}
        for name, content in fixtures.items():
            (self.pinned / name).write_text(content)
        protocol = json.loads((ROOT / "PROTOCOL_FROZEN.json").read_text())
        digest = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
        protocol["original_protocol_sha256"] = digest(self.original)
        protocol["loader_source_pins"] = [
            {"path": name, "sha256": digest(self.pinned / name)} for name in fixtures]
        (self.code / "PROTOCOL_FROZEN.json").write_text(json.dumps(protocol))
        self.output = self.root / "attempt"

    def tearDown(self):
        self.temporary.cleanup()

    def invoke(self):
        return subprocess.run([sys.executable, "-B", str(self.code / "run_policy_cell_audit.py"),
            "--output", str(self.output), "--pinned", str(self.pinned),
            "--inputs", str(self.root / "unused"), "--original-protocol", str(self.original)],
            capture_output=True, text=True, timeout=30)

    def snapshot(self):
        return {str(p.relative_to(self.output)): p.read_bytes()
                for p in self.output.rglob("*") if p.is_file()}

    def test_preexisting_success_directory_is_unchanged(self):
        self.output.mkdir()
        (self.output / "RESULT.json").write_bytes(b'{"status":"older-success"}\n')
        before = self.snapshot()
        run = self.invoke()
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("FileExistsError", run.stderr)
        self.assertEqual(self.snapshot(), before)

    def test_preflight_failure_does_not_touch_old_directory(self):
        self.output.mkdir()
        (self.output / "older.bin").write_bytes(bytes(range(256)))
        before = self.snapshot()
        self.original.write_text("{}")
        self.assertNotEqual(self.invoke().returncode, 0)
        self.assertEqual(self.snapshot(), before)

    def test_owned_failure_keeps_cost_and_repeat_does_not_overwrite(self):
        first = self.invoke()
        self.assertNotEqual(first.returncode, 0)
        failure = json.loads((self.output / "FAILURE.json").read_text())
        self.assertIn("owned-attempt sentinel", failure["traceback"])
        self.assertEqual(failure["partial_work"]["gen_input_reader_calls"], 1)
        self.assertEqual(failure["partial_work"]["scalar_bisection_iterations"], 64)
        self.assertGreaterEqual(failure["cpu_seconds"], 0)
        before = self.snapshot()
        self.assertNotEqual(self.invoke().returncode, 0)
        self.assertEqual(self.snapshot(), before)


if __name__ == "__main__":
    unittest.main()
