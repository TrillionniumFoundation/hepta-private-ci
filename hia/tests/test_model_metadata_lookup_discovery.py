#!/usr/bin/env python3
"""Fail-closed discovery of the complete historical model-metadata-lookup source."""
import importlib.util
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "hia/tests/fixtures/model_metadata_lookup"
REVISION = "550ceb4bb925a9704f2d26bfef1199dcf87460ab"
sys.path.insert(0, str(ROOT / "hia"))
spec = importlib.util.spec_from_file_location("model_lookup_discovery_validator", ROOT / "hia/validate.py")
validator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(validator)

class HistoricalLookupDiscovery(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="hia-model-metadata-lookup-discovery-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        tests = self.root / "hia/tests"
        tests.mkdir(parents=True)
        (tests / "test_responses_dispatch_abi.py").write_text(
            'ORIGINAL = "' + "1" * 40 + '"\n'
            'OWNER = "codex-rs/original.rs"\n'
            'OWNER_SHA = "' + "2" * 64 + '"\n'
        )
        self.frozen = tests / "fixtures/model_metadata_lookup"
        self.select(["model_metadata_lookup"])

    def select(self, modules):
        (self.root / "hia/toolchain.json").write_text(json.dumps({
            "schema": "codex.hia.toolchain.v1", "modules": modules,
        }))

    def retain(self):
        shutil.copytree(FIXTURE, self.frozen)

    def discover(self):
        return validator.git_oracles(self.root)

    def test_complete_122_sources_are_required(self):
        self.retain()
        rows = self.discover()
        actual = [row for row in rows if row["revision"] == REVISION]
        expected = json.loads((FIXTURE / "originals.json").read_bytes())["files"]
        self.assertEqual(len(rows), 123)
        self.assertEqual(len(actual), 122)
        self.assertEqual(
            {(row["path"], row["bytes"], row["sha256"], row["git_blob"]) for row in actual},
            {(row["source_path"], row["bytes"], row["sha256"], row["git_blob"]) for row in expected},
        )
        self.assertTrue(all(row["ancestor"] is True for row in actual))

    def test_selected_module_cannot_omit_all_fixtures(self):
        with self.assertRaises(FileNotFoundError):
            self.discover()

    def test_present_fixture_directory_cannot_omit_manifest(self):
        self.retain()
        (self.frozen / "originals.json").unlink()
        with self.assertRaises(FileNotFoundError):
            self.discover()

    def test_present_kernel_cannot_omit_manifest(self):
        self.select(["network_host"])
        (self.root / "hia/model_metadata_lookup.hepta").write_text("selected component\n")
        with self.assertRaises(FileNotFoundError):
            self.discover()

    def test_broken_kernel_symlink_still_requires_manifest(self):
        self.select(["network_host"])
        (self.root / "hia/model_metadata_lookup.hepta").symlink_to("missing-source.hepta")
        with self.assertRaises(FileNotFoundError):
            self.discover()

    def test_unselected_absent_component_keeps_previous_discovery(self):
        self.select(["network_host"])
        rows = self.discover()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["revision"], "1" * 40)

    def test_changed_retained_original_is_rejected(self):
        self.retain()
        p = self.frozen / "originals/codex-rs/models-manager/src/manager.rs.txt"
        p.write_bytes(p.read_bytes() + b"\n")
        with self.assertRaisesRegex(ValueError, "retained source differs"):
            self.discover()

    def test_changed_manifest_is_rejected(self):
        self.retain()
        p = self.frozen / "originals.json"
        value = json.loads(p.read_bytes())
        value["file_count"] = 121
        p.write_text(json.dumps(value))
        with self.assertRaisesRegex(ValueError, "source manifest differs"):
            self.discover()

    def test_changed_commit_object_is_rejected(self):
        self.retain()
        p = self.frozen / "original-commit.raw"
        p.write_bytes(p.read_bytes() + b"\n")
        with self.assertRaisesRegex(ValueError, "commit object differs"):
            self.discover()

    def test_malformed_selection_is_rejected(self):
        for modules in ([], ["model_metadata_lookup", "model_metadata_lookup"], [True], "model_metadata_lookup"):
            with self.subTest(modules=modules):
                self.select(modules)
                with self.assertRaisesRegex(ValueError, "selected module inventory"):
                    self.discover()

if __name__ == "__main__":
    unittest.main()
