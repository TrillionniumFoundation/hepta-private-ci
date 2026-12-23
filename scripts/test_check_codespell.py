"""Regression coverage for byte-bound spelling exceptions."""
import contextlib
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).with_name("check_codespell.py")
BAD = "t" + "eh"


class SpellingPolicyTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix="spelling-fixture-")
        self.root = Path(self.directory.name)
        (self.root / "scripts").mkdir()
        (self.root / ".codespellrc").write_text(
            "[codespell]\ncheck-hidden = true\nskip = vendor\n"
        )
        (self.root / ".codespellignore").write_text("")
        (self.root / "doc.md").write_text("Clean documentation.\n")
        (self.root / "terms.md").write_text("O" + "CE is a named objective.\n")
        (self.root / "original.json").write_text(json.dumps({"observed_text": BAD}))
        (self.root / "encoded.py").write_text("PAYLOAD = '" + (BAD + "/") * 500 + "'\n")
        self.entries = [
            self.entry("original.json", "artifact"),
            self.entry("encoded.py", "encoded_python"),
        ]
        self.terms = {
            "schema": 1,
            "definitions": {"o" + "ce": "Optimized certainty equivalent."},
            "paths": {"terms.md": ["o" + "ce"],
                      "scripts/codespell_terms.json": ["o" + "ce"]},
        }
        self.policies()
        subprocess.run(["git", "init", "--quiet", "--template="], cwd=self.root, check=True)

    def tearDown(self):
        self.directory.cleanup()

    def entry(self, name, mode):
        data = (self.root / name).read_bytes()
        return {"path": name, "bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(), "mode": mode}

    def policies(self):
        (self.root / "scripts/codespell_artifacts.json").write_text(
            json.dumps({"schema": 1, "entries": self.entries})
        )
        (self.root / "scripts/codespell_terms.json").write_text(json.dumps(self.terms))

    def run_guard(self):
        return subprocess.run(
            [sys.executable, "-I", str(SCRIPT), "--root", str(self.root),
             "--timeout-seconds", "60"],
            capture_output=True, text=True, timeout=70,
        )

    def test_original_bytes_and_scoped_term_pass(self):
        result = self.run_guard()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('"encoded_sources": 1', result.stdout)

    def test_equal_size_evidence_mutation_fails(self):
        (self.root / "original.json").write_text(json.dumps({"observed_text": BAD[::-1]}))
        result = self.run_guard()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("identity changed", result.stderr)

    def test_typo_in_unlisted_prose_still_fails(self):
        (self.root / "doc.md").write_text(BAD + " documentation.\n")
        result = self.run_guard()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("doc.md:1:", result.stdout)

    def test_valid_term_is_not_global(self):
        (self.root / "doc.md").write_text("O" + "CE is a named objective.\n")
        result = self.run_guard()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("doc.md:1:", result.stdout)

    def test_encoded_source_adjacent_prose_remains_checked(self):
        path = self.root / "encoded.py"
        path.write_text(path.read_text() + "# " + BAD + " comment\n")
        self.entries[1] = self.entry("encoded.py", "encoded_python")
        self.policies()
        result = self.run_guard()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("encoded.py:2:", result.stdout)

    def test_missing_pinned_input_fails(self):
        (self.root / "original.json").unlink()
        result = self.run_guard()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("missing file", result.stderr)

    def test_symlink_cannot_replace_pinned_file(self):
        path = self.root / "original.json"
        path.rename(self.root / "moved.json")
        path.symlink_to(self.root / "moved.json")
        result = self.run_guard()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("regular in-tree", result.stderr)

    def test_duplicate_or_escaping_policy_fails(self):
        for entry in (self.entries[0].copy(), {"path": "../outside", "bytes": 0,
                                             "sha256": "0" * 64, "mode": "artifact"}):
            with self.subTest(path=entry["path"]):
                self.entries.append(entry)
                self.policies()
                result = self.run_guard()
                self.assertNotEqual(result.returncode, 0)
                self.entries.pop()

    def test_original_directory_skip_is_preserved(self):
        (self.root / "vendor").mkdir()
        (self.root / "vendor/fixture.md").write_text(BAD + "\n")
        result = self.run_guard()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('"legacy_skipped": 1', result.stdout)

    def test_evidence_changed_during_scan_is_rejected(self):
        spec = importlib.util.spec_from_file_location("spelling_guard", SCRIPT)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        original_run = subprocess.run
        changed = False

        def intercepted(argv, **kwargs):
            nonlocal changed
            result = original_run(argv, **kwargs)
            if "codespell_lib" in argv and not changed:
                path = self.root / "original.json"
                path.write_bytes(path.read_bytes() + b" ")
                changed = True
            return result

        with patch.object(module.subprocess, "run", side_effect=intercepted):
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaisesRegex(ValueError, "identity changed"):
                    module.check(self.root, 60)
        self.assertTrue(changed)


if __name__ == "__main__":
    unittest.main()
