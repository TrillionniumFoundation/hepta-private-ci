#!/usr/bin/env python3
"""Keep the local Gaussian route separate from production owner qualification."""
import copy
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "hia"))
import local_numeric_manifest as local
import validate


class LocalNumericManifestTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.repo = Path(self.temp.name)
        self.lock = json.loads((REPO / "hia/toolchain.json").read_text())
        roles = json.loads((REPO / "hia/joint_module_roles.json").read_text())
        self.row = copy.deepcopy(roles["local_numeric_modules"][0])
        self.roles = {"modules": copy.deepcopy(roles["modules"]),
                      "local_numeric_modules": [self.row]}
        for name in local.SOURCES | {"codex-rs/Cargo.toml"}:
            destination = self.repo / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(REPO / name, destination)

    def change_source(self, name, before, after):
        path = self.repo / name
        text = path.read_text()
        self.assertEqual(text.count(before), 1)
        path.write_text(text.replace(before, after))
        # Rebind edited fixture bytes so the route predicate, not an old digest,
        # must detect the semantic change.
        self.row["qualification_sources"][name] = hashlib.sha256(path.read_bytes()).hexdigest()

    def read(self):
        return local.local_numeric_entries(self.repo, self.lock, self.roles)

    def test_current_manifest_exposes_local_route_without_production_owner_claim(self):
        data = validate.manifest(REPO)
        selected = data["local_numeric_qualifications"]
        self.assertEqual(len(selected), 1)
        self.assertEqual(selected[0]["module"], local.MODULE)
        self.assertFalse(selected[0]["execution_qualification_transferred"])
        self.assertTrue(any("neuron_phase_belief" in owner["modules"]
                            for owner in data["owners"]))
        self.assertTrue(all(local.MODULE not in owner["modules"]
                            for owner in [*data["owners"], *data["link_owners"]]))

    def test_wrong_qualification_feature_is_rejected(self):
        self.row["qualification_consumer_packages"][0]["feature"] = "hia-native"
        with self.assertRaisesRegex(ValueError, "route declaration differs"):
            self.read()

    def test_missing_owned_link_is_rejected_even_with_current_source_digest(self):
        self.change_source(local.SITE,
                           'gaussian_owned::link_owned_native("gaussian_pairwise_frame");',
                           "// The numeric link is absent.")
        with self.assertRaisesRegex(ValueError, "owned link sites differ"):
            self.read()

    def test_extra_owned_link_is_rejected_even_with_current_source_digest(self):
        call = 'gaussian_owned::link_owned_native("gaussian_pairwise_frame");'
        self.change_source(local.SITE, call, call + "\n    " + call)
        with self.assertRaisesRegex(ValueError, "owned link sites differ"):
            self.read()

    def test_false_production_role_is_rejected(self):
        self.row["role"] = "current_opt_in_production"
        self.row["production_link_sites"] = [local.SITE]
        with self.assertRaisesRegex(ValueError, "separate local role"):
            self.read()

    def test_local_feature_cannot_enter_hia_native(self):
        self.change_source(local.CONSUMER["path"] + "/Cargo.toml", "hia-native = [\n",
                           'hia-native = [\n    "gaussian-pairwise-native",\n')
        with self.assertRaisesRegex(ValueError, "entered a production feature"):
            self.read()

    def test_owned_link_guard_cannot_be_removed(self):
        self.change_source(local.SITE,
                           '#[cfg(feature = "gaussian-pairwise-frame")]\n    '
                           'gaussian_owned::link_owned_native("gaussian_pairwise_frame");',
                           'gaussian_owned::link_owned_native("gaussian_pairwise_frame");')
        with self.assertRaisesRegex(ValueError, "lost its exact feature guard"):
            self.read()

    def test_helper_include_must_remain_in_every_recorded_build_closure(self):
        self.change_source(local.SITE, "mod gaussian_owned {",
                           '#[cfg(feature = "gaussian-pairwise-frame")]\n'
                           "mod gaussian_owned {")
        with self.assertRaisesRegex(ValueError, "recorded include"):
            self.read()

    def test_source_closure_cannot_be_empty(self):
        self.row["qualification_sources"] = {}
        with self.assertRaisesRegex(ValueError, "source closure differs"):
            self.read()

    def test_wrong_link_helper_is_rejected(self):
        self.row["qualification_link_helper"] = "link_native"
        with self.assertRaisesRegex(ValueError, "route declaration differs"):
            self.read()

    def test_missing_local_role_is_rejected(self):
        self.roles["local_numeric_modules"] = []
        with self.assertRaisesRegex(ValueError, "local roles and locked modules differ"):
            self.read()

    def test_duplicate_local_role_is_rejected(self):
        self.roles["local_numeric_modules"].append(copy.deepcopy(self.row))
        with self.assertRaisesRegex(ValueError, "local roles and locked modules differ"):
            self.read()

    def test_unregistered_local_role_is_rejected(self):
        self.roles["local_numeric_modules"][0]["module"] = "unregistered"
        with self.assertRaisesRegex(ValueError, "local roles and locked modules differ"):
            self.read()

    def test_local_role_cannot_enter_main_group(self):
        self.roles["modules"].append(copy.deepcopy(self.row))
        with self.assertRaisesRegex(ValueError, "main roles and locked modules differ"):
            self.read()

    def test_missing_main_role_is_rejected(self):
        self.roles["modules"].pop()
        with self.assertRaisesRegex(ValueError, "main roles and locked modules differ"):
            self.read()

    def test_duplicate_main_role_is_rejected(self):
        self.roles["modules"].append(copy.deepcopy(self.roles["modules"][0]))
        with self.assertRaisesRegex(ValueError, "main roles and locked modules differ"):
            self.read()

    def test_local_source_hash_is_checked_in_separate_group(self):
        self.row["source_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "local numeric source or entry profile differs"):
            self.read()

    def test_local_entry_profile_is_checked_in_separate_group(self):
        self.row["entry_profile"] = "u64-pair-to-u64-v1"
        with self.assertRaisesRegex(ValueError, "local numeric source or entry profile differs"):
            self.read()


if __name__ == "__main__":
    unittest.main()
