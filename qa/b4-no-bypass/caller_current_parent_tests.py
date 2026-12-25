from __future__ import annotations

import importlib.util
from dataclasses import replace
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "verify_hepta_callers", ROOT / "scripts/verify_hepta_callers.py"
)
assert SPEC is not None and SPEC.loader is not None
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)


class CallerProofTests(unittest.TestCase):
    def make_fixture(self, *, method_pattern: bool = False) -> Path:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        (root / "codex-rs/owner/src").mkdir(parents=True)
        (root / "codex-rs/caller/src").mkdir(parents=True)
        (root / "codex-rs/owner/src/lib.rs").write_text(
            "pub struct Gate; impl Gate { pub fn enter(&self) {} }\n", encoding="utf-8"
        )
        caller = "fn use_gate(gate: &Gate) { gate.enter(); }\n" if method_pattern else "fn use_gate() { Gate::enter(); }\n"
        (root / "codex-rs/caller/src/lib.rs").write_text(caller, encoding="utf-8")
        pattern = 'call_pattern = "gate\\\\s*\\\\.\\\\s*enter\\\\s*\\\\("\n' if method_pattern else ""
        caller_marker = "gate.enter" if method_pattern else "Gate::enter"
        (root / "CALLERS.toml").write_text(
            textwrap.dedent(
                f"""
                schema_version = 2
                plan_id = "HEPTA-GLOBAL-MODULAR-DEVELOPMENT-PLAN"
                source_roots = ["codex-rs"]
                ignored_path_fragments = ["/tests/", "/examples/", "_tests.rs"]
                [privileged_inventory]
                required_boundary_ids = ["gate"]
                [[boundary]]
                id = "gate"
                symbol = "Gate::enter"
                {pattern}definition_path = "codex-rs/owner/src/lib.rs"
                definition_markers = ["pub struct Gate", "pub fn enter"]
                product_callers = ["codex-rs/caller/src/lib.rs"]
                caller_markers = ["{caller_marker}"]
                [[protected_file]]
                path = "codex-rs/caller/src/lib.rs"
                required = ["{caller_marker}"]
                forbidden = ["Gate::bypass"]
                [authority]
                runtime_authority = false
                """
            ).strip()
            + "\n",
            encoding="utf-8",
        )
        return root

    def make_provider_recovery_fixture(self):
        data = MODULE._load_manifest(ROOT / "CALLERS.toml")
        identifiers = {
            "automation_taskflow_provider_effect_bridge",
            "automation_provider_recovery_key",
        }
        boundaries = tuple(
            boundary
            for boundary in MODULE._boundary_rows(data)
            if boundary.identifier in identifiers
        )
        self.assertEqual(
            {boundary.identifier for boundary in boundaries}, identifiers
        )
        # This original fixture qualifies the unchanged Current caller domain.
        # The separately registered Source facade has its own full live test below.
        source_facade = "codex-rs/hepta-automation/src/authorized_effect_source16d.rs"
        boundaries = tuple(
            replace(
                boundary,
                product_callers=tuple(path for path in boundary.product_callers if path != source_facade),
                caller_requirements=tuple(item for item in boundary.caller_requirements if item[0] != source_facade),
                caller_successors=tuple(item for item in boundary.caller_successors if item[0] != source_facade),
            )
            if boundary.identifier == "automation_provider_recovery_key" else boundary
            for boundary in boundaries
        )
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name).resolve()
        paths = {
            path
            for boundary in boundaries
            for path in (boundary.definition_path, *boundary.product_callers)
        }
        for relative in paths:
            destination = root / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text(
                (ROOT / relative).read_text(encoding="utf-8"), encoding="utf-8"
            )
        return root, boundaries, tuple(data["ignored_path_fragments"])

    def verify_provider_recovery_fixture(self, root, boundaries, ignored):
        source_index = {
            path.relative_to(root).as_posix(): MODULE._strip_cfg_test_items(
                MODULE._strip_rust_non_code(path.read_text(encoding="utf-8"))
            )
            for path in MODULE._source_files(root, ("codex-rs",))
        }
        return [
            MODULE._verify_boundary(root, boundary, source_index, ignored)
            for boundary in boundaries
        ]

    def test_provider_recovery_actual_helper_chain_passes(self) -> None:
        root, boundaries, ignored = self.make_provider_recovery_fixture()
        receipts = self.verify_provider_recovery_fixture(root, boundaries, ignored)
        self.assertEqual(len(receipts), 2)
        for receipt in receipts:
            self.assertEqual(
                receipt["productCallers"],
                ["codex-rs/hepta-automation/src/action_skill_driver.rs"],
            )

    def test_provider_recovery_comment_cannot_replace_call(self) -> None:
        root, boundaries, ignored = self.make_provider_recovery_fixture()
        caller = root / "codex-rs/hepta-automation/src/action_skill_driver.rs"
        code = caller.read_text(encoding="utf-8")
        invocation = (
            "let key = provider_recovery_key(pending)"
            ".map_err(|_| ActionSkillError::Invocation)?;"
        )
        self.assertEqual(code.count(invocation), 1)
        caller.write_text(code.replace(invocation, "// " + invocation), encoding="utf-8")
        with self.assertRaisesRegex(
            MODULE.VerificationFailure,
            "automation_provider_recovery_key: caller set mismatch; missing=",
        ):
            self.verify_provider_recovery_fixture(root, boundaries, ignored)

    def test_provider_recovery_canonical_branches_are_required(self) -> None:
        mutations = {
            "v2": (
                "let current = ProviderEffectKey::for_taskflow_step(",
                "let current = ProviderEffectKey::for_logical_effect(",
            ),
            "v1": (
                "let legacy = ProviderEffectKey::for_logical_effect(",
                "let legacy = ProviderEffectKey::for_taskflow_step(",
            ),
            "persisted": (
                "Some(durable) if durable == &current || durable == &legacy => Ok(durable.clone()),",
                "Some(durable) if durable == &current || durable == &legacy => Ok(current),",
            ),
            "foreign": (
                "Some(_) => Err(AuthorizedEffectError::BindingMismatch),",
                "Some(_) => Ok(current),",
            ),
            "keyless": ("None => Ok(legacy),", "None => Ok(current),"),
        }
        for branch, (before, after) in mutations.items():
            with self.subTest(branch=branch):
                root, boundaries, ignored = self.make_provider_recovery_fixture()
                definition = root / "codex-rs/hepta-automation/src/authorized_effect.rs"
                code = definition.read_text(encoding="utf-8")
                self.assertEqual(code.count(before), 1)
                definition.write_text(code.replace(before, after), encoding="utf-8")
                with self.assertRaisesRegex(
                    MODULE.VerificationFailure,
                    "automation_provider_recovery_key: missing definition marker",
                ):
                    self.verify_provider_recovery_fixture(root, boundaries, ignored)

    def test_provider_recovery_unregistered_caller_is_rejected(self) -> None:
        root, boundaries, ignored = self.make_provider_recovery_fixture()
        extra = root / "codex-rs/extra/src/lib.rs"
        extra.parent.mkdir(parents=True)
        extra.write_text(
            "fn bypass(pending: &AuthorizedEffectPending) { provider_recovery_key(pending); }\n",
            encoding="utf-8",
        )
        with self.assertRaisesRegex(
            MODULE.VerificationFailure,
            "automation_provider_recovery_key: caller set mismatch; .*unexpected=",
        ):
            self.verify_provider_recovery_fixture(root, boundaries, ignored)

    def test_exact_caller_set_passes(self) -> None:
        root = self.make_fixture()
        receipt = MODULE.verify(root, root / "CALLERS.toml")
        self.assertEqual(receipt["status"], "PASS_HEPTA_CALLER_CLOSED_SET")

    def test_method_call_pattern_passes(self) -> None:
        root = self.make_fixture(method_pattern=True)
        receipt = MODULE.verify(root, root / "CALLERS.toml")
        self.assertEqual(receipt["boundaries"][0]["productCallers"], ["codex-rs/caller/src/lib.rs"])

    def test_typed_receiver_rejects_arbitrary_unregistered_parameter(self) -> None:
        root = self.make_fixture(method_pattern=True)
        manifest = root / "CALLERS.toml"
        text = manifest.read_text()
        text = "\n".join(line for line in text.splitlines() if not line.startswith("call_pattern ="))
        manifest.write_text(text.replace('symbol = "Gate::enter"', 'symbol = "Gate::enter"\nreceiver_type = "Gate"') + "\n")
        extra = root / "codex-rs/extra/src"
        extra.mkdir(parents=True)
        (extra / "lib.rs").write_text("fn bypass(completely_different: &Gate) { completely_different.enter(); }\n")
        with self.assertRaisesRegex(MODULE.VerificationFailure, "unexpected"):
            MODULE.verify(root, manifest)

    def test_typed_receiver_rejects_arbitrary_field_alias_in_split_impl(self) -> None:
        root = self.make_fixture(method_pattern=True)
        manifest = root / "CALLERS.toml"
        text = "\n".join(line for line in manifest.read_text().splitlines() if not line.startswith("call_pattern ="))
        manifest.write_text(text.replace('symbol = "Gate::enter"', 'symbol = "Gate::enter"\nreceiver_type = "Gate"') + "\n")
        extra = root / "codex-rs/extra/src"
        extra.mkdir(parents=True)
        (extra / "lib.rs").write_text("struct Owner { anything: Gate }\n")
        (extra / "child.rs").write_text("impl Owner { fn bypass(&self) { self.anything.enter(); } }\n")
        with self.assertRaisesRegex(MODULE.VerificationFailure, "unexpected"):
            MODULE.verify(root, manifest)

    def test_typed_related_method_cannot_bypass_closed_set(self) -> None:
        root = self.make_fixture(method_pattern=True)
        manifest = root / "CALLERS.toml"
        text = "\n".join(line for line in manifest.read_text().splitlines() if not line.startswith("call_pattern ="))
        manifest.write_text(text.replace('symbol = "Gate::enter"', 'symbol = "Gate::enter"\nreceiver_type = "Gate"\nreceiver_methods = ["enter", "enter_next"]') + "\n")
        extra = root / "codex-rs/extra/src"
        extra.mkdir(parents=True)
        (extra / "lib.rs").write_text("fn bypass(unexpected: &Gate) { unexpected.enter_next(); }\n")
        with self.assertRaisesRegex(MODULE.VerificationFailure, "unexpected"):
            MODULE.verify(root, manifest)

    def test_cfg_test_callsite_does_not_manufacture_product_caller(self) -> None:
        root = self.make_fixture()
        extra = root / "codex-rs/extra/src"
        extra.mkdir(parents=True)
        (extra / "lib.rs").write_text(
            "#[cfg(all(test, unix))]\nmod tests { fn only_test() { Gate::enter(); } }\n",
            encoding="utf-8",
        )
        receipt = MODULE.verify(root, root / "CALLERS.toml")
        self.assertEqual(receipt["boundaries"][0]["productCallers"], ["codex-rs/caller/src/lib.rs"])


    def test_file_cfg_test_helper_does_not_grant_a_product_callsite(self) -> None:
        root = self.make_fixture()
        extra = root / "codex-rs/extra/src"
        extra.mkdir(parents=True)
        (extra / "fixture_owner.rs").write_text(
            "#![allow(dead_code)]\n#![cfg(all(test, unix))]\n"
            "fn fixture() { Gate::enter(); }\n",
            encoding="utf-8",
        )
        receipt = MODULE.verify(root, root / "CALLERS.toml")
        self.assertEqual(
            receipt["boundaries"][0]["productCallers"],
            ["codex-rs/caller/src/lib.rs"],
        )

    def test_file_cfg_production_alternative_still_requires_registration(self) -> None:
        root = self.make_fixture()
        extra = root / "codex-rs/extra/src"
        extra.mkdir(parents=True)
        (extra / "fixture_owner.rs").write_text(
            "#![cfg(any(test, unix))]\nfn bypass() { Gate::enter(); }\n",
            encoding="utf-8",
        )
        with self.assertRaisesRegex(MODULE.VerificationFailure, "unexpected"):
            MODULE.verify(root, root / "CALLERS.toml")

    def test_file_cfg_test_cannot_satisfy_the_declared_product_caller(self) -> None:
        root = self.make_fixture()
        caller = root / "codex-rs/caller/src/lib.rs"
        caller.write_text("#![cfg(test)]\n" + caller.read_text(), encoding="utf-8")
        with self.assertRaisesRegex(MODULE.VerificationFailure, "missing"):
            MODULE.verify(root, root / "CALLERS.toml")

    def test_cfg_test_fields_preserve_the_production_suffix(self) -> None:
        root = self.make_fixture()
        extra = root / "codex-rs/extra/src"
        extra.mkdir(parents=True)
        (extra / "lib.rs").write_text(
            "struct Store { live: u8, #[cfg(test)] test_only: Pair<u8, u8>, }\n"
            "impl Store { fn open() -> Self { Self { live: 1, #[cfg(test)] test_only: Pair::new(1, 2), } } }\n"
            "fn bypass() { Gate::enter(); }\n",
            encoding="utf-8",
        )
        with self.assertRaisesRegex(MODULE.VerificationFailure, "unexpected"):
            MODULE.verify(root, root / "CALLERS.toml")
        stripped = MODULE._strip_cfg_test_items((extra / "lib.rs").read_text())
        self.assertEqual(stripped.count("{"), stripped.count("}"))
        self.assertIn("fn bypass", stripped)
        self.assertNotIn("test_only", stripped)

    def test_last_cfg_test_field_does_not_remove_enclosing_brace(self) -> None:
        source = "struct Store { live: u8, #[cfg(test)] test_only: u8 } fn f() { Gate::enter(); }"
        stripped = MODULE._strip_cfg_test_items(source)
        self.assertEqual(stripped.count("{"), stripped.count("}"))
        self.assertIn("Gate::enter", stripped)

    def test_cfg_production_alternatives_remain_visible(self) -> None:
        for condition in ("not(test)", "any(test, unix)", "all(not(test), unix)"):
            with self.subTest(condition=condition):
                source = f"#[cfg({condition})] fn bypass() {{ Gate::enter(); }}"
                self.assertIn("Gate::enter", MODULE._strip_cfg_test_items(source))
        self.assertNotIn("Gate::enter", MODULE._strip_cfg_test_items(
            "#[cfg(all(test, unix))] fn only_test() { Gate::enter(); }"
        ))

    def test_inventory_omission_fails(self) -> None:
        root = self.make_fixture()
        manifest = root / "CALLERS.toml"
        manifest.write_text(
            manifest.read_text(encoding="utf-8").replace(
                'required_boundary_ids = ["gate"]',
                'required_boundary_ids = ["gate", "missing_privileged_boundary"]',
            ),
            encoding="utf-8",
        )
        with self.assertRaises(MODULE.VerificationFailure):
            MODULE.verify(root, manifest)

    def test_unexpected_product_caller_fails(self) -> None:
        root = self.make_fixture()
        extra = root / "codex-rs/extra/src"
        extra.mkdir(parents=True)
        (extra / "lib.rs").write_text("fn bypass() { Gate::enter(); }\n", encoding="utf-8")
        with self.assertRaises(MODULE.VerificationFailure):
            MODULE.verify(root, root / "CALLERS.toml")

    def test_comment_and_string_do_not_manufacture_callers(self) -> None:
        root = self.make_fixture()
        extra = root / "codex-rs/extra/src"
        extra.mkdir(parents=True)
        (extra / "lib.rs").write_text(
            '// Gate::enter()\nconst TEXT: &str = "Gate::enter()";\n', encoding="utf-8"
        )
        receipt = MODULE.verify(root, root / "CALLERS.toml")
        self.assertEqual(receipt["boundaries"][0]["productCallers"], ["codex-rs/caller/src/lib.rs"])

    def test_positive_authority_fails(self) -> None:
        root = self.make_fixture()
        manifest = root / "CALLERS.toml"
        manifest.write_text(
            manifest.read_text(encoding="utf-8").replace(
                "runtime_authority = false", "runtime_authority = true"
            ),
            encoding="utf-8",
        )
        with self.assertRaises(MODULE.VerificationFailure):
            MODULE.verify(root, manifest)


    def test_file_cfg_preserves_newlines_after_leading_comments(self) -> None:
        source = "// leading comment\n#![allow(dead_code)]\n#![cfg(test)]\nfn fixture() { Gate::enter(); }\n"
        stripped = MODULE._strip_cfg_test_items(MODULE._strip_rust_non_code(source))
        self.assertEqual(stripped.count("\n"), source.count("\n"))
        self.assertFalse(stripped.strip())

    def test_nested_inner_cfg_cannot_erase_a_product_suffix(self) -> None:
        source = "mod nested { #![cfg(test)] fn fixture() {} }\nfn product() { Gate::enter(); }\n"
        stripped = MODULE._strip_cfg_test_items(source)
        self.assertIn("fn product() { Gate::enter(); }", stripped)

    def test_unknown_file_cfg_conditions_remain_visible(self) -> None:
        for attribute in ("cfg(not(test))", "cfg(feature = \"enabled\")", "cfg_attr(test, cfg(unix))"):
            with self.subTest(attribute=attribute):
                source = f"#![{attribute}]\nfn product() {{ Gate::enter(); }}\n"
                stripped = MODULE._strip_cfg_test_items(MODULE._strip_rust_non_code(source))
                self.assertIn("Gate::enter", stripped)

    def test_unbalanced_file_cfg_is_rejected(self) -> None:
        with self.assertRaisesRegex(MODULE.VerificationFailure, "unbalanced Rust file attribute"):
            MODULE._strip_cfg_test_items("#![cfg(test)\nfn fixture() { Gate::enter(); }")




