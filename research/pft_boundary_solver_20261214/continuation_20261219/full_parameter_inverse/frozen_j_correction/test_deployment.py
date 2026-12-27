"""Bootstrap and deployment gates; child work is an explicit stdlib mock."""
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("correction_gate_launcher", HERE / "launch_correction.py")
launcher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(launcher)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


class DeploymentTests(unittest.TestCase):
    def test_exact_bundle_unpack_and_changed_source_refusal(self):
        metadata = json.loads((HERE / "deployment/DEPLOYMENT_MANIFEST.json").read_text())
        template = json.loads((HERE / "deployment/LAUNCH_ARGV_TEMPLATE.json").read_text())
        archive = Path("/tmp/pft_53fa14228509_frozen_j_correction_deployment_v1") / metadata["archive"]["name"]
        raw = archive.read_bytes()
        self.assertEqual(digest(raw), metadata["archive"]["sha256"])
        self.assertEqual(len(raw), metadata["archive"]["bytes"])
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary) / "fresh"
            script = template["extract_argv"][-1].replace(repr(template["upload_target"]), repr(str(archive)))
            script = script.replace(repr(metadata["remote_bundle"]), repr(str(destination)))
            command = [sys.executable, "-I", "-B", "-c", script]
            first = subprocess.run(command, capture_output=True, text=True, check=False)
            self.assertEqual(first.returncode, 0, first.stderr)
            second = subprocess.run(command, capture_output=True, text=True, check=False)
            self.assertNotEqual(second.returncode, 0)
            self.assertIn("fresh destination required", second.stderr)
            with zipfile.ZipFile(archive) as packaged:
                self.assertEqual(len(packaged.namelist()), 20)
                self.assertEqual(set(packaged.namelist()), set(metadata["files"]))
                for name, pinned in metadata["files"].items():
                    value = (destination / name).read_bytes()
                    self.assertEqual(value, packaged.read(name))
                    self.assertEqual(digest(value), pinned["sha256"])
            source = destination / "full_parameter_inverse/frozen_j_correction"
            receipt = launcher.verify_bundle(source, metadata["source_freeze_sha256"])
            self.assertEqual(len(receipt["files"]), 19)
            original = (source.parent / "SOURCE_FREEZE.json").read_bytes()
            self.assertEqual(digest(original), "73b9b18072c755c39c5ec501aaadbccf1f1c88953821c4dbc9e567dbcaa33f9f")
            for name, expected in json.loads(original)["files"].items():
                self.assertEqual(digest((source.parent / name).read_bytes()), expected)
            (source / "frozen_j_math.py").write_bytes(b"raise RuntimeError('must not run')\n")
            with self.assertRaisesRegex(ValueError, "source changed"):
                launcher.verify_bundle(source, metadata["source_freeze_sha256"])

    def test_source_gate_precedes_one_isolated_stdlib_mock_child(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "full_parameter_inverse/frozen_j_correction"
            source.mkdir(parents=True)
            pins = {}
            for name in launcher.SOURCE_NAMES:
                path = source / name
                path.parent.mkdir(parents=True, exist_ok=True)
                raw = b"# explicit mock dependency\n"
                if name == "run_correction.py":
                    raw = (b"import json,pathlib,sys\n"
                           b"assert 'torch' not in sys.modules and 'numpy' not in sys.modules\n"
                           b"out=pathlib.Path(sys.argv[sys.argv.index('--out')+1])\n"
                           b"receipt=json.loads((out/'SOURCE_ADMISSION.json').read_text())\n"
                           b"assert len(receipt['files'])==19 and receipt['verification_before_ml_interpreter_start']\n"
                           b"(out/'MOCK_CHILD.json').write_text(json.dumps({'admitted':True,'real_model':False}))\n")
                path.write_bytes(raw)
                pins[name] = digest(raw)
            manifest = (json.dumps({"schema": "pft.frozen-j-correction.executable-source-freeze.v1",
                                   "files": pins}, sort_keys=True) + "\n").encode()
            (source / "SOURCE_FREEZE.json").write_bytes(manifest)
            output = root / "output"
            argv = ["launch", "--model", str(root/"model"), "--config", str(root/"config"),
                    "--inputs", str(root/"inputs"), "--reference-run", str(root/"old_run"),
                    "--source-manifest-sha256", digest(manifest), "--out", str(output)]
            with patch.object(launcher, "HERE", source), patch.object(sys, "argv", argv):
                self.assertEqual(launcher.main(), 0)
            self.assertTrue(json.loads((output/"MOCK_CHILD.json").read_text())["admitted"])
            self.assertEqual(json.loads((output/"LAUNCH_RESULT.json").read_text())["child_returncode"], 0)


if __name__ == "__main__":
    unittest.main()


