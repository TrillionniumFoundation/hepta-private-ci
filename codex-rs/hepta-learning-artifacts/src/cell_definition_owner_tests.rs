use super::*;
use codex_hepta_types::CellCapabilityProfileV1;
use codex_hepta_types::CellPersistenceClassV1;
use codex_hepta_types::CellRoleV1;
use codex_hepta_types::CellUpdateModeV1;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("id")
}

fn definition(generation: u64) -> CellDefinitionV2 {
    let digest = Digest32::of_bytes(&[generation as u8]);
    CellDefinitionV2 {
        cell_id: id("cell.owner"),
        generation: Generation::new(generation).expect("generation"),
        scope_digest: digest,
        lineage_digest: Digest32::of_bytes(b"lineage"),
        role: CellRoleV1::Representation,
        capability_profile: CellCapabilityProfileV1 {
            role: CellRoleV1::Representation,
            observation_schema_digest: digest,
            output_schema_digest: digest,
            state_schema_digest: digest,
            input_port_digest: digest,
            output_port_digest: digest,
            termination_port_digest: digest,
            owner_module: id("hepta.neuron"),
            persistence_class: CellPersistenceClassV1::Checkpointed,
            update_mode: CellUpdateModeV1::InferenceOnly,
            fallback_role: None,
            objective_digest: digest,
            resource_budget_digest: digest,
            evaluation_profile_digest: digest,
            authority: AuthorityPosture::DENY_ALL,
        },
        parameter_bundle_digest: digest,
        state_schema_digest: digest,
        port_abi_digest: digest,
        owner_module: id("hepta.neuron"),
        objective_digest: digest,
        fallback_role: None,
        evidence_owner: id("observer.owner"),
        authority: AuthorityPosture::DENY_ALL,
    }
}

#[test]
fn definition_publication_is_monotonic_and_replayable() {
    let mut owner = CellDefinitionOwnerV1::new();
    let first = owner
        .publish(definition(/*generation*/ 1))
        .expect("publish");
    assert_eq!(
        first.disposition,
        DefinitionPublicationDispositionV1::Appended
    );
    let replay = owner.publish(definition(/*generation*/ 1)).expect("replay");
    assert_eq!(
        replay.disposition,
        DefinitionPublicationDispositionV1::IdempotentReplay
    );
    owner
        .publish(definition(/*generation*/ 2))
        .expect("successor");
    let restored = CellDefinitionOwnerV1::from_snapshot(owner.snapshot()).expect("reload");
    assert_eq!(
        restored.latest(&id("cell.owner")),
        owner.latest(&id("cell.owner"))
    );
}
