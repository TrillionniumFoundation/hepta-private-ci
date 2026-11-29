"""Driver evidence ownership and partial accounting using explicit fake loaders."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent


class DriverControls(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.code = self.root / "qualification" / ROOT.name
        self.code.mkdir(parents=True)
        for name in ("safe_q.py", "run_safe_q.py", "METHOD_FROZEN.json"):
            shutil.copyfile(ROOT / name, self.code / name)
        exact_name = "wsp_renewal_exact_certificate_20261129"
        exact_root = self.code.parent / exact_name
        exact_root.mkdir()
        shutil.copyfile(ROOT.parent / exact_name / "exact_dag_certificate.py",
                        exact_root / "exact_dag_certificate.py")
        self.original = self.root / "original.json"
        self.original.write_text(json.dumps({"fit_ids": [11, 23, 37, 53, 71]}))
        self.pinned = self.root / "pinned"; self.pinned.mkdir()
        fixtures = {
            "study_io.py": "def gen_items(*args):\n    raise RuntimeError('private inputs deliberately absent in CI')\n",
            "value_graph.py": "WORK = {}\n",
            "data_contract.py": "import json\nfrom pathlib import Path\ndef read(path):\n    return json.loads(Path(path).read_text())\n"}
        for name, text in fixtures.items():
            (self.pinned / name).write_text(text)
        sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
        protocol = json.loads((ROOT / "DRIVER_PROTOCOL.json").read_text())
        protocol["original_protocol_sha256"] = sha(self.original)
        protocol["loader_source_pins"] = [
            {"path": name, "sha256": sha(self.pinned / name)} for name in fixtures]
        (self.code / "DRIVER_PROTOCOL.json").write_text(json.dumps(protocol))
        self.output = self.root / "attempt"

    def tearDown(self):
        self.temp.cleanup()

    def invoke(self):
        return subprocess.run([sys.executable, "-B", str(self.code / "run_safe_q.py"),
            "--inputs", str(self.root / "unused"), "--pinned", str(self.pinned),
            "--original-protocol", str(self.original), "--output", str(self.output)],
            text=True, capture_output=True, timeout=30)

    def snapshot(self):
        return {str(p.relative_to(self.output)): p.read_bytes()
                for p in self.output.rglob("*") if p.is_file()}

    def test_existing_evidence_remains_unchanged(self):
        self.output.mkdir()
        (self.output / "original.bin").write_bytes(bytes(range(256)))
        before = self.snapshot()
        self.assertNotEqual(self.invoke().returncode, 0)
        self.assertEqual(self.snapshot(), before)

    def test_failed_parent_readers_are_charged_without_model_claim(self):
        run = self.invoke()
        self.assertNotEqual(run.returncode, 0)
        result = json.loads((self.output / "RESULT.json").read_text())
        self.assertEqual(len(result["parents"]), 5)
        for parent in result["parents"].values():
            self.assertEqual(parent["status"], "FAILED_OWNED_PARENT_ATTEMPT")
            self.assertEqual(parent["work"]["gen_input_reader_calls"], 1)
            self.assertEqual(parent["original_work"], {})
        before = self.snapshot()
        self.assertNotEqual(self.invoke().returncode, 0)
        self.assertEqual(self.snapshot(), before)


if __name__ == "__main__":
    unittest.main()
