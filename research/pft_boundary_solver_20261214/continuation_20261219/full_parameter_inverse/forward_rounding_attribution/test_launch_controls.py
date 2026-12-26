"""Isolated stdlib-child source gates and the inherited file-size limit only."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("attribution_test_launcher", HERE / "launch_attribution.py")
launcher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(launcher)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


class SourceFixture:
    def __init__(self, root):
        self.root = root
        self.source = root / "full_parameter_inverse/forward_rounding_attribution"
        self.source.mkdir(parents=True)
        runtime = []
        for index, module in enumerate(("transformers.models.gpt_neox.modeling_gpt_neox",
                                        "transformers.modeling_rope_utils")):
            path = root / ("runtime_%d.py" % index)
            raw = ("# inspected runtime mock %d\n" % index).encode()
            path.write_bytes(raw)
            runtime.append({"module": module, "path": str(path), "sha256": digest(raw), "bytes": len(raw)})
        self.protocol = {"installed_transformers_sources": runtime}
        self.pins = {}
        for name in launcher.SOURCE_NAMES:
            path = self.source / name
            path.parent.mkdir(parents=True, exist_ok=True)
            raw = b"# explicit local mock dependency; no model code\n"
            if name == "PROTOCOL.json":
                raw = json.dumps(self.protocol, sort_keys=True).encode()
            if name == "run_attribution.py":
                raw = (b"import json,pathlib,sys\n"
                       b"assert 'torch' not in sys.modules and 'numpy' not in sys.modules\n"
                       b"assert sys.flags.isolated and sys.dont_write_bytecode\n"
                       b"out=pathlib.Path(sys.argv[sys.argv.index('--out')+1])\n"
                       b"receipt=json.loads((out/'SOURCE_ADMISSION.json').read_text())\n"
                       b"assert len(receipt['files'])==24 and len(receipt['runtime_files'])==2\n"
                       b"assert receipt['verification_before_ml_interpreter_start']\n"
                       b"(out/'MOCK_CHILD.json').write_text(json.dumps({'admitted':True,'real_model':False}))\n")
            path.write_bytes(raw)
            self.pins[name] = digest(raw)
        raw = (json.dumps({"schema": "pft.forward-rounding-attribution.executable-source-freeze.v1",
                           "files": self.pins}, sort_keys=True) + "\n").encode()
        (self.source / "SOURCE_FREEZE.json").write_bytes(raw)
        self.freeze = digest(raw)

    def argv(self, output):
        return ["launch", "--model", str(self.root / "model"), "--config", str(self.root / "config"),
                "--inputs", str(self.root / "inputs"), "--reference-run", str(self.root / "original"),
                "--correction-run", str(self.root / "historical"),
                "--source-manifest-sha256", self.freeze, "--out", str(output)]


class LaunchControlTests(unittest.TestCase):
    def test_all_source_and_installed_module_checks_precede_isolated_child(self):
        with tempfile.TemporaryDirectory() as temporary:
            fixture = SourceFixture(Path(temporary))
            output = fixture.root / "output"
            with patch.object(launcher, "HERE", fixture.source), patch.object(sys, "argv", fixture.argv(output)):
                self.assertEqual(launcher.main(), 0)
            self.assertEqual(json.loads((output / "MOCK_CHILD.json").read_text()),
                             {"admitted": True, "real_model": False})
            result = json.loads((output / "LAUNCH_RESULT.json").read_text())
            self.assertEqual(result["child_returncode"], 0)
            self.assertIn("--correction-run", result["command"])
            self.assertFalse(result["automatic_retry"])
            with patch.object(launcher, "HERE", fixture.source), patch.object(sys, "argv", fixture.argv(output)):
                with self.assertRaises(FileExistsError):
                    launcher.main()

    def test_changed_source_or_installed_runtime_refuses_before_child_and_output(self):
        for changed in ("attribution_math.py", "runtime"):
            with self.subTest(changed=changed), tempfile.TemporaryDirectory() as temporary:
                fixture = SourceFixture(Path(temporary))
                path = (fixture.source / changed) if changed != "runtime" else Path(
                    fixture.protocol["installed_transformers_sources"][0]["path"])
                path.write_bytes(b"# deliberately different test fixture\n")
                output = fixture.root / "must_not_exist"
                with patch.object(launcher, "HERE", fixture.source), patch.object(sys, "argv", fixture.argv(output)), \
                     patch.object(launcher.subprocess, "run") as child:
                    with self.assertRaisesRegex(ValueError, "source changed"):
                        launcher.main()
                    child.assert_not_called()
                self.assertFalse(output.exists())

    @unittest.skipUnless(os.name == "posix", "registered supervisor is Linux-only")
    def test_real_isolated_child_inherits_four_MiB_file_cap_without_model(self):
        outer = HERE / "deployment/supervise_forward_rounding_attribution.py"
        program = (
            "import importlib.util,json,pathlib,resource,signal,sys\n"
            "spec=importlib.util.spec_from_file_location('outer_limit_fixture',sys.argv[1])\n"
            "module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)\n"
            "module.apply_file_limit()\n"
            "signal.signal(signal.SIGXFSZ,signal.SIG_IGN)\n"
            "target=pathlib.Path(sys.argv[2]);failed=False\n"
            "try:\n"
            "    with target.open('xb') as stream: stream.write(b'x'*(module.FILE_BYTES+1))\n"
            "except OSError: failed=True\n"
            "print(json.dumps({'failed_at_cap':failed,'size':target.stat().st_size,\n"
            " 'limit':list(resource.getrlimit(resource.RLIMIT_FSIZE)),'model_executed':False}))\n")
        with tempfile.TemporaryDirectory() as temporary:
            target = Path(temporary) / "capped.bin"
            result = subprocess.run([sys.executable, "-I", "-B", "-c", program, str(outer), str(target)],
                capture_output=True, text=True, timeout=15, check=False, start_new_session=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            receipt = json.loads(result.stdout)
            self.assertTrue(receipt["failed_at_cap"])
            self.assertEqual(receipt["limit"], [4*1024**2, 4*1024**2])
            self.assertLessEqual(receipt["size"], 4*1024**2)
            self.assertFalse(receipt["model_executed"])


if __name__ == "__main__":
    unittest.main()
