"""Stdlib-only source admission/child launch and Linux file-cap checks."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import launch_boundary

HERE = Path(__file__).resolve().parent


class LaunchTests(unittest.TestCase):
    def synthetic_bundle(self, root):
        source = root / "bundle/two_token_boundary"
        source.mkdir(parents=True)
        for name in launch_boundary.SOURCE_NAMES:
            path = source / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("# Synthetic admitted placeholder; never imported by the stub.\n")
        (source / "launch_boundary.py").write_bytes((HERE / "launch_boundary.py").read_bytes())
        (source / "run_boundary.py").write_text(
            "import pathlib,sys\n"
            "assert 'torch' not in sys.modules and 'numpy' not in sys.modules\n"
            "out=pathlib.Path(sys.argv[sys.argv.index('--out')+1])\n"
            "assert (out/'SOURCE_ADMISSION.json').is_file()\n"
            "(out/'STDLIB_CHILD_COMPLETED.txt').write_text('no ML import or model execution\\n')\n")
        runtime = []
        for i, module in enumerate(("transformers.models.gpt_neox.modeling_gpt_neox", "transformers.modeling_rope_utils")):
            path = root / ("fake_installed_%d.py" % i)
            raw = ("# No executable modeling code: " + module + "\n").encode()
            path.write_bytes(raw)
            runtime.append({"module": module, "path": str(path), "bytes": len(raw),
                            "sha256": hashlib.sha256(raw).hexdigest()})
        (source / "PROTOCOL.json").write_text(json.dumps({"installed_transformers_sources": runtime}))
        manifest = {"schema": "pft.two-token-head-boundary.executable-source-freeze.v1",
                    "files": {name: hashlib.sha256((source / name).read_bytes()).hexdigest()
                              for name in launch_boundary.SOURCE_NAMES}}
        raw = json.dumps(manifest, sort_keys=True).encode()
        (source / "SOURCE_FREEZE.json").write_bytes(raw)
        return source, hashlib.sha256(raw).hexdigest()

    def command(self, source, digest, output):
        command = [sys.executable, "-I", "-B", str(source / "launch_boundary.py")]
        for key, value in {"model": "/not-loaded", "config": "/not-loaded", "inputs": "/not-loaded",
                           "reference-run": "/not-loaded", "source-manifest-sha256": digest,
                           "out": str(output)}.items():
            command.extend(["--" + key, value])
        return command

    def test_verified_source_precedes_one_isolated_stdlib_child_and_tamper_blocks_launch(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, digest = self.synthetic_bundle(root)
            output = root / "run"
            child = subprocess.run(self.command(source, digest, output), capture_output=True, text=True, timeout=20)
            self.assertEqual(child.returncode, 0, child.stderr)
            receipt = json.loads((output / "LAUNCH_RESULT.json").read_text())
            self.assertEqual(receipt["child_returncode"], 0)
            self.assertFalse(receipt["automatic_retry"])
            self.assertTrue((output / "STDLIB_CHILD_COMPLETED.txt").is_file())
            self.assertIn("-I", receipt["command"])
            self.assertIn("-B", receipt["command"])
            (source / "boundary_core.py").write_text("raise RuntimeError('must never execute')\n")
            rejected = root / "rejected"
            attempt = subprocess.run(self.command(source, digest, rejected), capture_output=True, text=True, timeout=20)
            self.assertNotEqual(attempt.returncode, 0)
            self.assertIn("source changed", attempt.stderr)
            self.assertFalse(rejected.exists())

    @unittest.skipUnless(sys.platform == "linux", "registered outer is explicitly Linux-only")
    def test_outer_file_cap_is_effective_in_a_local_stdlib_child(self):
        outer = HERE / "deployment/supervise_two_token_boundary.py"
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "bounded.bin"
            code = (
                "import errno,json,pathlib,runpy\n"
                f"scope=runpy.run_path({str(outer)!r})\n"
                "scope['apply_file_limit']()\n"
                f"path=pathlib.Path({str(target)!r})\n"
                "caught=False\n"
                "try:\n"
                "    with path.open('xb') as stream: stream.write(b'x'*(4*1024**2+1))\n"
                "except OSError as error:\n"
                "    assert error.errno==errno.EFBIG\n"
                "    caught=True\n"
                "assert caught and path.stat().st_size==4*1024**2\n"
                "print(json.dumps({'file_bytes':path.stat().st_size,'model_executed':False}))\n")
            child = subprocess.run([sys.executable, "-I", "-B", "-c", code],
                                   capture_output=True, text=True, timeout=20)
            self.assertEqual(child.returncode, 0, child.stderr)
            self.assertEqual(json.loads(child.stdout), {"file_bytes": 4194304, "model_executed": False})


if __name__ == "__main__":
    unittest.main()
