"""Build only artificial private bundles; never execute their cloud actor."""
import ast
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from test_online_admission import HERE, bind, fixture


class BundleBindingTests(unittest.TestCase):
    def test_bundle_preserves_gate_inputs_modules_and_package_imports(self):
        with tempfile.TemporaryDirectory() as temporary:
            private = Path(temporary)
            plan, inputs, gate, fixed = fixture()
            bind(plan, gate, fixed)
            fit = private/"artificial_fit"
            fit.mkdir()
            for name, value in (("ONLINE_GATE.json", gate), ("CRITICS_FIXED_BEFORE_TEST_SCORING.json", fixed)):
                # Match the fixture binding's exact JSON bytes.
                raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()
                (fit/name).write_bytes(raw)
            output = private/"artificial_bundle"
            result = subprocess.run([sys.executable, str(HERE/"bundle.py"), "--fit", str(fit), "--out", str(output)],
                                    text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            values = {}
            for node in ast.parse((output/"cloud_task.py").read_text()).body:
                if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
                    try:
                        values[node.targets[0].id] = ast.literal_eval(node.value)
                    except (ValueError, TypeError):
                        pass
            self.assertEqual(values["SOURCE_ORIGINALS"]["INPUTS.json"].encode(), (HERE/"INPUTS.json").read_bytes())
            for name in ("ONLINE_GATE.json", "CRITICS_FIXED_BEFORE_TEST_SCORING.json"):
                self.assertEqual(values["SOURCE_ORIGINALS"][name].encode(), (fit/name).read_bytes())
            self.assertEqual(hashlib.sha256(values["SOURCE"].encode()).hexdigest(), values["SOURCE_SHA256"])
            self.assertEqual(len(values["DECODER_SOURCES"]), 11)
            # Execute only the real source's installation helper in a clean process.
            installer = next(node for node in ast.parse(values["SOURCE"]).body
                             if isinstance(node, ast.FunctionDef) and node.name == "prepare_bundled_modules")
            data = {key: values[key] for key in ("DECODER_SOURCES", "DECODER_SOURCE_IDENTITIES")}
            (private/"modules.json").write_text(json.dumps(data))
            script = "import json,hashlib,sys\nfrom pathlib import Path\nOUT=Path(sys.argv[1])\n"
            script += "globals().update(json.loads((OUT/'modules.json').read_text()))\n"
            script += "def sha(raw): return hashlib.sha256(raw).hexdigest()\n"+ast.unparse(installer)+"\n"
            script += "prepare_bundled_modules()\nimport online_contract,online_flow,processor_preflight\n"
            script += "from constrained_controller import inference,uncertainty_observation\n"
            script += "assert 'torch' not in sys.modules and 'transformers' not in sys.modules\nprint('pure package imports passed')\n"
            probe = subprocess.run([sys.executable, "-c", script, str(private)], text=True, capture_output=True)
            self.assertEqual(probe.returncode, 0, probe.stderr)
            self.assertIn("pure package imports passed", probe.stdout)

    def test_missing_fitted_gate_produces_no_runnable_bundle(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)/"no_bundle"
            result = subprocess.run([sys.executable, str(HERE/"bundle.py"), "--fit", temporary, "--out", str(output)],
                                    text=True, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
