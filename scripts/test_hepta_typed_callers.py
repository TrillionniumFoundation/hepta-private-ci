import unittest
from pathlib import Path

from hepta_typed_callers import (
    UnresolvedTypedReceiver,
    authority_fields,
    has_authority_call,
    nominal_authority_fields,
)


class TypedAuthorityCallTests(unittest.TestCase):
    def match(self, code, index=None):
        return has_authority_call(
            code, "Gate", "enter", authority_fields(index or {"source": code}, "Gate")
        )

    def test_arbitrary_parameter_and_borrowed_clone_alias(self):
        self.assertTrue(
            self.match(
                "fn f(unexpected: &Gate) { let renamed = unexpected.clone(); let borrowed = &renamed; borrowed.enter(); }"
            )
        )

    def test_arc_clone_preserves_the_original_authority_receiver(self):
        self.assertTrue(
            self.match(
                "fn f(original: &Arc<Gate>) { let renamed = Arc::clone(original); renamed.enter(); }"
            )
        )

    def test_unknown_shared_clone_cannot_hide_possible_authority(self):
        with self.assertRaises(UnresolvedTypedReceiver):
            self.match(
                "fn f(known: &Gate) { let opaque = Arc::clone(&unknown); opaque.enter(); }"
            )

    def test_shared_clone_of_explicit_other_type_is_not_authority(self):
        self.assertFalse(
            self.match(
                "fn f(known: &Gate, other: &Arc<Other>) { let alias = std::sync::Arc::clone(other); alias.enter(); }"
            )
        )

    def test_constructor_binding_never_depends_on_receiver_name(self):
        self.assertTrue(
            self.match("fn f() { let surprise = Gate::open(); surprise.enter(); }")
        )

    def test_field_owner_is_visible_across_split_impl_module(self):
        source = "struct Host { anything: Gate }"
        child = (
            "impl Host { fn f(&self) { let alias = &self.anything; alias.enter(); } }"
        )
        self.assertTrue(self.match(child, {"parent": source, "child": child}))

    def test_arbitrary_typed_variable_field_without_authority_import(self):
        source = "struct Holder { unexpected: Gate }"
        child = "fn f(arbitrary: &Holder) { arbitrary.unexpected.enter(); }"
        self.assertTrue(self.match(child, {"parent": source, "child": child}))

    def test_trait_impl_keeps_typed_authority_field(self):
        source = "struct Holder { arbitrary: Gate }"
        child = "impl OtherTrait for Holder { fn f(&self) { self.arbitrary.enter(); } }"
        self.assertTrue(self.match(child, {"parent": source, "child": child}))

    def test_local_type_import_alias_and_type_alias_remain_target(self):
        self.assertTrue(
            self.match(
                "use module::Gate as OtherName; fn f(named: &OtherName) { named.enter(); }"
            )
        )
        self.assertTrue(
            self.match("type Wrapper = Gate; fn f(named: &Wrapper) { named.enter(); }")
        )

    def test_type_alias_declared_in_another_module_remains_authority(self):
        parent = "pub type Renamed = Gate; pub type Chained = Renamed;"
        child = "use parent::Chained; fn f(any_name: &Chained) { any_name.enter(); }"
        self.assertTrue(self.match(child, {"parent": parent, "child": child}))

    def test_explicit_unrelated_type_does_not_manufacture_authority(self):
        self.assertFalse(
            self.match("fn f(known: &Gate, other: &Other) { other.enter(); }")
        )

    def test_opaque_possible_authority_receiver_refuses_closed(self):
        with self.assertRaises(UnresolvedTypedReceiver):
            self.match(
                "fn f(known: &Gate) { let opaque = opaque_factory(known); opaque.enter(); }"
            )

    def test_same_variable_name_in_other_function_does_not_hide_call(self):
        self.assertTrue(
            self.match(
                "fn f(same: &Other) { same.enter(); } fn g(same: &Gate) { same.enter(); }"
            )
        )