class ReviewedSourceProviderRecoveryTests(unittest.TestCase):
    def test_complete_source_facade_and_original_current_caller(self):
        data = MODULE._load_manifest(ROOT / "CALLERS.toml")
        boundary = next(row for row in MODULE._boundary_rows(data)
                        if row.identifier == "automation_provider_recovery_key")
        expected = [
            "codex-rs/hepta-automation/src/action_skill_driver.rs",
            "codex-rs/hepta-automation/src/authorized_effect_source16d.rs",
        ]
        self.assertEqual(sorted(boundary.product_callers), expected)
        ignored = tuple(data["ignored_path_fragments"])
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for relative in (boundary.definition_path, *boundary.product_callers):
                destination = root / relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes((ROOT / relative).read_bytes())
            def verify():
                source_index = {
                    item.relative_to(root).as_posix(): MODULE._strip_cfg_test_items(
                        MODULE._strip_rust_non_code(item.read_text()))
                    for item in MODULE._source_files(root, ("codex-rs",))
                }
                return MODULE._verify_boundary(root, boundary, source_index, ignored)
            self.assertEqual(verify()["productCallers"], expected)
            facade = root / expected[1]
            original = facade.read_text()
            invocation = "provider_recovery_key(&first.into())?"
            self.assertEqual(original.count(invocation), 1)
            facade.write_text(original.replace(invocation, "opaque_recovery_key(&first.into())?"))
            with self.assertRaisesRegex(MODULE.VerificationFailure, "caller set mismatch; missing="):
                verify()
            facade.write_text(original.replace("validate_wire(intent, wire_payload)?;", "opaque_wire_check(intent, wire_payload)?;"))
            with self.assertRaisesRegex(MODULE.VerificationFailure, "lacks guard marker|missing"):
                verify()

if __name__ == "__main__":
    unittest.main()
