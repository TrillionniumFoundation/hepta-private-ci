"""Offline transport/completion gates; no scientific trainer is invoked."""
import ast
import base64
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile
import build_training_cloud

ROOT = Path(__file__).resolve().parent
REFERENCE_ROOT = Path(os.environ.get("HEPTA_TRAINING_REFERENCE_ROOT",
    "/mnt/data/hepta_ndu_54bd/hcsn_phase_sources"))
ARCHIVE = ROOT.parent/"ndu_continuation_20261223/evidence/confirmation/confirmation_results.zip"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value)+"\n")


class Response(io.BytesIO):
    def __init__(self, raw, url):
        super().__init__(raw)
        self.url = url


class TrainingWrapperTests(unittest.TestCase):
    def test_deterministic_bundle_and_nested_source_identities(self):
        with tempfile.TemporaryDirectory(prefix="hcsn-training-build-test-") as directory:
            directory = Path(directory)
            first = build_training_cloud.build(directory/"first.py", directory/"first.json")
            second = build_training_cloud.build(directory/"second.py", directory/"second.json")
            raw = (directory/"first.py").read_bytes()
            self.assertEqual(raw, (directory/"second.py").read_bytes())
            self.assertEqual(first["payload_sha256"], second["payload_sha256"])
            config, encoded = [ast.literal_eval(node.value) for node in ast.parse(raw).body[:2]]
            bundle = base64.b64decode(encoded)
            self.assertEqual(sha(bundle), config["source_bundle_sha256"])
            with zipfile.ZipFile(io.BytesIO(bundle)) as archive:
                self.assertIn("evidence/qualification.json", archive.namelist())
                self.assertEqual(set(archive.namelist()), set(config["source_sha256"]))
                for name, identity in config["source_sha256"].items():
                    value = archive.read(name)
                    self.assertEqual(sha(value), identity)
                    if name.endswith(".py"):
                        compile(value, name, "exec")
            compile(raw, "training_cloud_entry.py", "exec")

    def local_response(self, url, timeout):
        path = ARCHIVE if url.endswith("confirmation_results.zip") else REFERENCE_ROOT/url.split("/tools/hcsn/", 1)[1]
        return Response(path.read_bytes(), url)

    def inventory(self, root):
        return {str(path.relative_to(root)): dict(bytes=path.stat().st_size, sha256=sha(path.read_bytes()))
                for path in root.rglob("*") if path.is_file() and path != root/"FILE_MANIFEST.json"}

    def fake_trainer(self, mode):
        def invoke(path, run_name):
            self.assertTrue(path.endswith("train_three_arm.py"))
            self.assertEqual(run_name, "__main__")
            source = Path(path).parent
            self.assertTrue((source/"evidence/qualification.json").is_file())
            output = Path(sys.argv[sys.argv.index("--output")+1])
            output.mkdir()
            training = json.loads((source/"TRAINING_PROTOCOL.json").read_text())
            if mode == "system_exit":
                partial = output/"models/seed_1103/plain_mlp/epoch_0.npz"
                partial.parent.mkdir(parents=True)
                partial.write_bytes(b"synthetic partial checkpoint retained\n")
                write_json(output/"summary.json", dict(completed=False, error_type="TimeoutError",
                    error="Synthetic scientific-cap failure", workload_wall_seconds=540.0))
                write_json(output/"FILE_MANIFEST.json", self.inventory(output))
                print("Synthetic partial run; no real training.")
                raise SystemExit(1)
            self.make_complete_fixture(output, source, training, mode)
            return {}
        return invoke

    def make_complete_fixture(self, output, source, training, mode):
        rows = []
        for seed in training["generator_seeds"]:
            for arm in training["arms"]:
                prefix = output/"models"/f"seed_{seed}"/arm
                prefix.mkdir(parents=True)
                checkpoints = []
                for epoch in range(5):
                    path = prefix/f"epoch_{epoch}.npz"
                    path.write_bytes(f"synthetic checkpoint {seed} {arm} {epoch}\n".encode())
                    record = dict(epoch=epoch, checkpoint=str(path.relative_to(output)),
                        checkpoint_sha256=sha(path.read_bytes()), optimizer_updates=34 if epoch else 0,
                        training_rows=1078 if epoch else 0)
                    checkpoints.append(record)
                    write_json(prefix/f"epoch_{epoch}.json", record)
                (prefix/"test_predictions.npz").write_bytes(b"synthetic predictions; no arrays decoded\n")
                row = dict(generator_seed=seed, arm=arm, checkpoints=checkpoints,
                    total_optimizer_updates=136, training_rows=4312, selected_epoch=0,
                    selected_checkpoint=checkpoints[0]["checkpoint"],
                    selected_checkpoint_sha256=checkpoints[0]["checkpoint_sha256"])
                rows.append(row)
                write_json(prefix/"summary.json", row)
                print(json.dumps(dict(event="arm_complete", seed=seed, arm=arm,
                                      selected_epoch=0, test_quality=0.123456789)), flush=True)
        sealed = json.loads((source/"evidence/qualification.json").read_text())
        bridge = dict(passed=True, source_ref=training["source_ref"],
                      local_source_sha256=sealed["local_source_sha256"])
        if mode == "qualification_binding":
            bridge["source_ref"] = "deliberately-wrong-reference"
        write_json(output/"runtime_bridge_qualification.json", bridge)
        write_json(output/"plain_qualification.json", dict(passed=True, directions=[{} for _ in range(8)]))
        source_names = ("bridge.py", "source_loader.py", "qualify_bridge.py", "train_three_arm.py",
                        "SOURCE_MANIFEST.json", "QUALIFICATION_PROTOCOL.json")
        write_json(output/"execution_inputs.json", dict(protocol=training,
            protocol_sha256=sha((source/"TRAINING_PROTOCOL.json").read_bytes()),
            archive_sha256=training["archive_sha256"],
            source_sha256={name: sha((source/name).read_bytes()) for name in source_names}))
        with zipfile.ZipFile(ARCHIVE) as archive:
            original = json.loads(archive.read("FILE_MANIFEST.json"))["files"]
        names = [f"old_bundle/data/{name}.npz" for name in
                 ("train", "validation_inputs", "validation_targets", "test_inputs", "test_targets")]
        names += [f"old_bundle/run/training/seed_{seed}/joint.npz" for seed in training["generator_seeds"]]
        write_json(output/"read_members.json", {name: original[name] for name in names})
        if mode == "epoch_exposure":
            rows[0]["checkpoints"][1]["training_rows"] = 1077
            write_json(output/"models/seed_1103/plain_mlp/epoch_1.json", rows[0]["checkpoints"][1])
        write_json(output/"summary.json", dict(completed=True, results=rows,
            protocol_sha256=sha((source/"TRAINING_PROTOCOL.json").read_bytes()), workload_wall_seconds=1.0))
        if mode == "missing_checkpoint":
            (output/"models/seed_3301/phase_trainable/epoch_4.npz").unlink()
        manifest = self.inventory(output)
        write_json(output/"FILE_MANIFEST.json", {"files": manifest} if mode == "wrapped_manifest" else manifest)

    def run_wrapper(self, directory, mode, expected_success=False):
        previous, old_path, old_argv = Path.cwd(), sys.path[:], sys.argv[:]
        bytecode, execute = sys.dont_write_bytecode, runpy.run_path
        stdout, stderr = io.StringIO(), io.StringIO()
        def network(url, timeout):
            if mode == "download_failure":
                raise OSError("Deliberate offline download failure")
            return self.local_response(url, timeout)
        try:
            os.chdir(directory)
            with patch("urllib.request.urlopen", side_effect=network), \
                    patch("runpy.run_path", side_effect=self.fake_trainer(mode)), \
                    contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                if expected_success:
                    execute(str(ROOT/"training_cloud_entry.py"))
                else:
                    with self.assertRaises(SystemExit) as error:
                        execute(str(ROOT/"training_cloud_entry.py"))
                    self.assertEqual(error.exception.code, 1)
        finally:
            os.chdir(previous)
            sys.path[:], sys.argv[:], sys.dont_write_bytecode = old_path, old_argv, bytecode
        status = json.loads((directory/"execution_status.json").read_text())
        raw = (directory/"hcsn_three_arm_results.zip").read_bytes()
        self.assertEqual(status["completed"], expected_success)
        self.assertEqual(status["collected_archive_sha256"], sha(raw))
        self.assertEqual(status["collected_archive_bytes"], len(raw))
        self.assertNotIn("test_quality", stdout.getvalue())
        self.assertNotIn("selected_epoch", stdout.getvalue())
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            self.assertIsNone(archive.testzip())
            manifest = json.loads(archive.read("FILE_MANIFEST.json"))["files"]
            self.assertEqual(set(archive.namelist()), set(manifest)|{"FILE_MANIFEST.json"})
            for name, identity in manifest.items():
                value = archive.read(name)
                self.assertEqual(len(value), identity["bytes"])
                self.assertEqual(sha(value), identity["sha256"])
        return status, raw

    def test_download_failure_retains_nested_frozen_source(self):
        with tempfile.TemporaryDirectory(prefix="training-download-test-") as directory:
            status, raw = self.run_wrapper(Path(directory), "download_failure")
            self.assertFalse(status["trainer_entered"])
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                self.assertIn("source/evidence/qualification.json", archive.namelist())
                self.assertIn("failure_traceback.txt", archive.namelist())

    def test_nonzero_system_exit_preserves_partial_checkpoint(self):
        with tempfile.TemporaryDirectory(prefix="training-exit-test-") as directory:
            status, raw = self.run_wrapper(Path(directory), "system_exit")
            self.assertEqual(status["scientific_failure"]["error_type"], "TimeoutError")
            self.assertIn("nonzero SystemExit", status["message"])
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                self.assertEqual(archive.read("training_outputs/models/seed_1103/plain_mlp/epoch_0.npz"),
                                 b"synthetic partial checkpoint retained\n")
                self.assertIn("training_outputs/FILE_MANIFEST.json", archive.namelist())

    def test_complete_nine_run_bundle_and_progress_hides_quality(self):
        with tempfile.TemporaryDirectory(prefix="training-success-test-") as directory:
            status, raw = self.run_wrapper(Path(directory), "success", expected_success=True)
            self.assertEqual(status["completed_arm_count"], 9)
            self.assertEqual(status["completion_gate"]["epoch_checkpoint_count"], 45)
            self.assertEqual(status["completion_gate"]["test_prediction_files"], 9)
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                self.assertIn(b"test_quality", archive.read("trainer_stdout.txt"))
                self.assertNotIn("files", json.loads(archive.read("training_outputs/FILE_MANIFEST.json")))
                self.assertIn("source/evidence/qualification.json", archive.namelist())
                self.assertIn("WRAPPER_COMPLETION_GATE.json", archive.namelist())

    def test_missing_checkpoint_is_not_accepted_as_complete(self):
        with tempfile.TemporaryDirectory(prefix="training-missing-test-") as directory:
            status, raw = self.run_wrapper(Path(directory), "missing_checkpoint")
            self.assertNotIn("completion_gate", status)
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                self.assertIn("training_outputs/models/seed_3301/phase_trainable/epoch_4.json", archive.namelist())

    def test_wrapped_scientific_manifest_is_rejected(self):
        with tempfile.TemporaryDirectory(prefix="training-manifest-test-") as directory:
            status, _ = self.run_wrapper(Path(directory), "wrapped_manifest")
            self.assertIn("Bare scientific manifest", status["message"])

    def test_runtime_qualification_source_binding_is_required(self):
        with tempfile.TemporaryDirectory(prefix="training-binding-test-") as directory:
            status, _ = self.run_wrapper(Path(directory), "qualification_binding")
            self.assertIn("qualification source binding", status["message"])

    def test_each_epoch_exposure_is_required(self):
        with tempfile.TemporaryDirectory(prefix="training-epoch-test-") as directory:
            status, _ = self.run_wrapper(Path(directory), "epoch_exposure")
            self.assertIn("Per-epoch update exposure", status["message"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
