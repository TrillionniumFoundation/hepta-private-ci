import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import verify_hepta_callers as scanner
import hepta_typed_callers as typed


class TypedReceiverContextTests(unittest.TestCase):
    def check_sources(self, sources, target, method, expected):
        sources = {
            path: scanner._strip_cfg_test_items(scanner._strip_rust_non_code(code))
            for path, code in sources.items()
        }
        fields = typed.authority_fields(sources, target)
        if expected == "unresolved":
            with self.assertRaises(typed.UnresolvedTypedReceiver):
                any(
                    typed.has_authority_call(code, target, method, fields)
                    for code in sources.values()
                )
        else:
            self.assertEqual(
                any(
                    typed.has_authority_call(code, target, method, fields)
                    for code in sources.values()
                ),
                expected == "true",
            )

    def test_renamed_explicit_parameter(self):
        self.check_sources(
            {
                "codex-rs/fixture/src/lib.rs": "struct RevalidatingCandidate; struct VerifiedCurrentRegistryViewV1;\nfn read(renamed: &mut RevalidatingCandidate, current: VerifiedCurrentRegistryViewV1) { renamed.with_current(current, |_| ()); }"
            },
            "RevalidatingCandidate",
            "with_current",
            "true",
        )

    def test_constructor_cache_real_pen_shape(self):
        self.check_sources(
            {
                "codex-rs/fixture/src/lib.rs": "struct RevalidatingCandidate; struct VerifiedCurrentRegistryViewV1;\nfn read(candidate: LoadedPinnedCandidate, current: VerifiedCurrentRegistryViewV1) { let mut cache = RevalidatingCandidate::new(candidate); cache.with_current(current, |_| ()); }"
            },
            "RevalidatingCandidate",
            "with_current",
            "true",
        )

    def test_typed_state_field(self):
        self.check_sources(
            {
                "codex-rs/fixture/src/lib.rs": "struct RevalidatingCandidate; struct VerifiedCurrentRegistryViewV1;\nstruct State { cache: RevalidatingCandidate } fn read(state: &mut State, current: VerifiedCurrentRegistryViewV1) { state.cache.with_current(current, |_| ()); }"
            },
            "RevalidatingCandidate",
            "with_current",
            "true",
        )

    def test_state_struct_literal_native24_shape(self):
        self.check_sources(
            {
                "codex-rs/fixture/src/lib.rs": "struct RevalidatingCandidate; struct VerifiedCurrentRegistryViewV1;\nstruct State { cache: RevalidatingCandidate } fn read(cache: RevalidatingCandidate, current: VerifiedCurrentRegistryViewV1) { let mut state = State { cache }; state.cache.with_current(current, |_| ()); }"
            },
            "RevalidatingCandidate",
            "with_current",
            "true",
        )

    def test_option_take_state_native24_shape(self):
        self.check_sources(
            {
                "codex-rs/fixture/src/lib.rs": "struct RevalidatingCandidate; struct VerifiedCurrentRegistryViewV1;\nstruct State { cache: RevalidatingCandidate } struct Model { state: Option<State> } fn read(model: &mut Model, current: VerifiedCurrentRegistryViewV1) { let mut state = model.state.take().ok_or(Error::Unavailable)?; state.cache.with_current(current, |_| ()); }"
            },
            "RevalidatingCandidate",
            "with_current",
            "true",
        )

    def test_option_take_cache_publication_shape(self):
        self.check_sources(
            {
                "codex-rs/fixture/src/lib.rs": "struct RevalidatingCandidate; struct VerifiedCurrentRegistryViewV1;\nstruct Model { cache: Option<RevalidatingCandidate> } impl Model { fn read(&mut self, current: VerifiedCurrentRegistryViewV1) { let mut cache = self.cache.take().ok_or(Error::Unavailable)?; cache.with_current(current, |_| ()); } }"
            },
            "RevalidatingCandidate",
            "with_current",
            "true",
        )

    def test_selected_loader_result_native24_shape(self):
        self.check_sources(
            {
                "codex-rs/fixture/src/lib.rs": "struct RevalidatingCandidate; struct VerifiedCurrentRegistryViewV1;\nfn load_selected_candidate(snapshot_file: File, payload_file: File, selection: VerifiedArtifactSelectionV1) -> Result<RevalidatingCandidate, ArtifactSelectionError> { let loaded = load_pinned_candidate(snapshot_file, payload_file, selection.pin).map_err(ArtifactSelectionError::Load)?; Ok(RevalidatingCandidate::new(loaded)) } fn read(snapshot: File, payload: File, selected: VerifiedArtifactSelectionV1, current: VerifiedCurrentRegistryViewV1) { let mut cache = load_selected_candidate(snapshot, payload, selected)?; cache.with_current(current, |_| ()); }"
            },
            "RevalidatingCandidate",
            "with_current",
            "true",
        )

    def test_mapped_selected_loader_result_typed_candidate_shape(self):
        self.check_sources(
            {
                "codex-rs/fixture/src/lib.rs": "struct RevalidatingCandidate; struct VerifiedCurrentRegistryViewV1;\nfn load_selected_candidate(snapshot_file: File, payload_file: File, selection: VerifiedArtifactSelectionV1) -> Result<RevalidatingCandidate, ArtifactSelectionError> { todo!() } fn read(snapshot: File, payload: File, selection: VerifiedArtifactSelectionV1, current: VerifiedCurrentRegistryViewV1) { let mut candidate = load_selected_candidate(snapshot, payload, selection).map_err(TypedCandidateErrorV5::Selection)?; candidate.with_current(current, |_| ()); }"
            },
            "RevalidatingCandidate",
            "with_current",
            "true",
        )

    def test_mutex_option_pattern_cognitive_ranker_shape(self):
        self.check_sources(
            {
                "codex-rs/fixture/src/lib.rs": "use std::sync::Mutex; struct RevalidatingCandidate; struct VerifiedCurrentRegistryViewV1;\nstruct Model { cache: Mutex<Option<RevalidatingCandidate>> } impl Model { fn read(&self, current: VerifiedCurrentRegistryViewV1) { let mut cache = match self.cache.lock() { Ok(cache) => cache, Err(_) => { return; } }; let Some(mut candidate) = cache.take() else { return; }; candidate.with_current(current, |_| ()); } }"
            },
            "RevalidatingCandidate",
            "with_current",
            "true",
        )

    def test_typed_non_target_homonym(self):
        self.check_sources(
            {
                "codex-rs/fixture/src/lib.rs": "struct RevalidatingCandidate; struct VerifiedCurrentRegistryViewV1;\nstruct Other; fn read(other: &mut Other, current: VerifiedCurrentRegistryViewV1) { other.with_current(current, |_| ()); }"
            },
            "RevalidatingCandidate",
            "with_current",
            "false",
        )

    def test_wrapper_homonym_self_cognitive_ranker_shape(self):
        self.check_sources(
            {
                "codex-rs/fixture/src/lib.rs": "use std::sync::Mutex; struct RevalidatingCandidate; struct VerifiedCurrentRegistryViewV1;\nstruct PinnedCognitiveRanker { cache: Mutex<Option<RevalidatingCandidate>> } impl PinnedCognitiveRanker { fn with_current(&self) {} fn revalidate(&self) { self.with_current(); } }"
            },
            "RevalidatingCandidate",
            "with_current",
            "false",
        )

    def test_wrapper_typed_selected_homonym(self):
        self.check_sources(
            {
                "codex-rs/fixture/src/lib.rs": "struct RevalidatingCandidate; struct VerifiedCurrentRegistryViewV1;\nstruct TypedSelectedCandidateV5<T> { candidate: RevalidatingCandidate, decoded: T } struct Owner<T> { selected: TypedSelectedCandidateV5<T> } impl<T> Owner<T> { fn read(&mut self, current: VerifiedCurrentRegistryViewV1) { self.selected.with_current(current, |_| ()); } }"
            },
            "RevalidatingCandidate",
            "with_current",
            "false",
        )

    def test_comment_string_and_cfg_test_only(self):
        self.check_sources(
            {
                "codex-rs/fixture/src/lib.rs": 'struct RevalidatingCandidate; struct VerifiedCurrentRegistryViewV1;\n// cache.with_current(current, |_| ());\nconst DOC: &str = "cache.with_current(current, |_| ())";\n#[cfg(test)] fn test(cache: &mut RevalidatingCandidate, current: VerifiedCurrentRegistryViewV1) { cache.with_current(current, |_| ()); }'
            },
            "RevalidatingCandidate",
            "with_current",
            "false",
        )

    def test_unknown_free_function_return_stays_closed(self):
        self.check_sources(
            {
                "codex-rs/fixture/src/lib.rs": "struct RevalidatingCandidate; struct VerifiedCurrentRegistryViewV1;\nfn read(current: VerifiedCurrentRegistryViewV1) { let mut cache = unknown_loader(); cache.with_current(current, |_| ()); }"
            },
            "RevalidatingCandidate",
            "with_current",
            "unresolved",
        )

    def test_unknown_state_field_stays_closed(self):
        self.check_sources(
            {
                "codex-rs/fixture/src/lib.rs": "struct RevalidatingCandidate; struct VerifiedCurrentRegistryViewV1;\nfn read(current: VerifiedCurrentRegistryViewV1) { let mut state = unknown_loader(); state.cache.with_current(current, |_| ()); }"
            },
            "RevalidatingCandidate",
            "with_current",
            "unresolved",
        )

    def test_ambiguous_loader_return_stays_closed(self):
        self.check_sources(
            {
                "codex-rs/fixture/src/lib.rs": "struct RevalidatingCandidate; struct VerifiedCurrentRegistryViewV1;\nmod a { fn selected() -> Result<RevalidatingCandidate, Error> { todo!() } } mod b { fn selected() -> Result<Other, Error> { todo!() } } fn read(current: VerifiedCurrentRegistryViewV1) { let mut cache = selected()?; cache.with_current(current, |_| ()); }"
            },
            "RevalidatingCandidate",
            "with_current",
            "unresolved",
        )

    def test_approval_field_actual_final_use_controlled(self):
        self.check_sources(
            {
                "codex-rs/fixture/src/lib.rs": "struct FinalUseApprovalVerifier; struct FinalUseControlProfileV1 { approval: FinalUseApprovalVerifier } impl FinalUseControlProfileV1 { fn verify_control(&self, envelope: &FinalUseControlEnvelopeV1) { self.approval.verify(&envelope.grant, &envelope.approval); } }"
            },
            "FinalUseApprovalVerifier",
            "verify",
            "true",
        )

    def test_declared_wrong_loader_type_is_not_authority(self):
        self.check_sources(
            {
                "codex-rs/fixture/src/lib.rs": "struct Gate; struct Other; fn load() -> Result<Other, Error> { todo!() } fn read() { let renamed = load()?; renamed.enter(); }"
            },
            "Gate",
            "enter",
            "false",
        )

    def test_opaque_loader_return_fails_closed(self):
        self.check_sources(
            {
                "codex-rs/fixture/src/lib.rs": "struct Gate; fn load() -> impl Opaque { todo!() } fn read() { let renamed = load(); renamed.enter(); }"
            },
            "Gate",
            "enter",
            "unresolved",
        )

    def test_loader_local_shadowing_fails_closed(self):
        self.check_sources(
            {
                "codex-rs/fixture/src/lib.rs": "struct Gate; fn load() -> Result<Gate, Error> { todo!() } fn read() { let load = unknown(); let renamed = load()?; renamed.enter(); }"
            },
            "Gate",
            "enter",
            "unresolved",
        )

    def test_unrelated_explicit_state_field_is_not_authority(self):
        self.check_sources(
            {
                "codex-rs/fixture/src/lib.rs": "struct Gate; struct Other; struct State { value: Other } fn read(value: Other) { let state = State { value }; state.value.enter(); }"
            },
            "Gate",
            "enter",
            "false",
        )

    def test_inner_non_authority_binding_does_not_escape(self):
        self.check_sources(
            {
                "codex-rs/fixture/src/lib.rs": "struct Gate; struct Other; fn read(item: Gate, other: Other) { { let item = other; } item.enter(); }"
            },
            "Gate",
            "enter",
            "true",
        )

    def test_inner_authority_binding_does_not_escape(self):
        self.check_sources(
            {
                "codex-rs/fixture/src/lib.rs": "struct Gate; struct Other; fn read(item: Other, gate: Gate) { { let item = gate; } item.enter(); }"
            },
            "Gate",
            "enter",
            "false",
        )

    def test_unknown_inner_binding_shadows_outer_type(self):
        self.check_sources(
            {
                "codex-rs/fixture/src/lib.rs": "struct Gate; struct Other; fn read(item: Other, gate: Gate) { { let item = unknown(); item.enter(); } }"
            },
            "Gate",
            "enter",
            "unresolved",
        )

    def test_unknown_option_binding_shadows_outer_type(self):
        self.check_sources(
            {
                "codex-rs/fixture/src/lib.rs": "struct Gate; struct Other; fn read(item: Other, gate: Gate) { let Some(item) = unknown() else { return; }; item.enter(); }"
            },
            "Gate",
            "enter",
            "unresolved",
        )

    def test_match_success_mapping_does_not_assume_passthrough(self):
        self.check_sources(
            {
                "codex-rs/fixture/src/lib.rs": "use std::sync::Mutex; struct Gate; struct Model { value: Mutex<Option<Gate>> } impl Model { fn read(&self) { let mut guard = match self.value.lock() { Ok(value) => unknown(value), Err(_) => { return; } }; let Some(item) = guard.take() else { return; }; item.enter(); } }"
            },
            "Gate",
            "enter",
            "unresolved",
        )

    def test_match_error_value_does_not_assume_passthrough(self):
        self.check_sources(
            {
                "codex-rs/fixture/src/lib.rs": "use std::sync::Mutex; struct Gate; struct Model { value: Mutex<Option<Gate>> } impl Model { fn read(&self) { let mut guard = match self.value.lock() { Ok(value) => value, Err(_) => unknown() }; let Some(item) = guard.take() else { return; }; item.enter(); } }"
            },
            "Gate",
            "enter",
            "unresolved",
        )

    def test_initializer_uses_prior_binding(self):
        self.check_sources(
            {
                "codex-rs/fixture/src/lib.rs": "struct Gate; fn read(item: Gate) { let item = item.enter(); }"
            },
            "Gate",
            "enter",
            "true",
        )

    def test_explicit_non_authority_mutex_option(self):
        self.check_sources(
            {
                "codex-rs/fixture/src/lib.rs": "use std::sync::Mutex; struct Gate; struct Other; struct Model { value: Mutex<Option<Other>> } impl Model { fn read(&self) { let mut guard = match self.value.lock() { Ok(value) => value, Err(_) => { return; } }; let Some(item) = guard.take() else { return; }; item.enter(); } }"
            },
            "Gate",
            "enter",
            "false",
        )

    def test_opaque_generic_receiver_fails_closed(self):
        self.check_sources(
            {
                "codex-rs/fixture/src/lib.rs": "struct Gate; fn read(item: Opaque<Gate>) { item.enter(); }"
            },
            "Gate",
            "enter",
            "unresolved",
        )

    def test_ambiguous_loader_stays_relevant_across_modules(self):
        self.check_sources(
            {
                "a.rs": "struct Gate; fn selected() -> Result<Gate, Error> { todo!() }",
                "b.rs": "struct Other; fn selected() -> Result<Other, Error> { todo!() }",
                "call.rs": "fn read() { let item = selected()?; item.enter(); }",
            },
            "Gate",
            "enter",
            "unresolved",
        )

    def test_conflicting_field_declarations_fail_closed(self):
        self.check_sources(
            {
                "a.rs": "struct Gate; struct Owner { item: Gate }",
                "b.rs": "struct Other; struct Owner { item: Other }",
                "call.rs": "impl Owner { fn read(&self) { self.item.enter(); } }",
            },
            "Gate",
            "enter",
            "unresolved",
        )

    def test_unsupported_tuple_binding_shadows_outer_type(self):
        self.check_sources(
            {
                "fixture.rs": "struct Gate; struct Other; fn read(item: Other, values: (Gate,)) { let (item,) = values; item.enter(); }"
            },
            "Gate",
            "enter",
            "unresolved",
        )

    def test_unsupported_if_let_binding_shadows_outer_type(self):
        self.check_sources(
            {
                "fixture.rs": "struct Gate; struct Other; fn read(item: Other, values: Option<Gate>) { if let Some(item) = values { item.enter(); } }"
            },
            "Gate",
            "enter",
            "unresolved",
        )

    def test_unsupported_for_pattern_shadows_outer_type(self):
        self.check_sources(
            {
                "fixture.rs": "struct Gate; struct Other; fn read(item: Other, values: Vec<Gate>) { for (index, item) in values.into_iter().enumerate() { item.enter(); } }"
            },
            "Gate",
            "enter",
            "unresolved",
        )

    def test_untyped_closure_binding_shadows_outer_type(self):
        self.check_sources(
            {
                "fixture.rs": "struct Gate; struct Other; fn read(item: Other, values: Vec<Gate>) { values.map(|item| item.enter()); }"
            },
            "Gate",
            "enter",
            "unresolved",
        )

    def test_generic_free_function_result_stays_unknown(self):
        self.check_sources(
            {
                "fixture.rs": "struct Gate; fn load<T>() -> Result<T, Error> { todo!() } fn read(gate: Gate) { let item = load()?; item.enter(); }"
            },
            "Gate",
            "enter",
            "unresolved",
        )

    def test_generic_parameter_stays_unknown(self):
        self.check_sources(
            {
                "fixture.rs": "struct Gate; fn read<T>(item: T, gate: Gate) { item.enter(); }"
            },
            "Gate",
            "enter",
            "unresolved",
        )

    def test_generic_state_field_stays_unknown(self):
        self.check_sources(
            {
                "fixture.rs": "struct Gate; struct Owner<T> { item: T, gate: Gate } impl<T> Owner<T> { fn read(&self) { self.item.enter(); } }"
            },
            "Gate",
            "enter",
            "unresolved",
        )

    def test_generic_impl_parameter_stays_unknown(self):
        self.check_sources(
            {
                "fixture.rs": "struct Gate; struct Owner<T> { gate: Gate, value: T } impl<T> Owner<T> { fn read(item: T) { item.enter(); } }"
            },
            "Gate",
            "enter",
            "unresolved",
        )

    def test_generic_associated_result_stays_unknown(self):
        self.check_sources(
            {
                "fixture.rs": "struct Gate; struct Owner<T> { gate: Gate, value: T } impl<T> Owner<T> { fn load() -> Result<T, Error> { todo!() } } fn read(gate: Gate) { let item = Owner::load()?; item.enter(); }"
            },
            "Gate",
            "enter",
            "unresolved",
        )

    def test_custom_option_declared_take_return(self):
        self.check_sources(
            {
                "fixture.rs": "struct RevalidatingCandidate; impl RevalidatingCandidate { fn with_current(&mut self) {} } struct Other; struct Option<T> { inner: T } impl<T> Option<T> { fn take(&mut self) -> RevalidatingCandidate { RevalidatingCandidate } } fn read(value: &mut Option<Other>) { let mut cache = value.take(); cache.with_current(); }"
            },
            "RevalidatingCandidate",
            "with_current",
            "true",
        )

    def test_closure_array_unknown_parameter_shadows_other(self):
        self.check_sources(
            {
                "fixture.rs": "struct RevalidatingCandidate; impl RevalidatingCandidate { fn with_current(&mut self) {} } struct Other; fn read(cache: Other) { let actions: [fn(RevalidatingCandidate); 1] = [|mut cache| { cache.with_current(); }]; }"
            },
            "RevalidatingCandidate",
            "with_current",
            "unresolved",
        )

    def test_custom_deref_target_owner_without_own_method(self):
        self.check_sources(
            {
                "fixture.rs": "struct RevalidatingCandidate; impl RevalidatingCandidate { fn with_current(&mut self) {} } struct Wrapper { cache: RevalidatingCandidate } impl std::ops::Deref for Wrapper { type Target = RevalidatingCandidate; fn deref(&self) -> &Self::Target { &self.cache } } impl std::ops::DerefMut for Wrapper { fn deref_mut(&mut self) -> &mut Self::Target { &mut self.cache } } fn read(value: &mut Wrapper) { value.with_current(); }"
            },
            "RevalidatingCandidate",
            "with_current",
            "unresolved",
        )

    def test_cfg_shorthand_field_preserves_production_suffix(self):
        source = "struct Gate; struct Owner { live: u8 } impl Owner { fn make(live: u8, only_test: u8) -> Self { Self { #[cfg(test)] only_test, live } } fn use_gate(item: Gate) { item.enter(); } }"
        code = scanner._strip_cfg_test_items(scanner._strip_rust_non_code(source))
        self.assertEqual(code.count("{"), code.count("}"))
        self.assertIn("fn use_gate", code)
        self.check_sources({"fixture.rs": source}, "Gate", "enter", "true")

    def test_last_cfg_shorthand_field_keeps_enclosing_brace(self):
        source = "struct Gate; struct Owner { live: u8 } impl Owner { fn make(live: u8, only_test: u8) -> Self { Self { live, #[cfg(test)] only_test } } fn use_gate(item: Gate) { item.enter(); } }"
        code = scanner._strip_cfg_test_items(scanner._strip_rust_non_code(source))
        self.assertEqual(code.count("{"), code.count("}"))
        self.assertIn("fn use_gate", code)
        self.check_sources({"fixture.rs": source}, "Gate", "enter", "true")

    def test_standard_mutex_import_survives_foreign_private_mutex(self):
        self.check_sources(
            {
                "actual.rs": "use std::sync::Mutex; struct Gate; struct Model { value: Mutex<Option<Gate>> } impl Model { fn read(&self) { let mut guard = match self.value.lock() { Ok(value) => value, Err(_) => { return; } }; let Some(item) = guard.take() else { return; }; item.enter(); } }",
                "vendor.rs": "struct Mutex; impl Mutex { unsafe fn lock(&self) {} }",
            },
            "Gate",
            "enter",
            "true",
        )

    def test_qualified_standard_mutex_survives_foreign_private_mutex(self):
        self.check_sources(
            {
                "actual.rs": "struct Gate; struct Model { value: std::sync::Mutex<Option<Gate>> } impl Model { fn read(&self) { let mut guard = match self.value.lock() { Ok(value) => value, Err(_) => { return; } }; let Some(item) = guard.take() else { return; }; item.enter(); } }",
                "vendor.rs": "struct Mutex; impl Mutex { unsafe fn lock(&self) {} }",
            },
            "Gate",
            "enter",
            "true",
        )

    def test_grouped_standard_mutex_alias_survives_foreign_private_mutex(self):
        self.check_sources(
            {
                "actual.rs": "use std::{fs::File, sync::{Arc, Mutex as Lock}}; struct Gate; struct Model { value: Lock<Option<Gate>> } impl Model { fn read(&self) { let mut guard = match self.value.lock() { Ok(value) => value, Err(_) => { return; } }; let Some(item) = guard.take() else { return; }; item.enter(); } }",
                "vendor.rs": "struct Mutex; impl Mutex { unsafe fn lock(&self) {} }",
            },
            "Gate",
            "enter",
            "true",
        )

    def test_unknown_mutex_import_does_not_assume_standard_lock(self):
        self.check_sources(
            {
                "fixture.rs": "use unknown::Mutex; struct Gate; struct Model { value: Mutex<Option<Gate>> } impl Model { fn read(&self) { let mut guard = match self.value.lock() { Ok(value) => value, Err(_) => { return; } }; let Some(item) = guard.take() else { return; }; item.enter(); } }"
            },
            "Gate",
            "enter",
            "unresolved",
        )

    def test_nested_conflicting_mutex_import_stays_unknown(self):
        self.check_sources(
            {
                "fixture.rs": "use std::sync::Mutex; struct Gate; fn read(value: Mutex<Option<Gate>>) { use unknown::Mutex; let mut guard = match value.lock() { Ok(value) => value, Err(_) => { return; } }; let Some(item) = guard.take() else { return; }; item.enter(); }"
            },
            "Gate",
            "enter",
            "unresolved",
        )

    def test_custom_mutex_declared_return_remains_authoritative(self):
        self.check_sources(
            {
                "fixture.rs": "struct Gate; struct Mutex; impl Mutex { fn lock(&self) -> Gate { Gate } } fn read(value: Mutex) { let item = value.lock(); item.enter(); }"
            },
            "Gate",
            "enter",
            "true",
        )

    def test_standard_mutex_other_payload_ignores_foreign_target_return(self):
        self.check_sources(
            {
                "actual.rs": "use std::sync::Mutex; struct Gate; struct Other; struct Model { value: Mutex<Option<Other>> } impl Model { fn read(&self) { let mut guard = match self.value.lock() { Ok(value) => value, Err(_) => { return; } }; let Some(item) = guard.take() else { return; }; item.enter(); } }",
                "vendor.rs": "struct Mutex; impl Mutex { fn lock(&self) -> Gate { Gate } }",
            },
            "Gate",
            "enter",
            "false",
        )

    def test_generic_parameter_shadows_standard_mutex_alias(self):
        self.check_sources(
            {
                "fixture.rs": "use std::sync::Mutex as Item; struct Gate; fn read<Item>(value: Item) { value.enter(); }"
            },
            "Gate",
            "enter",
            "unresolved",
        )

    def test_generic_field_shadows_standard_mutex_alias(self):
        self.check_sources(
            {
                "fixture.rs": "use std::sync::Mutex as Item; struct Gate; struct Owner<Item> { gate: Gate, value: Item } impl<Item> Owner<Item> { fn read(&self) { self.value.enter(); } }"
            },
            "Gate",
            "enter",
            "unresolved",
        )

    def check_trait_verify(self, code, expected):
        self.check_sources(
            {"trait_dispatch.rs": "struct FinalUseApprovalVerifier; " + code},
            "FinalUseApprovalVerifier",
            "verify",
            expected,
        )

    def test_explicit_trait_method_dispatch_real_cell_split_shape(self):
        self.check_trait_verify(
            "trait CellSplitExecutionPortsV1 { fn verify(&mut self, plan: &Plan, step: Step, receipt: &Receipt); } "
            "struct Owner; impl Owner { fn drive<P: CellSplitExecutionPortsV1>(&mut self, ports: &mut P) { ports.verify(&plan, step, &receipt); } }",
            "false",
        )

    def test_unknown_trait_bound_stays_unknown(self):
        self.check_trait_verify(
            "fn drive<P: UnknownPorts>(ports: &mut P) { ports.verify(); }",
            "unresolved",
        )

    def test_trait_without_matching_method_stays_unknown(self):
        self.check_trait_verify(
            "trait Ports { fn observe(&mut self); } fn drive<P: Ports>(ports: &mut P) { ports.verify(); }",
            "unresolved",
        )

    def test_trait_associated_function_is_not_a_receiver_method(self):
        for signature in ("fn verify();", "fn verify(this: &Self);"):
            with self.subTest(signature=signature):
                self.check_trait_verify(
                    "trait Ports { "
                    + signature
                    + " } fn drive<P: Ports>(ports: &mut P) { ports.verify(); }",
                    "unresolved",
                )

    def test_ambiguous_trait_declarations_stay_unknown(self):
        for duplicate in (
            "mod other { trait Ports { fn verify(&mut self); } }",
            "trait Ports { fn observe(&mut self); }",
        ):
            with self.subTest(duplicate=duplicate):
                self.check_trait_verify(
                    "trait Ports { fn verify(&mut self); } "
                    + duplicate
                    + " fn drive<P: Ports>(ports: &mut P) { ports.verify(); }",
                    "unresolved",
                )

    def test_trait_import_alias_stays_unknown(self):
        self.check_trait_verify(
            "trait Ports { fn verify(&mut self); } use external::Other as Ports; "
            "fn drive<P: Ports>(ports: &mut P) { ports.verify(); }",
            "unresolved",
        )

    def test_additional_or_inherited_trait_bounds_stay_unknown(self):
        for source in (
            "trait Ports { fn verify(&mut self); } fn drive<P: Ports + Other>(ports: &mut P) { ports.verify(); }",
            "trait Ports { fn verify(&mut self); } fn drive<P: Ports>(ports: &mut P) where P: Other { ports.verify(); }",
            "trait Ports: Other { fn verify(&mut self); } fn drive<P: Ports>(ports: &mut P) { ports.verify(); }",
        ):
            with self.subTest(source=source):
                self.check_trait_verify(source, "unresolved")

    def test_generic_trait_binding_does_not_hide_unknown_local_shadow(self):
        self.check_trait_verify(
            "trait Ports { fn verify(&mut self); } fn drive<P: Ports>(ports: &mut P) { let ports = unknown(); ports.verify(); }",
            "unresolved",
        )

    def test_generic_trait_binding_does_not_hide_target_local_shadow(self):
        self.check_trait_verify(
            "trait Ports { fn verify(&mut self); } fn drive<P: Ports>(ports: &mut P, real: FinalUseApprovalVerifier) { let ports = real; ports.verify(); }",
            "true",
        )

    def test_generic_trait_binding_does_not_escape_its_function(self):
        self.check_trait_verify(
            "trait Ports { fn verify(&mut self); } fn bound<P: Ports>(ports: &mut P) { ports.verify(); } "
            "fn unbound<P>(ports: &mut P) { ports.verify(); }",
            "unresolved",
        )

    def test_nested_generic_function_does_not_inherit_outer_bound(self):
        self.check_trait_verify(
            "trait Ports { fn verify(&mut self); } fn outer<P: Ports>(ports: &mut P) { ports.verify(); "
            "fn inner<P>(ports: &mut P) { ports.verify(); } }",
            "unresolved",
        )

    def test_target_call_in_trait_implementation_is_still_discovered(self):
        self.check_trait_verify(
            "trait Ports { fn verify(&mut self); } struct Owner { approval: FinalUseApprovalVerifier } "
            "impl Ports for Owner { fn verify(&mut self) { self.approval.verify(); } } "
            "fn drive<P: Ports>(ports: &mut P) { ports.verify(); }",
            "true",
        )

    def test_target_call_in_trait_default_method_is_still_discovered(self):
        self.check_trait_verify(
            "trait Ports { fn verify(&mut self, approval: FinalUseApprovalVerifier) { approval.verify(); } } "
            "fn drive<P: Ports>(ports: &mut P, approval: FinalUseApprovalVerifier) { ports.verify(approval); }",
            "true",
        )

    def test_trait_bound_does_not_invent_associated_return_inference(self):
        self.check_trait_verify(
            "trait Ports { fn next(&mut self) -> FinalUseApprovalVerifier; } fn drive<P: Ports>(ports: &mut P) { let approval = ports.next(); approval.verify(); }",
            "unresolved",
        )

    def test_qualified_target_is_not_a_same_named_trait_generic(self):
        self.check_trait_verify(
            "impl FinalUseApprovalVerifier { fn verify(&mut self) {} } trait Ports { fn verify(&mut self); } "
            "fn drive<FinalUseApprovalVerifier: Ports>(actual: &mut crate::FinalUseApprovalVerifier) { actual.verify(); }",
            "true",
        )

    def test_qualified_target_alias_is_not_a_same_named_trait_generic(self):
        self.check_trait_verify(
            "type Alias = FinalUseApprovalVerifier; trait Ports { fn verify(&mut self); } "
            "fn drive<Alias: Ports>(actual: &mut crate::Alias) { actual.verify(); }",
            "true",
        )

    def test_local_type_alias_cannot_inherit_generic_trait_dispatch(self):
        local = "type P = FinalUseApprovalVerifier; let mut actual: P = FinalUseApprovalVerifier; actual.verify();"
        for body in (local, "{ " + local + " }"):
            with self.subTest(body=body):
                self.check_trait_verify(
                    "trait Ports { fn verify(&mut self); } fn drive<P: Ports>() { "
                    + body
                    + " }",
                    "unresolved",
                )

    def test_local_import_cannot_inherit_generic_trait_dispatch(self):
        self.check_trait_verify(
            "trait Ports { fn verify(&mut self); } fn drive<P: Ports>() { use crate::FinalUseApprovalVerifier as P; let mut actual: P = FinalUseApprovalVerifier; actual.verify(); }",
            "unresolved",
        )

    def test_macro_introduced_type_cannot_inherit_generic_trait_dispatch(self):
        self.check_trait_verify(
            "macro_rules! bind { ($name:ident) => { type $name = FinalUseApprovalVerifier; }; } "
            "trait Ports { fn verify(&mut self); } fn drive<P: Ports>() { bind!(P); let mut actual: P = FinalUseApprovalVerifier; actual.verify(); }",
            "unresolved",
        )

    def test_generic_associated_annotations_remain_unresolved(self):
        for annotation in ("P::Item", "<P as Ports>::Item", "std::sync::Arc<P::Item>"):
            with self.subTest(annotation=annotation):
                self.check_trait_verify(
                    "impl FinalUseApprovalVerifier { fn verify(&self) {} } trait Ports { type Item; } "
                    "fn drive<P: Ports<Item = FinalUseApprovalVerifier>>(actual: &"
                    + annotation
                    + ") { actual.verify(); }",
                    "unresolved",
                )

    def test_impl_generic_associated_field_remains_unresolved(self):
        self.check_trait_verify(
            "trait Ports { type Item; } struct Owner<P: Ports> { actual: P::Item } "
            "impl<P: Ports<Item = FinalUseApprovalVerifier>> Owner<P> { fn read(&self) { self.actual.verify(); } }",
            "unresolved",
        )

    def test_self_associated_type_remains_unresolved(self):
        self.check_trait_verify(
            "trait Ports { type Item; fn read(&self, actual: &Self::Item) where Self: Ports<Item = FinalUseApprovalVerifier> { actual.verify(); } }",
            "unresolved",
        )

    def test_associated_constructor_does_not_use_unrelated_terminal_owner(self):
        for constructor in ("P::Item::new()", "<P as Ports>::Item::new()"):
            with self.subTest(constructor=constructor):
                self.check_trait_verify(
                    "struct Other; struct Item; impl Item { fn new() -> Other { Other } } "
                    "impl FinalUseApprovalVerifier { fn new() -> Self { Self } fn verify(&self) {} } "
                    "trait Ports { type Item; } fn drive<P: Ports<Item = FinalUseApprovalVerifier>>() { let actual = "
                    + constructor
                    + "; actual.verify(); }",
                    "unresolved",
                )

    def test_concrete_module_path_is_not_a_generic_associated_type(self):
        self.check_trait_verify(
            "mod concrete { pub struct Item; impl Item { pub fn verify(&self) {} } } "
            "trait Ports { type Item; } fn drive<P: Ports<Item = FinalUseApprovalVerifier>>(actual: &crate::concrete::Item) { actual.verify(); }",
            "false",
        )

    def test_enclosing_trait_associated_parameter_remains_unresolved(self):
        self.check_trait_verify(
            "impl FinalUseApprovalVerifier { fn verify(&self) {} } trait Ports { type Item; } "
            "trait Read<P: Ports<Item = FinalUseApprovalVerifier>> { fn read(&self, actual: &P::Item) { actual.verify(); } }",
            "unresolved",
        )

    def test_enclosing_trait_associated_constructor_remains_unresolved(self):
        self.check_trait_verify(
            "struct Other; struct Item; impl Item { fn new() -> Other { Other } } "
            "impl FinalUseApprovalVerifier { fn new() -> Self { Self } fn verify(&self) {} } "
            "trait Ports { type Item; } trait Read<P: Ports<Item = FinalUseApprovalVerifier>> { "
            "fn read(&self) { let actual = P::Item::new(); actual.verify(); } }",
            "unresolved",
        )

    def test_ledger_verifier_method_chain_is_a_distinct_receiver(self):
        self.check_trait_verify(
            "struct LearningEvidenceVerifierV1; struct LedgerWriter; "
            "impl LedgerWriter { fn verifier(&self) -> &LearningEvidenceVerifierV1 { todo!() } } "
            "fn read(ledger: &LedgerWriter) { ledger\n.verifier()\n.verify(role, evidence, payload, now); }",
            "false",
        )

    def test_declared_method_chain_returns_actual_target(self):
        self.check_trait_verify(
            "struct Owner { approval: FinalUseApprovalVerifier } "
            "impl Owner { fn approval(&self) -> &FinalUseApprovalVerifier { &self.approval } } "
            "fn read(owner: &Owner) { owner.approval().verify(); }",
            "true",
        )

    def test_declared_chain_handles_nested_arguments_without_using_their_types(self):
        self.check_trait_verify(
            "struct Owner; impl Owner { fn approval(&self, input: u8) -> &FinalUseApprovalVerifier { todo!() } } "
            "fn read(owner: &Owner) { owner.approval(nested(other(1), (2))).verify(); }",
            "true",
        )

    def test_unknown_or_ambiguous_method_chain_remains_unresolved(self):
        for declaration in (
            "",
            "impl Owner { fn approval(&self) -> &FinalUseApprovalVerifier { todo!() } } "
            "mod separate { struct Owner; struct Other; impl Owner { fn approval(&self) -> &Other { todo!() } } }",
        ):
            with self.subTest(declaration=declaration):
                self.check_trait_verify(
                    "struct Owner; "
                    + declaration
                    + " fn read(owner: &Owner) { owner.approval().verify(); }",
                    "unresolved",
                )

    def test_method_chain_preserves_unknown_local_shadow(self):
        self.check_trait_verify(
            "struct Other; struct Owner; impl Owner { fn approval(&self) -> &Other { todo!() } } "
            "fn read(owner: &Owner) { let owner = unknown(); owner.approval().verify(); }",
            "unresolved",
        )

    def test_returned_field_cannot_use_a_same_named_unrelated_local(self):
        for receiver in ("unknown().approval", "owners[0].approval", "owner?.approval"):
            with self.subTest(receiver=receiver):
                self.check_trait_verify(
                    "struct Other; fn read(approval: &Other) { "
                    + receiver
                    + ".verify(); }",
                    "unresolved",
                )

    def test_method_chain_field_uses_its_declared_owner(self):
        self.check_trait_verify(
            "struct Holder { approval: FinalUseApprovalVerifier } struct Owner; "
            "impl Owner { fn holder(&self) -> &Holder { todo!() } } "
            "fn read(owner: &Owner) { owner.holder().approval.verify(); }",
            "true",
        )

    def test_associated_or_free_call_receiver_stays_unresolved(self):
        for receiver in ("load()", "P::Item::new()", "<P as Ports>::Item::new()"):
            with self.subTest(receiver=receiver):
                self.check_trait_verify(
                    "struct Other; fn load() -> Other { Other } trait Ports { type Item; } "
                    "fn read<P: Ports<Item = FinalUseApprovalVerifier>>() { "
                    + receiver
                    + ".verify(); }",
                    "unresolved",
                )

    def test_result_method_chain_keeps_actual_target_after_unwrap(self):
        self.check_trait_verify(
            "struct Owner; impl Owner { fn approval(&self) -> Result<FinalUseApprovalVerifier, Error> { todo!() } } "
            "fn read(owner: &Owner) { owner.approval().unwrap().verify(); }",
            "true",
        )

    def test_macro_receiver_cannot_resolve_to_same_named_unrelated_local(self):
        self.check_trait_verify(
            "struct Other; fn read(approval: &Other) { macro_rules! call { ($approval:ident) => { $approval.verify(); }; } }",
            "unresolved",
        )

    def test_unknown_reference_conversions_are_not_receiver_preserving(self):
        source = "struct FinalUseApprovalVerifier; impl FinalUseApprovalVerifier { fn verify(&self) {} } struct Other; trait Provider { fn as_ref(&self) -> &FinalUseApprovalVerifier { todo!() } } impl Provider for Other {} fn read(value: &Other) { value.as_ref().verify(); }"
        for member in ("as_ref", "borrow", "deref"):
            with self.subTest(member=member):
                self.check_sources(
                    {"fixture.rs": source.replace("as_ref", member)},
                    "FinalUseApprovalVerifier",
                    "verify",
                    "unresolved",
                )

    def test_unknown_clone_result_is_not_receiver_preserving(self):
        self.check_sources(
            {
                "fixture.rs": "struct FinalUseApprovalVerifier; impl FinalUseApprovalVerifier { fn verify(&self) {} } struct Other; trait Provider { fn clone(&self) -> FinalUseApprovalVerifier { todo!() } } impl Provider for Other {} fn read(value: &Other) { value.clone().verify(); }"
            },
            "FinalUseApprovalVerifier",
            "verify",
            "unresolved",
        )

    def test_await_does_not_resolve_as_a_raw_identifier_field(self):
        self.check_sources(
            {
                "fixture.rs": "struct FinalUseApprovalVerifier; impl FinalUseApprovalVerifier { fn verify(&self) {} } struct Other; struct Wrong { value: Other } impl Wrong { fn approval(&self) -> &Other { &self.value } } struct Actual { gate: FinalUseApprovalVerifier } impl Actual { fn approval(&self) -> &FinalUseApprovalVerifier { &self.gate } } struct Owner { r#await: Wrong } impl std::future::Future for Owner { type Output = Actual; fn poll(self: std::pin::Pin<&mut Self>, _: &mut std::task::Context<'_>) -> std::task::Poll<Self::Output> { todo!() } } async fn read(owner: Owner) { owner.await.approval().verify(); }"
            },
            "FinalUseApprovalVerifier",
            "verify",
            "unresolved",
        )
        self.check_sources(
            {
                "fixture.rs": "struct FinalUseApprovalVerifier; impl FinalUseApprovalVerifier { fn verify(&self) {} } struct Other; struct Owner { r#await: Other } impl std::future::Future for Owner { type Output = FinalUseApprovalVerifier; fn poll(self: std::pin::Pin<&mut Self>, _: &mut std::task::Context<'_>) -> std::task::Poll<Self::Output> { todo!() } } async fn read(owner: Owner) { owner.await.verify(); }"
            },
            "FinalUseApprovalVerifier",
            "verify",
            "unresolved",
        )

    def test_method_then_await_does_not_resolve_as_a_raw_identifier_field(self):
        self.check_sources(
            {
                "fixture.rs": "struct FinalUseApprovalVerifier; impl FinalUseApprovalVerifier { fn verify(&self) {} } struct Other; struct Awaitable { r#await: Other } impl std::future::Future for Awaitable { type Output = FinalUseApprovalVerifier; fn poll(self: std::pin::Pin<&mut Self>, _: &mut std::task::Context<'_>) -> std::task::Poll<Self::Output> { todo!() } } struct Owner; impl Owner { fn load(&self) -> Awaitable { todo!() } } async fn read(owner: Owner) { owner.load().await.verify(); }"
            },
            "FinalUseApprovalVerifier",
            "verify",
            "unresolved",
        )

    def test_cross_file_method_return_keeps_the_calling_owner_relevant(self):
        target = "pub struct FinalUseApprovalVerifier; impl FinalUseApprovalVerifier { pub fn verify(&self) {} } "
        for declaration, expected in (
            (
                "pub struct Owner; impl Owner { pub fn approval(&self) -> FinalUseApprovalVerifier { todo!() } }",
                "true",
            ),
            (
                "pub struct Owner; pub struct Holder; impl Owner { pub fn holder(&self) -> Holder { todo!() } } impl Holder { pub fn approval(&self) -> FinalUseApprovalVerifier { todo!() } }",
                "true",
            ),
            (
                "pub struct Owner; impl Owner { pub fn approval(&self) -> FinalUseApprovalVerifier { todo!() } } mod other { pub struct Owner; pub struct Other; impl Owner { pub fn approval(&self) -> Other { todo!() } } }",
                "unresolved",
            ),
            (
                "pub struct Owner; pub struct Other; impl Owner { pub fn approval(&self) -> Other { todo!() } }",
                "false",
            ),
        ):
            with self.subTest(declaration=declaration):
                receiver = "owner.holder()" if "fn holder" in declaration else "owner"
                self.check_sources(
                    {
                        "codex-rs/fixture/src/defs.rs": target + declaration,
                        "codex-rs/fixture/src/call.rs": "use crate::defs::Owner; fn read(owner: &Owner) { "
                        + receiver
                        + ".approval().verify(); }",
                    },
                    "FinalUseApprovalVerifier",
                    "verify",
                    expected,
                )

    def test_cross_file_future_output_keeps_await_unresolved(self):
        self.check_sources(
            {
                "defs.rs": "pub struct FinalUseApprovalVerifier; impl FinalUseApprovalVerifier { pub fn verify(&self) {} } pub struct Owner; impl std::future::Future for Owner { type Output = FinalUseApprovalVerifier; fn poll(self: std::pin::Pin<&mut Self>, _: &mut std::task::Context<'_>) -> std::task::Poll<Self::Output> { todo!() } }",
                "call.rs": "use crate::defs::Owner; async fn read(owner: Owner) { owner.await.verify(); }",
            },
            "FinalUseApprovalVerifier",
            "verify",
            "unresolved",
        )

    def test_cross_file_returned_future_chains_remain_unresolved(self):
        definitions = "pub struct FinalUseApprovalVerifier; impl FinalUseApprovalVerifier { pub fn verify(&self) {} } pub struct Pending; impl std::future::Future for Pending { type Output = FinalUseApprovalVerifier; fn poll(self: std::pin::Pin<&mut Self>, _: &mut std::task::Context<'_>) -> std::task::Poll<Self::Output> { todo!() } } pub struct Outer; impl std::future::Future for Outer { type Output = Pending; fn poll(self: std::pin::Pin<&mut Self>, _: &mut std::task::Context<'_>) -> std::task::Poll<Self::Output> { todo!() } } pub struct Owner; impl Owner { pub fn load(&self) -> Pending { todo!() } pub fn nested(&self) -> Outer { todo!() } } pub fn load() -> Pending { todo!() }"
        for call in (
            "use crate::defs::Owner; async fn read(owner: Owner) { owner.load().await.verify(); }",
            "use crate::defs::Owner; async fn read(owner: Owner) { owner.nested().await.await.verify(); }",
            "use crate::defs::Owner; async fn read(owner: Owner) { let pending = owner.load(); pending.await.verify(); }",
            "use crate::defs::load; async fn read() { load().await.verify(); }",
        ):
            with self.subTest(call=call):
                self.check_sources(
                    {"defs.rs": definitions, "call.rs": call},
                    "FinalUseApprovalVerifier",
                    "verify",
                    "unresolved",
                )

    def test_unrelated_future_output_does_not_inherit_nested_output(self):
        self.check_sources(
            {
                "defs.rs": "pub struct FinalUseApprovalVerifier; impl FinalUseApprovalVerifier { pub fn verify(&self) {} } pub struct Other; impl Other { pub fn verify(&self) {} } pub struct Owner; impl std::future::Future for Owner { type Output = Other; fn poll(self: std::pin::Pin<&mut Self>, _: &mut std::task::Context<'_>) -> std::task::Poll<Self::Output> { struct Nested; impl std::future::Future for Nested { type Output = FinalUseApprovalVerifier; fn poll(self: std::pin::Pin<&mut Self>, _: &mut std::task::Context<'_>) -> std::task::Poll<Self::Output> { todo!() } } todo!() } }",
                "call.rs": "use crate::defs::Owner; async fn read(owner: Owner) { owner.await.verify(); }",
            },
            "FinalUseApprovalVerifier",
            "verify",
            "false",
        )
