from __future__ import annotations

import importlib.util
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest import mock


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


    def make_typed_pair_fixture(self) -> Path:
        root = self.make_fixture(method_pattern=True)
        owner = root / "codex-rs/owner/src/lib.rs"
        owner.write_text(
            "pub struct Gate; impl Gate { "
            "pub fn enter(&self) {} pub fn enter_next(&self) {} }\n",
            encoding="utf-8",
        )
        (root / "codex-rs/caller/src/lib.rs").write_text(
            "fn use_gate(gate: &Gate) { gate.enter(); gate.enter_next(); }\n",
            encoding="utf-8",
        )
        manifest = root / "CALLERS.toml"
        text = "\n".join(
            line
            for line in manifest.read_text(encoding="utf-8").splitlines()
            if not line.strip().startswith("call_pattern =")
        )
        text = text.replace(
            'required_boundary_ids = ["gate"]',
            'required_boundary_ids = ["gate", "gate_next"]',
        ).replace(
            'symbol = "Gate::enter"',
            'symbol = "Gate::enter"\nreceiver_type = "Gate"',
        )
        manifest.write_text(
            text
            + '\n[[boundary]]\nid = "gate_next"\nsymbol = "Gate::enter_next"\n'
            + 'receiver_type = "Gate"\n'
            + 'definition_path = "codex-rs/owner/src/lib.rs"\n'
            + 'definition_markers = ["pub struct Gate", "pub fn enter_next"]\n'
            + 'product_callers = ["codex-rs/caller/src/lib.rs"]\n'
            + 'caller_markers = ["gate.enter_next"]\n',
            encoding="utf-8",
        )
        return root

    def test_typed_index_is_reused_even_when_empty_and_stays_read_only(self) -> None:
        for use_field in (False, True):
            with self.subTest(use_field=use_field):
                root = self.make_typed_pair_fixture()
                if use_field:
                    (root / "codex-rs/caller/src/lib.rs").write_text(
                        "struct Holder { gate: Gate }\n"
                        "impl Holder { fn use_gate(&self) { "
                        "self.gate.enter(); self.gate.enter_next(); } }\n",
                        encoding="utf-8",
                    )
                original = MODULE.authority_fields
                recorded = []

                def build(source_index, target):
                    fields = original(source_index, target)
                    recorded.append((fields, dict(fields), fields.aliases))
                    return fields

                with mock.patch.object(MODULE, "authority_fields", side_effect=build) as index:
                    receipt = MODULE.verify(root)
                self.assertEqual(index.call_count, 1)
                self.assertEqual(len(receipt["boundaries"]), 2)
                for row in receipt["boundaries"]:
                    self.assertEqual(
                        row["productCallers"], ["codex-rs/caller/src/lib.rs"]
                    )
                fields, snapshot, aliases = recorded[0]
                self.assertEqual(bool(fields), use_field)
                self.assertEqual(dict(fields), snapshot)
                self.assertEqual(fields.aliases, aliases)

    def test_typed_index_keys_distinct_receiver_types_separately(self) -> None:
        root = self.make_typed_pair_fixture()
        (root / "codex-rs/owner/src/lib.rs").write_text(
            "pub struct Gate; impl Gate { pub fn enter(&self) {} }\n"
            "pub struct OtherGate; impl OtherGate { pub fn enter_next(&self) {} }\n",
            encoding="utf-8",
        )
        (root / "codex-rs/caller/src/lib.rs").write_text(
            "fn use_gate(gate: &Gate, other: &OtherGate) { "
            "gate.enter(); other.enter_next(); }\n",
            encoding="utf-8",
        )
        manifest = root / "CALLERS.toml"
        text = manifest.read_text(encoding="utf-8")
        first, second = text.split('[[boundary]]\nid = "gate_next"', 1)
        second = second.replace("Gate::enter_next", "OtherGate::enter_next")
        second = second.replace('receiver_type = "Gate"', 'receiver_type = "OtherGate"')
        second = second.replace('"pub struct Gate"', '"pub struct OtherGate"')
        second = second.replace("gate.enter_next", "other.enter_next")
        manifest.write_text(
            first + '[[boundary]]\nid = "gate_next"' + second, encoding="utf-8"
        )
        with mock.patch.object(
            MODULE, "authority_fields", wraps=MODULE.authority_fields
        ) as index:
            receipt = MODULE.verify(root)
        self.assertEqual(
            [call.args[1] for call in index.call_args_list], ["Gate", "OtherGate"]
        )
        self.assertEqual(len(receipt["boundaries"]), 2)

    def test_next_verify_rebuilds_fields_and_rejects_new_split_field_caller(self) -> None:
        root = self.make_typed_pair_fixture()
        with mock.patch.object(
            MODULE, "authority_fields", wraps=MODULE.authority_fields
        ) as index:
            MODULE.verify(root)
            extra = root / "codex-rs/extra/src"
            extra.mkdir(parents=True)
            (extra / "lib.rs").write_text(
                "struct Wrapper { private_gate: Gate }\n", encoding="utf-8"
            )
            (extra / "child.rs").write_text(
                "impl Wrapper { fn bypass(&self) { "
                "self.private_gate.enter_next(); } }\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(
                MODULE.VerificationFailure, "gate_next: caller set mismatch;.*unexpected"
            ):
                MODULE.verify(root)
        self.assertEqual(index.call_count, 2)

    def test_cached_fields_do_not_hide_later_unresolved_receiver(self) -> None:
        root = self.make_typed_pair_fixture()
        extra = root / "codex-rs/extra/src"
        extra.mkdir(parents=True)
        (extra / "lib.rs").write_text(
            "fn bypass(gate: &Gate) { let mystery = unknown(); "
            "mystery.enter_next(); }\n",
            encoding="utf-8",
        )
        with mock.patch.object(
            MODULE, "authority_fields", wraps=MODULE.authority_fields
        ) as index:
            with self.assertRaisesRegex(
                MODULE.VerificationFailure, "gate_next: .*unresolved possible Gate"
            ):
                MODULE.verify(root)
        self.assertEqual(index.call_count, 1)

    def test_index_failure_keeps_first_boundary_and_is_not_reused(self) -> None:
        root = self.make_typed_pair_fixture()
        extra = root / "codex-rs/extra/src"
        extra.mkdir(parents=True)
        (extra / "lib.rs").write_text(
            "struct Broken { gate: Gate\n", encoding="utf-8"
        )
        with mock.patch.object(
            MODULE, "authority_fields", wraps=MODULE.authority_fields
        ) as index:
            for _ in range(2):
                with self.assertRaisesRegex(
                    MODULE.VerificationFailure, "^gate: unbalanced Rust authority context$"
                ):
                    MODULE.verify(root)
        self.assertEqual(index.call_count, 2)

    def test_definition_failure_still_precedes_first_index_build(self) -> None:
        root = self.make_typed_pair_fixture()
        owner = root / "codex-rs/owner/src/lib.rs"
        owner.write_text(
            owner.read_text(encoding="utf-8").replace("pub fn enter", "fn enter"),
            encoding="utf-8",
        )
        with mock.patch.object(
            MODULE, "authority_fields", wraps=MODULE.authority_fields
        ) as index:
            with self.assertRaisesRegex(
                MODULE.VerificationFailure, "^gate: missing definition marker"
            ):
                MODULE.verify(root)
        self.assertEqual(index.call_count, 0)


    def test_literal_prefilter_keeps_word_boundaries(self) -> None:
        fields = MODULE.authority_fields({}, "Gate")
        for near_name in (
            "Gatehouse", "OuterGate", "_Gate", "Gate_", "éGate", "Gateé", "gate"
        ):
            with self.subTest(near_name=near_name):
                code = f"fn use_gate(item: &{near_name}) {{ item.enter(); }}"
                self.assertFalse(
                    MODULE.has_authority_call(code, "Gate", "enter", fields)
                )
        self.assertTrue(
            MODULE.has_authority_call(
                "fn use_gate(item: &Gate) { item.enter(); }",
                "Gate", "enter", fields,
            )
        )

    def test_literal_prefilter_keeps_unicode_alias_normalization(self) -> None:
        declaration = "pub struct Gate; pub type Clé = Gate;"
        code = "fn use_gate(item: &Clé) { item.enter(); }"
        fields = MODULE.authority_fields(
            {"definition.rs": declaration, "caller.rs": code}, "Gate"
        )
        self.assertEqual(fields.aliases, frozenset({"Clé"}))
        self.assertNotIn("Gate", code)
        self.assertTrue(
            MODULE.has_authority_call(code, "Gate", "enter", fields)
        )
        self.assertFalse(
            MODULE.has_authority_call(
                "fn unrelated(item: &CléSuffix) { item.enter(); }",
                "Gate", "enter", fields,
            )
        )

    def test_literal_prefilter_keeps_indexed_owner_resolution(self) -> None:
        fields = MODULE.authority_fields(
            {"definition.rs": "pub struct Envelope { permit: Gate, }"}, "Gate"
        )
        code = "fn use_gate(holder: &Envelope) { holder.permit.enter(); }"
        before_fields = dict(fields)
        self.assertEqual(fields[("Envelope", "permit")], "Gate")
        self.assertNotIn("Gate", code)
        self.assertTrue(
            MODULE.has_authority_call(code, "Gate", "enter", fields)
        )
        self.assertFalse(
            MODULE.has_authority_call(
                "fn unrelated(holder: &Envelopes) { holder.permit.enter(); }",
                "Gate", "enter", fields,
            )
        )
        self.assertEqual(dict(fields), before_fields)

    def test_literal_prefilter_keeps_unknown_receiver_error(self) -> None:
        fields = MODULE.authority_fields(
            {"definition.rs": "pub struct Envelope { permit: Gate, }"}, "Gate"
        )
        for code in (
            "fn use_gate(known: &Gate) { unknown.enter(); }",
            "fn use_gate(holder: &Envelope) { unknown.enter(); }",
        ):
            with self.subTest(code=code):
                with self.assertRaisesRegex(
                    MODULE.UnresolvedTypedReceiver,
                    "^unresolved possible Gate::enter receiver$",
                ):
                    MODULE.has_authority_call(code, "Gate", "enter", fields)

    def test_literal_prefilter_skips_only_absent_name_regex(self) -> None:
        fields = MODULE.authority_fields({}, "Gate")
        with mock.patch(
            "hepta_typed_callers.re.search", wraps=MODULE.re.search
        ) as search:
            self.assertFalse(
                MODULE.has_authority_call(
                    "fn unrelated(value: u32) { consume(value); }",
                    "Gate", "enter", fields,
                )
            )
        search.assert_not_called()
        code = "fn unrelated(item: &Gatehouse) { item.enter(); }"
        with mock.patch(
            "hepta_typed_callers.re.search", wraps=MODULE.re.search
        ) as search:
            self.assertFalse(
                MODULE.has_authority_call(code, "Gate", "enter", fields)
            )
        search.assert_called_once_with(r"\bGate\b", code)


if __name__ == "__main__":
    unittest.main()
