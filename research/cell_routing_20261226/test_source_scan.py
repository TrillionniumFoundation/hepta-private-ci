from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from source_scan import EXACT, deps, git_index, scan


class Scan(unittest.TestCase):
    def test_aliases_and_scopes(self):
        scope = {"alpha", "beta"}
        ws = {"dependencies": {"renamed": {"package": "alpha", "path": "x"}}}
        manifest = {"dependencies": {"renamed": {"workspace": True, "optional": True}},
                    "dev-dependencies": {"foreign": "3", "beta": "0.1"},
                    "target": {"x": {"build-dependencies": {"beta": {"path": "b"}}}}}
        self.assertEqual(deps(manifest, ws, scope), {
            "dependencies.optional": ["alpha"], "dev-dependencies": ["beta"],
            "target.build-dependencies": ["beta"]})

    def test_spelling(self):
        text = "// CellHeadV1\nCellHeadV11 other_CellHeadV1\nFoo::evaluate_selected("
        self.assertEqual(EXACT.findall(text), ["CellHeadV1", "evaluate_selected"])

    def test_index_and_mutation(self):
        with TemporaryDirectory() as path:
            root = Path(path)
            def git(*args):
                return subprocess.check_output(["git", "-C", path, *args]).decode().strip()
            git("init", "-q")
            w = root/"trillionnium"
            m = w/"crates"/"alpha"
            m.mkdir(parents=True)
            (w/"Cargo.toml").write_text('[workspace]\nmembers=["crates/alpha"]\n')
            (w/"Cargo.lock").write_text('[[package]]\nname="alpha"\nversion="1.0"\n')
            (m/"Cargo.toml").write_text('[package]\nname="alpha"\nversion="1.0"\n')
            code = m/"lib.rs"
            code.write_bytes(b"// CellHeadV1\n")
            (root/"notes.md").write_text("CellHeadV1\n")
            git("-c", "core.autocrlf=false", "add", ".")
            entries = list(git_index(root, git("write-tree")))
            a = scan(root, "chain", entries, "full")
            self.assertEqual(a["packages"]["alpha"]["rust_lines"], 1)
            self.assertEqual(len(a["terms"]["CellHeadV1"]), 2)
            b = scan(root, "chain", entries, "rust")
            self.assertEqual(len(b["terms"]["CellHeadV1"]), 1)
            with self.assertRaises(ValueError):
                scan(root, "chain", entries+entries, "full")
            code.write_bytes(b"// changed\n")
            with self.assertRaises(ValueError):
                scan(root, "chain", entries, "full")


if __name__ == "__main__":
    unittest.main()
