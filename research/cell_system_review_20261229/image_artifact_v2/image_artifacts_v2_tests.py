"""Bounded real-Torch storage regressions and one saved-artifact CLI compaction."""
import argparse
import ast
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

import numpy as np
import torch

from image_artifacts_v2 import (KEYS, TENSOR_BYTES, canonical, load_snapshot,
    save_reconstructions, sha, tensor_bytes, verify_sources)

ROOT = Path(__file__).resolve().parents[3]
LEGACY = ROOT / "research/ndu_portfolio_continuation_20261229/natural_inputs/image_reconstruction"
HERE = Path(__file__).resolve().parent
CONFIG = None
OBSERVATIONS = {}


class ImageArtifactV2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        verify_sources(ROOT, CONFIG.source_freeze_sha256)
        sys.path.insert(0, str(LEGACY))
        spec = importlib.util.spec_from_file_location("frozen_train_image", LEGACY / "train_image.py")
        cls.legacy = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.legacy)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=CONFIG.private_workdir)
        self.addCleanup(self.temp.cleanup)
        self.work = Path(self.temp.name)
        grid = torch.arange(256*784, dtype=torch.float32).reshape(256, 28, 28)
        self.parents = {k: (grid + i).clone() for i, k in enumerate(KEYS)}
        self.views = {k: value[:8] for k, value in self.parents.items()}

    def pack_command(self, output, digest=None):
        return [sys.executable, "-B", str(HERE / "pack_image_v2.py"),
            "--archive", CONFIG.archive, "--archive-sha256", digest or CONFIG.archive_sha256,
            "--aggregate", CONFIG.aggregate, "--aggregate-sha256", CONFIG.aggregate_sha256,
            "--source-freeze-sha256", CONFIG.source_freeze_sha256, "--output", str(output)]

    def test_real_torch_views_and_clone_roundtrip(self):
        old = self.work / "legacy.pt"
        old_pin = self.legacy.save_tensors(old, self.views)
        new = self.work / "compact.pt"
        pin = save_reconstructions(new, self.views)
        before, after = load_snapshot(old, compact=False), load_snapshot(new)
        self.assertEqual({k: x.untyped_storage().nbytes() for k, x in before.items()},
                         {k: 256*784*4 for k in KEYS})
        self.assertEqual({k: x.untyped_storage().nbytes() for k, x in after.items()},
                         {k: TENSOR_BYTES for k in KEYS})
        self.assertEqual({k: tensor_bytes(x) for k, x in after.items()},
                         {k: tensor_bytes(x) for k, x in self.views.items()})
        self.assertEqual(sum(x.numel()*x.element_size() for x in after.values()), 100352)
        self.assertLess(pin["bytes"], 128*1024)
        self.assertGreater(old_pin["bytes"], pin["bytes"]*25)
        OBSERVATIONS["synthetic_storage_reproduction"] = dict(
            original_file=old_pin, compact_file=pin, original_storage_bytes=3211264,
            compact_storage_bytes=100352, tensor_bytes_unchanged=True)

    def test_strict_reload_rejects_full_storage_view(self):
        stream = io.BytesIO()
        torch.save(self.views, stream)
        with self.assertRaisesRegex(ValueError, "excess"):
            load_snapshot(io.BytesIO(stream.getvalue()))

    def test_snapshot_schema_failures(self):
        for bad in ({k: v for k, v in self.views.items() if k != KEYS[0]},
                    dict(self.views, extra=torch.zeros(1)),
                    dict(self.views, normal=self.parents["normal"][:9]),
                    dict(self.views, normal=self.views["normal"].double()),
                    dict(self.views, normal=torch.full((8, 28, 28), float("nan")))):
            with self.subTest(keys=list(bad)), self.assertRaises(ValueError):
                save_reconstructions(self.work / "rejected.pt", bad)
            self.assertFalse((self.work / "rejected.pt").exists())

    def test_no_overwrite_or_source_mutation(self):
        originals = {k: tensor_bytes(x) for k, x in self.parents.items()}
        path = self.work / "compact.pt"
        save_reconstructions(path, self.views)
        raw = path.read_bytes()
        with self.assertRaises(FileExistsError):
            save_reconstructions(path, self.views)
        self.assertEqual(path.read_bytes(), raw)
        self.assertEqual({k: tensor_bytes(x) for k, x in self.parents.items()}, originals)

    def test_source_freeze_rejects_wrong_identity(self):
        with self.assertRaisesRegex(ValueError, "source-freeze identity"):
            verify_sources(ROOT, "0"*64)

    def test_training_entry_is_connected_without_science_changes(self):
        old = (LEGACY / "train_image.py").read_text().replace(
            "private_outputs = save_tensors(", "private_outputs = save_reconstructions(")
        new = (HERE / "train_image_v2.py").read_text()
        functions = lambda text: {node.name: ast.dump(node, include_attributes=False)
                                 for node in ast.parse(text).body
                                 if isinstance(node, ast.FunctionDef)}
        for name in ("train_arm", "metrics", "predictions"):
            self.assertEqual(functions(old)[name], functions(new)[name], name)
        result = subprocess.run([sys.executable, "-B", str(HERE/"train_image_v2.py"), "--help"],
                                capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--source-freeze-sha256", result.stdout)
        OBSERVATIONS["training_entry"] = dict(help_exit_code=0,
            arm_ast_equal_except_connected_snapshot_call=True, training_steps=0)

    def test_actual_saved_archive_cli(self):
        output = Path(CONFIG.private_workdir) / "actual_compaction"
        command = self.pack_command(output)
        process = subprocess.run(command, capture_output=True, check=False)
        (Path(CONFIG.private_workdir)/"pack.stdout.log").write_bytes(process.stdout)
        (Path(CONFIG.private_workdir)/"pack.stderr.log").write_bytes(process.stderr)
        self.assertEqual(process.returncode, 0, process.stderr.decode())
        result = json.loads((output/"COMPACTION_RECEIPT.json").read_bytes())
        self.assertEqual(json.loads(process.stdout), result)
        self.assertEqual((result["training_steps"], result["model_forward_calls"],
                          result["qualification_reruns"]), (0, 0, 0))
        self.assertTrue(result["cap_passed"])
        self.assertLess(result["compact_archive"]["bytes"], 4*1024*1024)
        self.assertEqual(len(result["first_eight_test_indices"]), 8)
        for row in result["arms"]:
            self.assertTrue(row["all_four_tensors_bitwise_equal"])
            self.assertEqual(row["original_storage_bytes"], {k: 256*784*4 for k in KEYS})
            self.assertEqual(row["compact_storage_bytes"], {k: TENSOR_BYTES for k in KEYS})
            self.assertLess(row["compact"]["bytes"], 128*1024)
        old_archive = Path(CONFIG.archive).read_bytes()
        self.assertEqual(sha(old_archive), CONFIG.archive_sha256)
        with zipfile.ZipFile(io.BytesIO(old_archive)) as old, zipfile.ZipFile(
                output/result["compact_archive"]["file"]) as new:
            for name in old.namelist():
                if name.endswith(".reconstructions.pt"):
                    before = load_snapshot(io.BytesIO(old.read(name)), compact=False)
                    after = load_snapshot(io.BytesIO(new.read(name)))
                    self.assertEqual({k: tensor_bytes(x) for k, x in before.items()},
                                     {k: tensor_bytes(x) for k, x in after.items()})
                else:
                    self.assertEqual(old.read(name), new.read(name), name)
        OBSERVATIONS["actual_compaction"] = result

    def test_pack_cli_rejects_wrong_archive_identity(self):
        output = self.work/"invalid_pack"
        process = subprocess.run(self.pack_command(output, "0"*64),
                                 capture_output=True, text=True, check=False)
        self.assertNotEqual(process.returncode, 0)
        self.assertIn("archive identity mismatch", process.stderr)
        self.assertFalse(output.exists())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("archive", "archive-sha256", "aggregate", "aggregate-sha256",
                 "source-freeze-sha256", "private-workdir"):
        parser.add_argument("--"+name, required=True)
    CONFIG = parser.parse_args()
    Path(CONFIG.private_workdir).mkdir(parents=True, exist_ok=False)
    torch.set_num_threads(2)
    torch.set_num_interop_threads(1)
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(ImageArtifactV2Tests)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    print(json.dumps(dict(schema="hepta.image-artifact-v2.bounded-tests.v1",
        methods=result.testsRun, failures=len(result.failures), errors=len(result.errors),
        skipped=len(result.skipped), all_passed=result.wasSuccessful(),
        torch=torch.__version__, numpy=np.__version__, source_freeze_sha256=CONFIG.source_freeze_sha256,
        training_steps=0, model_forward_calls=0, observations=OBSERVATIONS), sort_keys=True))
    raise SystemExit(0 if result.wasSuccessful() else 1)
