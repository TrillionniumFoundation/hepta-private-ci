"""Fixed-profile boundary tests; no native Windows or permission qualification."""
import copy
from pathlib import Path
import tomllib
import unittest

from experiments.multimodal_output_portfolio.closure_20261028 import ops_windows_acl_probe as probe

ROOT = Path(__file__).resolve().parents[3]


class FixedProfileTests(unittest.TestCase):
    def inputs(self):
        return {path: (ROOT / path).read_bytes() for path in probe.source_paths(ROOT)}

    def test_current_profile_uses_all_32_packages_and_cargo_observed_lock(self):
        blobs = self.inputs()
        packages = probe.packaging.dependency_closure(blobs["codex-rs/Cargo.lock"])
        self.assertEqual(len(probe.packaging.PACKAGE_DIRS), 32)
        locked = probe.packaging.isolated_lock(packages, blobs)
        self.assertEqual(locked, blobs[probe.packaging.LOCK_PROFILE_PATH])
        parsed = tomllib.loads(locked.decode())
        self.assertEqual(len(parsed["package"]), 703)
        self.assertEqual({p["name"] for p in parsed["package"] if "source" not in p},
                         set(probe.packaging.PACKAGE_DIRS))

    def test_source30_profile_remains_distinct_and_rejects_current_inputs(self):
        blobs = self.inputs()
        source = probe.packaging.source16d_v1
        self.assertEqual(len(source.PACKAGE_DIRS), 30)
        self.assertEqual(source.LOCK_PROFILE_INPUT_SHA256,
                         "1538088f5066f174840141b149ff4dc0695a76f921e20bc2f6f474a5bcfdd5dc")
        self.assertEqual(source.LOCK_PROFILE_OUTPUT_SHA256,
                         "c8b24275137bcc059625d8925b7f25102990802dbc566a635dd62e2d350c5736")
        self.assertIsNot(source.PACKAGE_DIRS, probe.packaging.PACKAGE_DIRS)
        packages = probe.packaging.dependency_closure(blobs["codex-rs/Cargo.lock"])
        with self.assertRaisesRegex(ValueError, "unreviewed isolated lock profile inputs"):
            source.isolated_lock(packages, blobs)
        with self.assertRaisesRegex(ValueError, "unreviewed local package"):
            source.dependency_closure(blobs["codex-rs/Cargo.lock"])

    def test_current_profile_rejects_changed_selected_records(self):
        blobs = self.inputs()
        packages = copy.deepcopy(probe.packaging.dependency_closure(blobs["codex-rs/Cargo.lock"]))
        packages[0]["version"] += "-unreviewed"
        with self.assertRaisesRegex(ValueError, "production lock records differ"):
            probe.packaging.isolated_lock(packages, blobs)

    def test_current_profile_rejects_modified_observed_lock(self):
        blobs = self.inputs()
        packages = probe.packaging.dependency_closure(blobs["codex-rs/Cargo.lock"])
        changed = {**blobs, probe.packaging.LOCK_PROFILE_PATH: blobs[probe.packaging.LOCK_PROFILE_PATH] + b"\n"}
        with self.assertRaisesRegex(ValueError, "differs from Cargo's reviewed standard output"):
            probe.packaging.isolated_lock(packages, changed)


if __name__ == "__main__":
    unittest.main()
