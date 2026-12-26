//! Cell RunStart data fixture using the existing Current seven-owner fixture.
use super::*;

/// Binding-consistent data fixture only; it is not independently authenticated
/// or a substitute for AgentdState's real RunStart currentness checks.
pub(super) fn run_record(
    value: &Fixture,
    agent_id: &str,
) -> codex_hepta_learning_ledger::RunStartRecordV1 {
    use codex_hepta_learning_ledger::*;
    let admitted = codex_hepta_objective::admit_and_compile_objective_v1(
        &value.inputs.objective_envelope,
        &value.inputs.objective_profile,
        &value.inputs.objective_context,
    )
    .expect("objective admission");
    let compiled = admitted.compile_result.as_ref().expect("compiled objective");
    let protocol = codex_hepta_objective::encode_objective_function_v1(
        compiled,
        &value.inputs.objective_envelope,
        &value.inputs.objective_profile,
        &admitted.receipt,
    )
    .expect("canonical ObjectiveFunctionV1");
    let now = wall_clock_ms().expect("clock");
    let mut scope = b"hepta:agentd:signed-objective:v1\0".to_vec();
    scope.extend_from_slice(agent_id.as_bytes());
    RunStartRecordV1 {
        authentication: RunStartAuthenticationV1 {
            issuer_id: id("issuer.objective"),
            key_epoch: 1,
            message_id: id("message.cell"),
            sequence: 1,
            expires_at_ms: now + 60_000,
            scope_digest: Digest32::of_bytes(&scope),
            signed_body_digest: digest("signed-cell-body"),
            signature: [7; 64],
        },
        admission: RunStartAdmissionBindingV1 {
            profile_id: value.inputs.objective_profile.profile_id.clone(),
            profile_revision: value.inputs.objective_profile.profile_revision.get(),
            profile_digest: value.inputs.objective_profile.digest().expect("profile"),
            supplied_source_digest: digest("supplied-cell-source"),
            intent_digest: digest("cell-intent"),
            admitted_source_digest: digest("admitted-cell-source"),
            observed_at_unix_micros: now * 1000,
            deadline_unix_micros: (now + 60_000) * 1000,
            authority: codex_hepta_types::AuthorityPosture::DENY_ALL,
        },
        disposition: RunStartObjectiveDispositionV1::Compiled,
        snapshot: RunStartSnapshotV1 {
            run_id: value.request.run_id.clone(),
            objective_digest: value.request.snapshot.objective_digest(),
            hard_constraint_digest: digest("hard"),
            preference_state_digest: digest("preference"),
            model_tuple_digest: digest("model"),
            prompt_registry_digest: digest("prompt"),
            artifact_set_digest: digest("artifact"),
            authority_epoch: value.request.snapshot.authority_epoch(),
            generation: value.request.snapshot.body_generation().get(),
            fence_digest: digest("fence"),
        },
        runtime_body_digest: digest("body"),
        objective_semantic_bytes:
            codex_hepta_objective::canonical_native_objective_semantic_bytes_v1(&compiled.objective),
        objective_function_v1_digest: protocol.protocol_digest(),
        objective_function_v1_bytes: protocol.canonical_bytes().to_vec(),
    }
}
