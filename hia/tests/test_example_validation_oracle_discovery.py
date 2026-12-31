"""Discover complete example-validation originals without network access."""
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


class ExampleValidationOracleDiscoveryTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="hia-example-discovery-")
        self.addCleanup(temporary.cleanup)
        self.repo = Path(temporary.name).resolve()
        tests = self.repo / "hia/tests"
        tests.mkdir(parents=True)
        source = self.repo / "codex-rs/example/original.rs"
        source.parent.mkdir(parents=True)
        source.write_text("discovery-only original; no product execution\n")
        for args in (["init", "-q"], ["add", "codex-rs"],
                     ["-c", "user.name=Oracle fixture", "-c", "user.email=oracle@example.invalid",
                      "-c", "commit.gpgsign=false", "commit", "-qm", "original"]):
            subprocess.run(["git", "-C", str(self.repo), *args], check=True,
                           capture_output=True, timeout=30)
        revision = subprocess.check_output(
            ["git", "-C", str(self.repo), "rev-parse", "HEAD"], text=True, timeout=30).strip()
        self.original = dict(revision=revision, path="codex-rs/example/original.rs",
                             sha256=hashlib.sha256(source.read_bytes()).hexdigest())
        (tests / "test_responses_dispatch_abi.py").write_text(
            "ORIGINAL = " + repr(revision) + "\nOWNER = " + repr(self.original["path"])
            + "\nOWNER_SHA = " + repr(self.original["sha256"]) + "\n")
        self.fixture = tests / "fixtures/example_validation"

    def selection(self, names):
        (self.repo / "hia/toolchain.json").write_text(json.dumps(
            dict(schema="codex.hia.toolchain.v1", modules=names)))

    def retain(self):
        self.fixture.mkdir(parents=True)
        actual = ROOT / "hia/tests/fixtures/example_validation"
        shutil.copyfile(actual / "originals.json", self.fixture / "originals.json")
        shutil.copytree(actual / "originals", self.fixture / "originals")

    def test_absent_unselected_keeps_original_discovery(self):
        self.assertEqual(validate.git_oracles(self.repo), [self.original])
        self.selection(["responses_dispatch"])
        self.assertEqual(validate.git_oracles(self.repo), [self.original])

    def test_selected_or_present_missing_manifest_fails_closed(self):
        self.selection(["example_validation"])
        with self.assertRaises(FileNotFoundError):
            validate.git_oracles(self.repo)
        self.selection(["responses_dispatch"])
        source = self.repo / "hia/example_validation.hepta"
        source.write_text("component presence only; never executed\n")
        with self.assertRaises(FileNotFoundError):
            validate.git_oracles(self.repo)
        source.unlink()
        self.fixture.mkdir(parents=True)
        with self.assertRaises(FileNotFoundError):
            validate.git_oracles(self.repo)

    def test_complete_retained_component_exposes_every_original_file(self):
        self.retain()
        manifest = json.loads((self.fixture / "originals.json").read_text())
        expected = [dict(revision=manifest["source_revision"], tree=manifest["source_tree"],
                         path=row["source_path"], sha256=row["sha256"], bytes=row["bytes"],
                         git_blob=row["git_blob"], ancestor=True) for row in manifest["files"]]
        self.assertEqual(len(expected), 31)
        self.assertEqual(validate.git_oracles(self.repo), [self.original, *expected])
        self.selection(["example_validation"])
        self.assertEqual(validate.git_oracles(self.repo), [self.original, *expected])

    def test_original_manifest_or_member_mutation_is_rejected(self):
        self.retain()
        manifest = json.loads((self.fixture / "originals.json").read_text())
        for path in (self.fixture / "originals.json",
                     self.repo / manifest["files"][0]["fixture_path"]):
            with self.subTest(path=path.name):
                raw = path.read_bytes()
                try:
                    path.unlink()
                    with self.assertRaises(FileNotFoundError):
                        validate.git_oracles(self.repo)
                    path.write_bytes(raw + b"\n")
                    with self.assertRaises(ValueError):
                        validate.git_oracles(self.repo)
                finally:
                    path.write_bytes(raw)

    def test_broken_component_link_does_not_mean_absent(self):
        self.fixture.parent.mkdir(parents=True)
        self.fixture.symlink_to(self.repo / "missing-original-fixture")
        self.selection(["responses_dispatch"])
        with self.assertRaises(FileNotFoundError):
            validate.git_oracles(self.repo)


if __name__ == "__main__":
    unittest.main()
