"""Keep file-level Rust test cfg out of the privileged production caller set."""

import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest


SPEC = importlib.util.spec_from_file_location(
    "hepta_callers_inner_cfg_target",
    Path(__file__).with_name("verify_hepta_callers.py"),
)
CALLERS = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = CALLERS
SPEC.loader.exec_module(CALLERS)


class InnerCfgCallerTests(unittest.TestCase):
    def scan(self, source):
        return CALLERS._strip_cfg_test_items(CALLERS._strip_rust_non_code(source))

    def test_file_level_test_cfg_preserves_lines_and_removes_product_calls(self):
        source = "#![cfg(test)]\nfn fixture() { operations.attach(host); }\n"
        actual = self.scan(source)
        self.assertEqual(actual.strip(), "")
        self.assertEqual(len(actual), len(source))
        self.assertEqual(actual.count("\n"), source.count("\n"))

    def test_previous_inner_attributes_and_documentation_do_not_hide_test_cfg(self):
        source = (
            "//! qualification fixture\n"
            "#![allow(dead_code)]\n#![cfg(all(test, unix))]\n"
            "fn fixture() { operations.attach(host); }\n"
        )
        self.assertEqual(self.scan(source).strip(), "")

    def test_production_cfg_alternatives_keep_the_original_call(self):
        for expression in ("any(test, unix)", "not(test)", "unix"):
            with self.subTest(expression=expression):
                source = (
                    f"#![cfg({expression})]\nfn run() {{ operations.attach(host); }}"
                )
                self.assertIn("operations.attach(host)", self.scan(source))

    def test_later_inner_attribute_cannot_hide_an_earlier_production_item(self):
        source = "fn run() { operations.attach(host); }\n#![cfg(test)]\n"
        self.assertIn("operations.attach(host)", self.scan(source))

    def test_nested_inner_attribute_cannot_hide_an_outer_production_item(self):
        source = (
            "mod fixture { #![cfg(test)] fn test_only() {} }\n"
            "fn run() { operations.attach(host); }\n"
        )
        self.assertIn("operations.attach(host)", self.scan(source))

    def test_comments_and_strings_cannot_manufacture_file_level_cfg(self):
        source = (
            "// #![cfg(test)]\n"
            'const TEXT: &str = "#![cfg(test)]";\n'
            "fn run() { operations.attach(host); }\n"
        )
        self.assertIn("operations.attach(host)", self.scan(source))

    def test_unbalanced_leading_inner_attribute_is_rejected(self):
        with self.assertRaisesRegex(CALLERS.VerificationFailure, "inner attribute"):
            self.scan("#![cfg(test)\nfn fixture() { operations.attach(host); }")


class OwnerServiceCallerTests(unittest.TestCase):
    def setUp(self):
        self.source_root = Path(__file__).resolve().parents[1]
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        manifest = CALLERS._load_manifest(self.source_root / "CALLERS.toml")
        ids = {"learning_artifact_owner_bootstrap", "learning_artifact_owner_restart"}
        self.boundaries = [
            row for row in CALLERS._boundary_rows(manifest) if row.identifier in ids
        ]
        self.assertEqual(len(self.boundaries), 2)
        self.caller = "codex-rs/hepta-learning-artifacts/src/owner_service.rs"
        for path in {self.caller, *(row.definition_path for row in self.boundaries)}:
            destination = self.root / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes((self.source_root / path).read_bytes())
        self.service = (self.root / self.caller).read_text()

    def scan(self, text):
        return CALLERS._strip_cfg_test_items(CALLERS._strip_rust_non_code(text))

    def verify(self, boundary, source_index):
        return CALLERS._verify_boundary(self.root, boundary, source_index, ())

    def test_current_service_calls_preserve_both_declared_boundaries(self):
        for boundary in self.boundaries:
            with self.subTest(boundary=boundary.identifier):
                result = self.verify(boundary, {self.caller: self.scan(self.service)})
                self.assertEqual(result["productCallers"], [self.caller])
        self.assertEqual(self.service.count("config.required_current_head.clone()"), 2)

    def test_current_wrappers_and_original_entry_points_are_all_accounted_for(self):
        wrappers = (
            "open_with_withdrawal_registry",
            "open_with_complete_provenance_and_withdrawal_registry",
        )
        for boundary in self.boundaries:
            original = boundary.symbol.rsplit("::", 1)[1]
            for method in (original, *wrappers):
                code = f"fn run() {{ LearningArtifactOwnerHost::{method}(config); }}"
                with self.subTest(boundary=boundary.identifier, method=method):
                    result = self.verify(boundary, {self.caller: self.scan(code)})
                    self.assertEqual(result["productCallers"], [self.caller])

    def test_an_additional_product_caller_is_rejected_for_each_entry_point(self):
        for boundary in self.boundaries:
            for method in (
                boundary.symbol.rsplit("::", 1)[1],
                "open_with_withdrawal_registry",
                "open_with_complete_provenance_and_withdrawal_registry",
            ):
                index = {
                    self.caller: self.scan(self.service),
                    "codex-rs/unapproved.rs": self.scan(
                        f"fn run() {{ LearningArtifactOwnerHost::{method}(config); }}"
                    ),
                }
                with (
                    self.subTest(boundary=boundary.identifier, method=method),
                    self.assertRaisesRegex(CALLERS.VerificationFailure, "unexpected"),
                ):
                    self.verify(boundary, index)

    def test_comments_strings_and_unrelated_names_do_not_supply_a_caller(self):
        variants = (
            "fn run() {}",
            "// " + self.service.replace("\n", "\n// "),
            'const TEXT: &str = "LearningArtifactOwnerHost::open_with_withdrawal_registry(config)";',
            "fn run() { LearningArtifactOwnerHost::open_with_unreviewed_registry(config); }",
            "fn run() { LearningArtifactOwnerHost::open_with_withdrawal_registry_unchecked(config); }",
        )
        for boundary in self.boundaries:
            for source in variants:
                with (
                    self.subTest(boundary=boundary.identifier, source=source[:80]),
                    self.assertRaisesRegex(CALLERS.VerificationFailure, "missing"),
                ):
                    self.verify(boundary, {self.caller: self.scan(source)})

    def test_restart_must_retain_the_current_head_argument_marker(self):
        changed = self.service.replace("config.required_current_head.clone()", "None")
        self.assertNotEqual(changed, self.service)
        (self.root / self.caller).write_text(changed)
        restart = next(
            row
            for row in self.boundaries
            if row.identifier == "learning_artifact_owner_restart"
        )
        with self.assertRaisesRegex(CALLERS.VerificationFailure, "guard marker"):
            self.verify(restart, {self.caller: self.scan(changed)})


if __name__ == "__main__":
    unittest.main()
