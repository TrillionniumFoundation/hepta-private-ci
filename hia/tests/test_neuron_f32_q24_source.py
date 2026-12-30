"""Reject altered complete Rust originals, routes and versioned identities."""
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from neuron_f32_q24_oracle import FIXTURE, ORIGINALS, ROOT, ROUTE, admit_source


class SourceAdmissionTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        shutil.copytree(ROOT / FIXTURE, self.root / FIXTURE)
        self.live = self.root / "codex-rs/hepta-neuron/src"
        self.live.mkdir(parents=True)
        for name in ORIGINALS:
            shutil.copyfile(ROOT / "codex-rs/hepta-neuron/src" / name, self.live / name)

    def test_complete_original_and_six_tests_admitted(self):
        manifest, _ = admit_source(self.root)
        self.assertEqual(set(manifest["files"]), set(ORIGINALS))
        self.assertEqual((self.live / "f32_q24_input_tests.rs").read_text().count("#[test]"), 6)

    def test_default_math_mutation_rejected(self):
        path = self.live / "f32_q24_input.rs"
        path.write_bytes(path.read_bytes().replace(b"exponent == 255", b"exponent == 254"))
        with self.assertRaises(AssertionError):
            admit_source(self.root)

    def test_duplicate_route_rejected(self):
        path = self.live / "f32_q24_input.rs"
        path.write_bytes(path.read_bytes() + ROUTE)
        with self.assertRaises(AssertionError):
            admit_source(self.root)

    def test_default_cfg_removal_rejected(self):
        path = self.live / "f32_q24_input.rs"
        path.write_bytes(path.read_bytes().replace(b'#[cfg(not(feature = "hia-native"))]\n', b""))
        with self.assertRaises(AssertionError):
            admit_source(self.root)

    def test_original_test_changes_rejected(self):
        path = self.live / "f32_q24_input_tests.rs"
        path.write_bytes(path.read_bytes().replace(b"0x4100_0001", b"0x4100_0000"))
        with self.assertRaises(AssertionError):
            admit_source(self.root)

    def test_reference_commit_change_rejected(self):
        path = self.root / FIXTURE / "manifest.json"
        data = json.loads(path.read_bytes())
        data["revision"] = "0" * 40
        path.write_text(json.dumps(data))
        with self.assertRaises(AssertionError):
            admit_source(self.root)

    def test_repinning_a_changed_fixture_rejected(self):
        from automation_interval_math_oracle import identity

        path = self.root / FIXTURE / "f32_q24_input.rs.txt"
        path.write_bytes(path.read_bytes() + b"\n")
        manifest = self.root / FIXTURE / "manifest.json"
        data = json.loads(manifest.read_bytes())
        actual = identity(path)
        for key in ("bytes", "sha256", "git_blob"):
            data["files"]["f32_q24_input.rs"][key] = actual[key]
        manifest.write_text(json.dumps(data))
        with self.assertRaises(AssertionError):
            admit_source(self.root)


if __name__ == "__main__":
    unittest.main()