class ManagedCaptureCallTests(unittest.TestCase):
    def match(self, extra=""):
        from verify_hepta_callers import _strip_cfg_test_items, _strip_rust_non_code

        source = (
            Path(__file__).resolve().parents[1]
            / "codex-rs/windows-sandbox-rs/src/fresh_managed_base.rs"
        ).read_text(encoding="utf-8")
        code = _strip_cfg_test_items(_strip_rust_non_code(source + extra))
        # Deliberately model a global field owner whose name also occurs in
        # the capture's imports. Its method homonym must not grant authority.
        index = {
            "capture": code,
            "independent-owner": "struct Context { authority: FinalUseAuthority }",
        }
        return has_authority_call(
            code,
            "FinalUseAuthority",
            "claim",
            authority_fields(index, "FinalUseAuthority"),
        )

    def test_retained_capture_method_is_explicitly_unrelated(self):
        self.assertFalse(self.match())

    def test_real_authority_call_remains_visible_beside_capture(self):
        self.assertTrue(
            self.match(
                "fn actual(authority: &FinalUseAuthority) { authority.claim(input); }"
            )
        )

    def test_opaque_possible_authority_still_refuses_beside_capture(self):
        with self.assertRaisesRegex(
            UnresolvedTypedReceiver, "unresolved possible FinalUseAuthority::claim"
        ):
            self.match(
                "fn uncertain(authority: &FinalUseAuthority) { "
                "let opaque = opaque_factory(authority); opaque.claim(input); }"
            )


