"""Exercise continuation failures with real archived receipts and temporary copies."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SCRIPT = HERE / "verify_continuation.py"
COLAB5 = ROOT / "qualification/wsp_r20_20261214/cloud/colab_5.json"


class ContinuationTests(unittest.TestCase):
    def invoke(self, *arguments):
        return subprocess.run([sys.executable, "-B", str(SCRIPT), *map(str, arguments)],
                              text=True, capture_output=True, check=False)

    def copy_pinned_archive(self, destination):
        lock = json.loads((HERE / "continuation_lock.json").read_bytes())
        for name in lock["files"]:
            target = destination / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, target)

    def test_real_archive_reproduces_and_stays_closed(self):
        p = self.invoke()
        self.assertEqual(p.returncode, 0, p.stderr)
        r = json.loads(p.stdout)
        self.assertEqual((r["shards"], r["candidates"], r["missing"]), (list(range(6)), 48, [6, 7]))
        self.assertEqual((r["write_budget"]["dominated_by_111"], r["write_budget"]["feasible_gradients"]), (48, 20))
        self.assertEqual((r["selection_freezable"], r["F_examples_read"], r["jobs_launched"]), (False, False, 0))

    def test_incomplete_cannot_freeze_or_satisfy_gate(self):
        with tempfile.TemporaryDirectory(prefix="scan-continuation-") as tmp:
            destination = Path(tmp) / "selection.json"
            for flags in [("--require-complete",), ("--freeze", destination)]:
                with self.subTest(flags=flags):
                    p = self.invoke(*flags)
                    self.assertEqual(p.returncode, 2)
                    self.assertIn("Incomplete C", p.stderr)
                    self.assertFalse(destination.exists())

    def test_changed_source_and_candidate_are_rejected(self):
        mutations = [
            ("qualification/wsp_semantic_20261214/cloud/scan_shard_6.py", "source"),
            ("qualification/wsp_r20_20261214/cloud/colab_5.json", "candidate"),
        ]
        for name, kind in mutations:
            with self.subTest(kind=kind), tempfile.TemporaryDirectory(prefix="scan-pins-") as tmp:
                root = Path(tmp)
                self.copy_pinned_archive(root)
                path = root / name
                if kind == "source":
                    path.write_bytes(path.read_bytes() + b"\n# changed source\n")
                else:
                    data = json.loads(path.read_bytes())
                    data[0]["study"]["candidates"][0]["params_sha256"] = "0" * 64
                    path.write_text(json.dumps(data))
                p = self.invoke("--root", root)
                self.assertEqual(p.returncode, 2)
                self.assertIn("Pinned source or receipt changed", p.stderr)

    def test_duplicate_cannot_be_counted_as_progress(self):
        p = self.invoke(COLAB5)
        self.assertEqual(p.returncode, 2)
        self.assertIn("already archived shard", p.stderr)

    def test_uncollected_and_cpu_cannot_fill_cloud_gap(self):
        for kind in ("uncollected", "cpu"):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory(prefix="scan-extra-") as tmp:
                data = json.loads(COLAB5.read_bytes())
                if kind == "uncollected":
                    data[0]["state"] = "REMOTE_TERMINAL"
                else:
                    data[0]["study"]["shard"]["index"] = 6
                    data[0]["provider"] = "cpu"
                    data[0]["study"]["device"]["device"] = "cpu"
                path = Path(tmp) / "receipt.json"
                path.write_text(json.dumps(data))
                p = self.invoke(path)
                self.assertEqual(p.returncode, 2)
                self.assertIn("not collected" if kind == "uncollected" else "cannot fill T4", p.stderr)


if __name__ == "__main__":
    unittest.main()
