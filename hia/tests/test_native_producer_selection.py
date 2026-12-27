"""Run the real Rust selection reader; protocol fixtures do not qualify a producer."""
import copy
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

HIA = Path(__file__).resolve().parents[1]


class SelectionAdmission(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rustc = os.environ.get("RUSTC") or shutil.which("rustc")
        if not rustc:
            raise RuntimeError("real rustc is required for selection admission")
        cls.temporary = tempfile.TemporaryDirectory(prefix="hia-selection-rust-")
        cls.addClassCleanup(cls.temporary.cleanup)
        root = Path(cls.temporary.name)
        cls.executable = root / "selection"
        receipt = json.dumps({"producer_sha256": "a" * 64,
                              "producer_manifest_sha256": "b" * 64,
                              "cold_report_sha256": "c" * 64}, indent=2, sort_keys=True)
        driver = root / "selection.rs"
        driver.write_text(
            'include!(' + json.dumps(str(HIA / "cargo_build.rs")) + ');\n'
            'fn main() { let mut input = String::new(); '
            'std::io::Read::read_to_string(&mut std::io::stdin(), &mut input).unwrap(); '
            'hia_admit_producer_selection(&input, ' + json.dumps(receipt) + '); '
            'print!("{}", hia_producer_selection_json(&input)); }\n')
        subprocess.run([rustc, "--edition=2024", "-O", str(driver), "-o", str(cls.executable)],
                       check=True, capture_output=True, timeout=120)
        cls.value = {"schema": "codex.hia.native-source-selection.v1", **{
            role: {"path": "/tmp/selection-\u754c/" + role, "sha256": digit * 64}
            for role, digit in (("producer", "a"), ("manifest", "b"), ("cold_report", "c"))}}

    def run_selection(self, raw):
        return subprocess.run([str(self.executable)], input=raw.encode(),
                              capture_output=True, timeout=30)

    def test_official_compact_and_existing_pretty_forms(self):
        forms = [json.dumps(self.value, sort_keys=True, separators=(",", ":")) + "\n",
                 json.dumps(self.value, sort_keys=True, indent=2) + "\n",
                 "\r\n\t" + json.dumps(self.value, ensure_ascii=False, indent=4) + " \t\n"]
        for raw in forms:
            with self.subTest(form=raw[:20]):
                result = self.run_selection(raw)
                self.assertEqual(result.returncode, 0, result.stderr.decode())
                self.assertEqual(json.loads(result.stdout), self.value)

    def test_closed_schema_and_invalid_json_are_rejected(self):
        compact = json.dumps(self.value, sort_keys=True, separators=(",", ":"))
        invalid = [compact + " false", compact[:-1] + ",}",
                   compact.replace('"schema":', '"schema":"duplicate","schema":'),
                   compact.replace('"path":', '"path":"/duplicate","path":', 1),
                   compact.replace(',"manifest":', '"manifest":', 1),
                   compact.replace('/tmp/', '/bad\\q/', 1),
                   compact.replace('/tmp/', '/bad\n/', 1),
                   compact.replace('"schema":', '"sc\\u0068ema":'),
                   compact.replace('\\u754c', '\\u75Zc', 1),
                   compact.replace('"path":', '"path" ', 1)]
        changes = [lambda v: v.pop("producer"),
                   lambda v: v.update(extra="unexpected"),
                   lambda v: v.update(schema="other-schema"),
                   lambda v: v["producer"].update(path="relative/path"),
                   lambda v: v["producer"].update(sha256="d" * 64),
                   lambda v: v["producer"].update(sha256="A" * 64),
                   lambda v: v["producer"].update(path=None),
                   lambda v: v["producer"].update(extra="unexpected"),
                   lambda v: v["producer"].update(path={"nested": "object"}),
                   lambda v: v.update(producer=[])]
        for change in changes:
            value = copy.deepcopy(self.value)
            change(value)
            invalid.append(json.dumps(value, sort_keys=True, separators=(",", ":")))
        for index, raw in enumerate(invalid):
            with self.subTest(case=index):
                result = self.run_selection(raw)
                self.assertNotEqual(result.returncode, 0, raw)


if __name__ == "__main__":
    unittest.main()