class NominalAuthorityCallTests(unittest.TestCase):
    def sources(self, caller):
        return {
            "src/lib.rs": (
                "mod native; mod profile; mod caller; "
                "pub use native::Gate; pub use profile::Gate as ProfiledGate;"
            ),
            "src/native.rs": "pub struct Gate;",
            "src/profile.rs": "pub struct Gate;",
            "src/caller.rs": caller,
        }

    def match(self, sources, path="src/caller.rs"):
        from verify_hepta_callers import _strip_cfg_test_items, _strip_rust_non_code

        index = {
            name: _strip_cfg_test_items(_strip_rust_non_code(code))
            for name, code in sources.items()
        }
        fields = nominal_authority_fields(
            index,
            sources,
            "Gate",
            crate_name="fixture",
            crate_root="src/lib.rs",
            definition_path="src/profile.rs",
        )
        return has_authority_call(
            index[path], "Gate", "enter", fields, source_path=path
        )

    def test_public_profile_alias_does_not_merge_native_homonym(self):
        self.assertTrue(
            self.match(
                self.sources(
                    "use crate::ProfiledGate; fn f(value: &ProfiledGate) { value.enter(); }"
                )
            )
        )
        self.assertFalse(
            self.match(
                self.sources(
                    "use crate::{Gate, ProfiledGate}; fn f(value: &Gate) { value.enter(); }"
                )
            )
        )

    def test_qualified_constructor_and_chained_alias_keep_the_same_definition(self):
        sources = self.sources(
            "use crate::Chained; fn f(value: &Chained) { value.enter(); }"
        )
        sources["src/lib.rs"] += (
            "pub type Renamed = ProfiledGate; pub type Chained = Renamed;"
        )
        self.assertTrue(self.match(sources))
        self.assertTrue(
            self.match(self.sources("fn f() { crate::profile::Gate::enter(); }"))
        )
        self.assertFalse(
            self.match(self.sources("fn f() { crate::native::Gate::enter(); }"))
        )

    def test_external_alias_and_grouped_import_use_the_exported_definition(self):
        sources = self.sources("")
        sources["consumer/src/lib.rs"] = (
            "use fixture::{Gate as Native, ProfiledGate as Chosen}; "
            "fn f(value: &Chosen) { value.enter(); }"
        )
        self.assertTrue(self.match(sources, "consumer/src/lib.rs"))
        sources["consumer/src/lib.rs"] = (
            "use fixture::{Gate as Native, ProfiledGate as Chosen}; "
            "fn f(value: &Native) { value.enter(); }"
        )
        # The foreign package's dependency alias has no Cargo binding here.
        # Even its apparent native import must remain possible authority.
        self.assertTrue(self.match(sources, "consumer/src/lib.rs"))

    def test_same_spelling_local_declaration_is_a_different_nominal_type(self):
        sources = self.sources("")
        sources["consumer/src/lib.rs"] = (
            "use fixture::ProfiledGate; struct Gate; "
            "fn f(value: &Gate) { value.enter(); }"
        )
        self.assertFalse(self.match(sources, "consumer/src/lib.rs"))

    def test_real_path_attribute_and_parent_glob_preserve_profile_identity(self):
        sources = self.sources("")
        sources["src/profile.rs"] += '#[path = "retained.rs"] mod retained;'
        sources["src/retained.rs"] = (
            "use super::*; fn f(value: &Gate) { value.enter(); }"
        )
        self.assertTrue(self.match(sources, "src/retained.rs"))

    def test_parent_typed_field_survives_a_split_impl(self):
        sources = self.sources("")
        sources["src/profile.rs"] += (
            'pub struct Holder { retained: Gate } #[path = "holder.rs"] mod holder;'
        )
        sources["src/holder.rs"] = (
            "use super::Holder; impl Holder { fn f(&self) { self.retained.enter(); } }"
        )
        self.assertTrue(self.match(sources, "src/holder.rs"))

    def test_unresolved_alias_is_still_possible_authority(self):
        self.assertTrue(
            self.match(
                self.sources(
                    "use unknown::ProfiledGate as Retained; "
                    "fn f(value: &Retained) { value.enter(); }"
                )
            )
        )

    def test_ambiguous_globs_refuse_instead_of_choosing_native(self):
        with self.assertRaises(UnresolvedTypedReceiver):
            self.match(
                self.sources(
                    "use crate::native::*; use crate::profile::*; "
                    "fn f(value: &Gate) { value.enter(); }"
                )
            )

    def test_local_alias_shadow_cannot_turn_a_profile_call_into_native(self):
        with self.assertRaises(UnresolvedTypedReceiver):
            self.match(
                self.sources(
                    "use crate::native::Gate; fn f() { "
                    "use crate::ProfiledGate as Gate; Gate::enter(); }"
                )
            )

    def test_local_glob_cannot_override_a_proved_native_import(self):
        with self.assertRaises(UnresolvedTypedReceiver):
            self.match(
                self.sources(
                    "use crate::native::Gate; fn f() { "
                    "use crate::profile::*; Gate::enter(); }"
                )
            )

    def test_opaque_profile_receiver_still_refuses_closed(self):
        with self.assertRaises(UnresolvedTypedReceiver):
            self.match(
                self.sources(
                    "use crate::ProfiledGate; fn f(known: &ProfiledGate) { "
                    "let opaque = opaque_factory(known); opaque.enter(); }"
                )
            )

    def test_generic_signature_arguments_do_not_shadow_the_imported_type(self):
        self.assertTrue(
            self.match(
                self.sources(
                    "use crate::ProfiledGate; "
                    "fn f<W: Bound>(value: &ProfiledGate) -> Result<(), W> { value.enter(); }"
                )
            )
        )

    def test_generic_parameter_shadowing_refuses_including_function_bounds(self):
        for declaration in ("Gate", "F: Fn() -> (), Gate"):
            with self.subTest(declaration=declaration):
                with self.assertRaises(UnresolvedTypedReceiver):
                    self.match(
                        self.sources(
                            "use crate::native::Gate; "
                            f"fn f<{declaration}>(value: &Gate) {{ value.enter(); }}"
                        )
                    )

    def test_unknown_glob_cannot_prove_a_native_only_binding(self):
        self.assertTrue(
            self.match(
                self.sources(
                    "use crate::native::*; use unknown::*; "
                    "fn f(value: &Gate) { value.enter(); }"
                )
            )
        )

    def test_conditional_declaration_keeps_the_other_configuration_possible(self):
        with self.assertRaises(UnresolvedTypedReceiver):
            self.match(
                self.sources(
                    "#[cfg(unix)] struct Gate; use crate::profile::*; "
                    "fn f(value: &Gate) { value.enter(); }"
                )
            )

    def test_sole_conditional_export_keeps_its_concrete_identity(self):
        sources = self.sources("use crate::Gate; fn f(value: &Gate) { value.enter(); }")
        sources["src/lib.rs"] = sources["src/lib.rs"].replace(
            "pub use native::Gate;", "#[cfg(unix)] pub use native::Gate;"
        )
        self.assertFalse(self.match(sources))

    def test_package_spelling_is_not_an_inferred_dependency_identity(self):
        self.assertTrue(
            self.match(
                self.sources(
                    "use fixture::Gate as Imported; "
                    "fn f(value: &Imported) { value.enter(); }"
                )
            )
        )

    def test_unexpanded_macro_export_cannot_disappear_from_a_glob(self):
        sources = self.sources(
            "use crate::native::*; use crate::generated::*; "
            "fn f(value: &Gate) { value.enter(); }"
        )
        sources["src/lib.rs"] += "mod generated;"
        sources["src/generated.rs"] = "make_profile_export!();"
        self.assertTrue(self.match(sources))

    def test_generic_struct_parameter_cannot_shadow_the_authority_identity(self):
        with self.assertRaises(UnresolvedTypedReceiver):
            self.match(
                self.sources(
                    "use crate::native::Gate; struct Holder<Gate> { retained: Gate }"
                )
            )

    def test_definition_must_be_registered_and_declare_the_selected_type(self):
        sources = self.sources("")
        sources["src/profile.rs"] = "pub struct Different;"
        with self.assertRaises(UnresolvedTypedReceiver):
            self.match(sources)

    def test_shared_platform_file_retains_nested_conditional_registrations(self):
        sources = self.sources(
            "use crate::ProfiledGate; fn f(value: &ProfiledGate) { value.enter(); }"
        )
        sources["src/lib.rs"] += (
            '#[cfg(unix)] #[path = "io.rs"] mod unix;'
            '#[cfg(windows)] #[path = "io.rs"] mod windows;'
        )
        sources["src/io.rs"] = (
            '#[cfg(unix)] #[path = "unix_pipes.rs"] mod pipes;'
            '#[cfg(windows)] #[path = "windows_pipes.rs"] mod pipes;'
        )
        sources["src/unix_pipes.rs"] = "pub struct Pipes;"
        sources["src/windows_pipes.rs"] = "pub struct Pipes;"
        self.assertTrue(self.match(sources))
        sources["src/caller.rs"] = (
            "use crate::Gate; fn f(value: &Gate) { value.enter(); }"
        )
        self.assertFalse(self.match(sources))

    def test_conditional_reexports_keep_origin_and_parent_scope(self):
        for exported, expected in (("profile", True), ("native", False)):
            with self.subTest(exported=exported):
                sources = self.sources(
                    "use crate::choice::nested::Gate; "
                    "fn f(value: &Gate) { value.enter(); }"
                )
                body = "mod nested { pub use super::super::" + exported + "::Gate; }"
                sources["src/lib.rs"] += (
                    "#[cfg(unix)] mod choice { " + body + " }"
                    "#[cfg(windows)] mod choice { " + body + " }"
                )
                self.assertIs(self.match(sources), expected)

    def test_conditional_module_distinct_origins_refuse_in_both_orders(self):
        for first, second in (("native", "profile"), ("profile", "native")):
            with self.subTest(first=first):
                sources = self.sources(
                    "use crate::choice::Gate; fn f(value: &Gate) { value.enter(); }"
                )
                sources["src/lib.rs"] += (
                    "#[cfg(unix)] mod choice { pub use super::" + first + "::Gate; }"
                    "#[cfg(windows)] mod choice { pub use super::"
                    + second
                    + "::Gate; }"
                )
                with self.assertRaisesRegex(
                    UnresolvedTypedReceiver, "ambiguous authority type import"
                ):
                    self.match(sources)

    def test_unresolved_conditional_branch_remains_possible_authority(self):
        for attribute in (
            '#[path = "absent.rs"]',
            '#[cfg_attr(windows, path = "absent.rs")]',
        ):
            for caller in (
                "fn f() { crate::choice::Gate::enter(); }",
                "use crate::choice::*; fn f(value: &Gate) { value.enter(); }",
            ):
                with self.subTest(attribute=attribute, caller=caller):
                    sources = self.sources(caller)
                    sources["src/lib.rs"] += (
                        '#[cfg(unix)] #[path = "known.rs"] mod choice;'
                        "#[cfg(windows)] " + attribute + " mod choice;"
                    )
                    sources["src/known.rs"] = "pub use crate::native::Gate;"
                    self.assertTrue(self.match(sources))

    def test_duplicate_module_without_two_explicit_conditions_still_refuses(self):
        for first, second in (
            ("", ""),
            ("#[cfg(unix)]", ""),
            ("", "#[cfg(windows)]"),
            (
                "#[cfg_attr(unix, allow(dead_code))]",
                "#[cfg_attr(windows, allow(dead_code))]",
            ),
        ):
            with self.subTest(first=first, second=second):
                sources = self.sources("")
                body = " mod choice { pub use super::native::Gate; }"
                sources["src/lib.rs"] += first + body + second + body
                with self.assertRaisesRegex(
                    UnresolvedTypedReceiver, "ambiguous nominal module registration"
                ):
                    self.match(sources)

    def test_shared_file_does_not_choose_one_registered_authority_context(self):
        sources = self.sources("")
        sources["src/lib.rs"] += (
            '#[cfg(unix)] #[path = "shared.rs"] mod left;'
            '#[cfg(windows)] #[path = "shared.rs"] mod right;'
        )
        sources["src/shared.rs"] = (
            "use crate::ProfiledGate; fn f(value: &ProfiledGate) { value.enter(); }"
        )
        with self.assertRaisesRegex(
            UnresolvedTypedReceiver, "source has multiple nominal module contexts"
        ):
            self.match(sources, "src/shared.rs")

    def test_foreign_raw_keyword_import_does_not_block_nominal_indexing(self):
        for imported, expected in (("ProfiledGate", True), ("Gate", False)):
            with self.subTest(imported=imported):
                sources = self.sources(
                    f"use crate::{imported}; "
                    f"fn f(value: &{imported}) {{ value.enter(); }}"
                )
                sources["config/src/schema.rs"] = (
                    "use schemars::r#gen::SchemaGenerator; "
                    "use schemars::r#gen::SchemaSettings;"
                )
                self.assertIs(self.match(sources), expected)

    def test_raw_module_and_declared_type_keep_the_same_nominal_identity(self):
        for imported, expected in (("profile", True), ("native", False)):
            with self.subTest(imported=imported):
                sources = self.sources(
                    f"use crate::r#{imported}::r#Gate; "
                    "fn f(value: &r#Gate) { value.enter(); }"
                )
                sources["src/lib.rs"] = "mod r#native; mod r#profile; mod caller;"
                sources["src/profile.rs"] = "pub struct r#Gate;"
                sources["src/native.rs"] = "pub struct r#Gate;"
                self.assertIs(self.match(sources), expected)

    def test_raw_reexport_and_simple_type_alias_keep_their_origin(self):
        for exported, expected in (("profile", True), ("native", False)):
            with self.subTest(exported=exported):
                sources = self.sources(
                    "use crate::r#Again; fn f(value: &r#Again) { value.enter(); }"
                )
                sources["src/lib.rs"] += (
                    f"pub use {exported}::r#Gate as r#Chosen; "
                    "pub type r#Again = r#Chosen;"
                )
                self.assertIs(self.match(sources), expected)

    def test_raw_keyword_module_group_and_glob_preserve_parent_identity(self):
        for exported, expected in (("profile", True), ("native", False)):
            for imported in (
                "use crate::r#type::{r#Chosen as r#Alias};",
                "use crate::r#type::*;",
            ):
                with self.subTest(exported=exported, imported=imported):
                    name = "r#Alias" if " as " in imported else "r#Chosen"
                    sources = self.sources(
                        imported + f" fn f(value: &{name}) {{ value.enter(); }}"
                    )
                    sources["src/lib.rs"] += (
                        "mod r#type { pub use super::"
                        + exported
                        + "::r#Gate as r#Chosen; }"
                    )
                    self.assertIs(self.match(sources), expected)

    def test_raw_conditional_missing_branch_remains_possible_authority(self):
        sources = self.sources(
            "use crate::r#choice::r#Gate; fn f(value: &r#Gate) { value.enter(); }"
        )
        sources["src/lib.rs"] += (
            "#[cfg(unix)] mod r#choice { pub use super::native::r#Gate; }"
            '#[cfg(windows)] #[path = "absent.rs"] mod choice;'
        )
        self.assertTrue(self.match(sources))

    def test_raw_and_plain_duplicate_module_names_still_refuse(self):
        sources = self.sources("")
        sources["src/lib.rs"] += "mod choice {} mod r#choice {}"
        with self.assertRaisesRegex(
            UnresolvedTypedReceiver, "ambiguous nominal module registration"
        ):
            self.match(sources)

    def test_raw_local_and_generic_authority_shadowing_still_refuses(self):
        for caller in (
            "use crate::native::Gate; fn f() { "
            "type r#Gate = crate::profile::Gate; r#Gate::enter(); }",
            "use crate::native::Gate; fn f<r#Gate>(value: &r#Gate) { value.enter(); }",
            "use crate::native::Gate; "
            "fn r#type<r#Gate>(value: &r#Gate) { value.enter(); }",
            "use crate::native::Gate; struct Holder<r#Gate> { retained: r#Gate }",
        ):
            with self.subTest(caller=caller):
                with self.assertRaisesRegex(
                    UnresolvedTypedReceiver, "unsupported .*authority type shadowing"
                ):
                    self.match(self.sources(caller))

    def test_reserved_raw_identifiers_are_not_import_paths_or_aliases(self):
        for name in ("_", "crate", "self", "Self", "super"):
            for imported in (
                f"use crate::r#{name}::Gate;",
                f"use crate::profile::Gate as r#{name};",
            ):
                with self.subTest(imported=imported):
                    with self.assertRaisesRegex(
                        UnresolvedTypedReceiver, "unsupported nominal identifier"
                    ):
                        self.match(self.sources(imported))

    def test_malformed_raw_and_unsupported_import_syntax_still_refuses(self):
        for imported in (
            "use crate::r##profile::Gate;",
            "use crate::r#::Gate;",
            "use crate::r# profile::Gate;",
            "use crate::profile::Gate as r##Alias;",
            "use crate::profile::{Gate} as Alias;",
            "use crate::profile::Gate as Alias as Other;",
            "use crate::profile::Gate::<Other>;",
        ):
            with self.subTest(imported=imported):
                with self.assertRaisesRegex(
                    UnresolvedTypedReceiver, "unsupported .*nominal import"
                ):
                    self.match(self.sources(imported))


