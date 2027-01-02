"""Keep legacy owner entry points closed after withdrawal-aware opening."""

import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "learning_owner_caller_verifier", ROOT / "scripts/verify_hepta_callers.py"
)
assert SPEC is not None and SPEC.loader is not None
VERIFIER = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = VERIFIER
SPEC.loader.exec_module(VERIFIER)


class LearningOwnerCallerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = VERIFIER._load_manifest(ROOT / "CALLERS.toml")
        identifiers = {
            "learning_artifact_owner_bootstrap",
            "learning_artifact_owner_restart",
            "learning_artifact_owner_withdrawal_open",
        }
        cls.boundaries = {
            row.identifier: row
            for row in VERIFIER._boundary_rows(cls.manifest)
            if row.identifier in identifiers
        }
        if set(cls.boundaries) != identifiers:
            raise AssertionError("all three owner entry points must remain registered")
        paths = {row.definition_path for row in cls.boundaries.values()}
        paths.update(
            path for row in cls.boundaries.values() for path in row.product_callers
        )
        cls.source = {
            path: VERIFIER._strip_cfg_test_items(
                VERIFIER._strip_rust_non_code((ROOT / path).read_text(encoding="utf-8"))
            )
            for path in paths
        }
        cls.ignored = VERIFIER._string_tuple(cls.manifest, "ignored_path_fragments")

    def test_current_owner_entry_points_match_their_registered_callers(self):
        for boundary in self.boundaries.values():
            with self.subTest(boundary=boundary.identifier):
                VERIFIER._verify_boundary(ROOT, boundary, self.source, self.ignored)

    def test_legacy_entry_points_reject_new_product_use(self):
        for identifier in (
            "learning_artifact_owner_bootstrap",
            "learning_artifact_owner_restart",
        ):
            with self.subTest(boundary=identifier):
                boundary = self.boundaries[identifier]
                source = dict(self.source)
                source["codex-rs/unregistered/src/lib.rs"] = (
                    f"fn open_owner() {{ {boundary.symbol}(); }}"
                )
                with self.assertRaisesRegex(VERIFIER.VerificationFailure, "unexpected"):
                    VERIFIER._verify_boundary(ROOT, boundary, source, self.ignored)

    def test_withdrawal_entry_rejects_an_extra_product_caller(self):
        boundary = self.boundaries["learning_artifact_owner_withdrawal_open"]
        source = dict(self.source)
        source["codex-rs/unregistered/src/lib.rs"] = (
            f"fn open_owner() {{ {boundary.symbol}(); }}"
        )
        with self.assertRaisesRegex(VERIFIER.VerificationFailure, "unexpected"):
            VERIFIER._verify_boundary(ROOT, boundary, source, self.ignored)

    def test_lost_service_call_cannot_be_replaced_by_a_comment(self):
        boundary = self.boundaries["learning_artifact_owner_withdrawal_open"]
        source = dict(self.source)
        source["codex-rs/hepta-learning-artifacts/src/owner_service.rs"] = (
            VERIFIER._strip_rust_non_code(f"// {boundary.symbol}();\n")
        )
        with self.assertRaisesRegex(VERIFIER.VerificationFailure, "missing"):
            VERIFIER._verify_boundary(ROOT, boundary, source, self.ignored)

    def test_service_protection_keeps_head_and_withdrawal_bindings(self):
        relative = "codex-rs/hepta-learning-artifacts/src/owner_service.rs"
        row = next(
            entry for entry in self.manifest["protected_file"]
            if entry["path"] == relative
        )
        manifest = {"protected_file": [row]}
        VERIFIER._verify_protected_files(ROOT, manifest)
        original = (ROOT / relative).read_text(encoding="utf-8")
        for marker in (
            "config.required_current_head.clone()",
            "&config.withdrawal_registry",
        ):
            with self.subTest(binding=marker), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                target = root / relative
                target.parent.mkdir(parents=True)
                target.write_text(original.replace(marker, "missing_binding"), encoding="utf-8")
                with self.assertRaisesRegex(VERIFIER.VerificationFailure, "required marker missing"):
                    VERIFIER._verify_protected_files(root, manifest)


if __name__ == "__main__":
    unittest.main()
