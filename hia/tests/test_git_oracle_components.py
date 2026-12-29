"""Exercise component discovery with real fixture Git objects and retained source bytes."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "hia"))
import validate


class OracleComponentDiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="hia-oracle-component-")
        self.addCleanup(self.temporary.cleanup)
        self.repo = Path(self.temporary.name).resolve()
        owner = self.repo / "codex-rs/example/original.rs"
        owner.parent.mkdir(parents=True)
        owner.write_text("original discovery fixture; never compiled as a product\n")
        for args in (("init", "-q"), ("add", "codex-rs"),
                     ("-c", "user.name=Oracle fixture", "-c",
                      "user.email=oracle@example.invalid", "commit", "-qm", "original")):
            self.git(*args)
        revision = self.git("rev-parse", "HEAD")
        tests = self.repo / "hia/tests"
        tests.mkdir(parents=True)
        owner_path = "codex-rs/example/original.rs"
        digest = hashlib.sha256(owner.read_bytes()).hexdigest()
        (tests / "test_responses_dispatch_abi.py").write_text(
            f"ORIGINAL = {revision!r}\nOWNER = {owner_path!r}\nOWNER_SHA = {digest!r}\n")
        self.original = {"revision": revision, "path": owner_path, "sha256": digest}
        self.directory = self.repo / "hia/oracles/prompt_local_shadow_encoding"

    def git(self, *args):
        return subprocess.check_output(
            ["git", "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false",
             "-C", str(self.repo), *args], text=True, stderr=subprocess.PIPE,
            timeout=30).strip()

    def selection(self, modules):
        (self.repo / "hia/toolchain.json").write_text(json.dumps({
            "schema": "codex.hia.toolchain.v1", "modules": modules,
        }))

    def retained_component(self):
        shutil.copytree(ROOT / "hia/oracles/prompt_local_shadow_encoding", self.directory)

    def test_absent_unselected_component_keeps_the_original_real_oracle(self):
        self.assertEqual(validate.git_oracles(self.repo), [self.original])
        self.assertEqual(validate.admit_git_oracles(self.repo), [self.original])
        self.selection(["responses_dispatch"])
        self.assertEqual(validate.git_oracles(self.repo), [self.original])
        self.assertEqual(validate.admit_git_oracles(self.repo), [self.original])

    def test_selected_or_present_component_requires_complete_manifests(self):
        self.selection(["prompt_local_shadow_encoding"])
        with self.assertRaises(FileNotFoundError):
            validate.git_oracles(self.repo)
        self.selection(["responses_dispatch"])
        source = self.repo / "hia/prompt_local_shadow_encoding.hepta"
        source.write_text("presence fixture; no native execution\n")
        with self.assertRaises(FileNotFoundError):
            validate.git_oracles(self.repo)
        source.unlink()
        self.directory.mkdir(parents=True)
        with self.assertRaises(FileNotFoundError):
            validate.git_oracles(self.repo)

    def test_complete_real_component_retains_all_ten_original_bindings(self):
        self.retained_component()
        self.selection(["prompt_local_shadow_encoding"])
        full = json.loads((self.directory / "manifest.json").read_text())
        raw = json.loads((self.directory / "raw_source_manifest.json").read_text())
        expected = [{
            "revision": full["original_commit"], "tree": full["original_tree"],
            "path": row["original_path"], "sha256": row["sha256"], "bytes": row["bytes"],
            "git_blob": row["git_blob"], "ancestor": True,
        } for row in [*full["files"], *raw["files"]]]
        self.assertEqual(len(expected), 10)
        self.assertEqual(validate.git_oracles(self.repo), [self.original, *expected])
        self.selection(["responses_dispatch"])
        self.assertEqual(validate.git_oracles(self.repo), [self.original, *expected])

    def test_partial_or_mutated_real_component_is_rejected(self):
        self.retained_component()
        full = json.loads((self.directory / "manifest.json").read_text())
        retained = self.repo / full["files"][0]["retained_path"]
        for path in (self.directory / "manifest.json",
                     self.directory / "raw_source_manifest.json", retained):
            with self.subTest(path=path.name):
                original = path.read_bytes()
                try:
                    path.unlink()
                    with self.assertRaises(FileNotFoundError):
                        validate.git_oracles(self.repo)
                    path.write_bytes(original + b"\n")
                    with self.assertRaises(ValueError):
                        validate.git_oracles(self.repo)
                finally:
                    path.write_bytes(original)

    def test_invalid_selection_is_not_assumed_to_mean_unselected(self):
        path = self.repo / "hia/toolchain.json"
        for value in (None, {}, {"schema": "other", "modules": ["responses_dispatch"]},
                      {"schema": "codex.hia.toolchain.v1", "modules": []},
                      {"schema": "codex.hia.toolchain.v1", "modules": {}},
                      {"schema": "codex.hia.toolchain.v1", "modules": [False]},
                      {"schema": "codex.hia.toolchain.v1", "modules": ["bad/name"]},
                      {"schema": "codex.hia.toolchain.v1",
                       "modules": ["responses_dispatch", "responses_dispatch"]}):
            with self.subTest(selection=value):
                path.write_text(json.dumps(value))
                with self.assertRaises(ValueError):
                    validate.git_oracles(self.repo)


if __name__ == "__main__":
    unittest.main()