class CallerIndexSnapshotTests(unittest.TestCase):
    def test_added_and_removed_field_owner_changes_the_current_decision(self):
        from hepta_typed_callers import CallIndexes

        indexes = CallIndexes()
        fields = authority_fields(
            {"parent": "struct First { retained: Gate }"},
            "Gate",
            call_indexes=indexes,
        )
        code = "impl Second { fn f(&self) { self.retained.enter(); } }"
        self.assertFalse(
            has_authority_call(code, "Gate", "enter", fields, call_indexes=indexes)
        )
        fields["Second", "retained"] = "Gate"
        self.assertTrue(
            has_authority_call(code, "Gate", "enter", fields, call_indexes=indexes)
        )
        del fields["Second", "retained"]
        self.assertFalse(
            has_authority_call(code, "Gate", "enter", fields, call_indexes=indexes)
        )

    def test_changed_source_and_opaque_receiver_do_not_reuse_a_decision(self):
        from hepta_typed_callers import CallIndexes

        indexes = CallIndexes()
        fields = authority_fields({}, "Gate", call_indexes=indexes)
        unrelated = "fn f(value: &Other) { value.enter(); }"
        authority = "fn f(value: &Gate) { value.enter(); }"
        opaque = "fn f(value: &Gate) { let pending = opaque_factory(value); pending.enter(); }"
        self.assertFalse(
            has_authority_call(unrelated, "Gate", "enter", fields, call_indexes=indexes)
        )
        self.assertTrue(
            has_authority_call(authority, "Gate", "enter", fields, call_indexes=indexes)
        )
        with self.assertRaisesRegex(UnresolvedTypedReceiver, "unresolved possible"):
            has_authority_call(opaque, "Gate", "enter", fields, call_indexes=indexes)

    def test_changed_authority_type_cannot_reuse_another_type_pattern(self):
        from hepta_typed_callers import CallIndexes

        indexes = CallIndexes()
        fields = authority_fields({}, "Gate", call_indexes=indexes)
        code = "fn f(value: &Gate) { value.enter(); }"
        self.assertTrue(
            has_authority_call(code, "Gate", "enter", fields, call_indexes=indexes)
        )
        self.assertFalse(
            has_authority_call(code, "Other", "enter", fields, call_indexes=indexes)
        )
        self.assertTrue(
            has_authority_call(code, "Gate", "enter", fields, call_indexes=indexes)
        )

    def test_identifier_boundaries_preserve_unicode_and_raw_spelling(self):
        from hepta_typed_callers import CallIndexes

        indexes = CallIndexes()
        fields = authority_fields({}, "Gate", call_indexes=indexes)
        for spelling in (
            "GateSuffix",
            "PrefixGate",
            "Gate_",
            "Gate2",
            "Gateα",
            "αGate",
        ):
            with self.subTest(spelling=spelling):
                code = f"fn f(value: &{spelling}) {{ value.enter(); }}"
                self.assertFalse(
                    has_authority_call(
                        code, "Gate", "enter", fields, call_indexes=indexes
                    )
                )
        self.assertTrue(
            has_authority_call(
                "fn f(value: &r#Gate) { value.enter(); }",
                "Gate",
                "enter",
                fields,
                call_indexes=indexes,
            )
        )

    def test_current_field_type_still_controls_the_resolved_receiver(self):
        from hepta_typed_callers import CallIndexes

        indexes = CallIndexes()
        fields = authority_fields(
            {"parent": "struct Holder { retained: Gate }"},
            "Gate",
            call_indexes=indexes,
        )
        code = "impl Holder { fn f(&self) { self.retained.enter(); } }"
        self.assertTrue(
            has_authority_call(code, "Gate", "enter", fields, call_indexes=indexes)
        )
        fields["Holder", "retained"] = "Other"
        self.assertFalse(
            has_authority_call(code, "Gate", "enter", fields, call_indexes=indexes)
        )
        fields["Holder", "retained"] = None
        with self.assertRaisesRegex(UnresolvedTypedReceiver, "unresolved possible"):
            has_authority_call(code, "Gate", "enter", fields, call_indexes=indexes)


if __name__ == "__main__":
    unittest.main()
