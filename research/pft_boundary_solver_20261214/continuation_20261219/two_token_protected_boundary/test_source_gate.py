"""Stdlib launch check including frozen predecessor-helper consistency."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import launch_protected

HERE = Path(__file__).resolve().parent


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


class SourceGateTests(unittest.TestCase):
    def fixture(self, root):
        source = root / "bundle/two_token_protected_boundary"
        source.mkdir(parents=True)
        for name in launch_protected.SOURCE_NAMES:
            path = source / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("# Synthetic placeholder, never executed by the stdlib-only stub.\n")
        (source / "launch_protected.py").write_bytes((HERE / "launch_protected.py").read_bytes())
        (source / "run_protected.py").write_text(
            "import pathlib,sys\n"
            "assert 'torch' not in sys.modules and 'numpy' not in sys.modules\n"
            "assert '--previous-run' in sys.argv\n"
            "out=pathlib.Path(sys.argv[sys.argv.index('--out')+1])\n"
            "assert (out/'SOURCE_ADMISSION.json').is_file()\n"
            "(out/'STDLIB_CHILD.txt').write_text('No ML or model execution\\n')\n")
        old = source.parent / "two_token_boundary"
        prior = {"files": {name: digest((old / name).read_bytes()) for name in
                           ("boundary_math.py", "boundary_io.py", "boundary_observer.py")}}
        prior_raw = json.dumps(prior, sort_keys=True).encode()
        (old / "SOURCE_FREEZE.json").write_bytes(prior_raw)
        runtime = []
        for i, name in enumerate(("transformers.models.gpt_neox.modeling_gpt_neox", "transformers.modeling_rope_utils")):
            path = root / ("fake_runtime_%d.py" % i)
            raw = ("# Synthetic runtime identity " + name + "\n").encode()
            path.write_bytes(raw)
            runtime.append({"module": name, "path": str(path), "bytes": len(raw), "sha256": digest(raw)})
        (source / "PROTOCOL.json").write_text(json.dumps({"installed_transformers_sources": runtime,
            "predecessor_unprotected_source_freeze_sha256": digest(prior_raw)}))
        return source, self.refreeze_fixture(source)

    def refreeze_fixture(self, source):
        manifest = {"schema": "pft.two-token-protected-boundary.executable-source-freeze.v1",
                    "files": {name: digest((source / name).read_bytes()) for name in launch_protected.SOURCE_NAMES}}
        raw = json.dumps(manifest, sort_keys=True).encode()
        (source / "SOURCE_FREEZE.json").write_bytes(raw)
        return digest(raw)

    def command(self, source, pin, output):
        command = [sys.executable, "-I", "-B", str(source / "launch_protected.py")]
        arguments = {"model": "/not-loaded", "config": "/not-loaded", "inputs": "/not-loaded",
                     "reference-run": "/not-loaded", "previous-run": "/not-loaded",
                     "source-manifest-sha256": pin, "out": str(output)}
        for key, value in arguments.items():
            command.extend(["--" + key, value])
        return command

    def test_source_and_predecessor_helper_gate_precedes_the_only_child(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, pin = self.fixture(root)
            output = root / "run"
            result = subprocess.run(self.command(source, pin, output), capture_output=True, text=True, timeout=20)
            self.assertEqual(result.returncode, 0, result.stderr)
            receipt = json.loads((output / "LAUNCH_RESULT.json").read_text())
            self.assertEqual(receipt["child_returncode"], 0)
            self.assertFalse(receipt["automatic_retry"])
            self.assertTrue((output / "STDLIB_CHILD.txt").is_file())
            # Even a freshly recalculated NEW fixture manifest cannot relabel a
            # changed helper as the separately pinned frozen predecessor helper.
            (source.parent / "two_token_boundary/boundary_math.py").write_text("raise RuntimeError('never execute')\n")
            changed_pin = self.refreeze_fixture(source)
            rejected = root / "rejected"
            failure = subprocess.run(self.command(source, changed_pin, rejected), capture_output=True, text=True, timeout=20)
            self.assertNotEqual(failure.returncode, 0)
            self.assertIn("reused frozen helper differs", failure.stderr)
            self.assertFalse(rejected.exists())


if __name__ == "__main__":
    unittest.main()
