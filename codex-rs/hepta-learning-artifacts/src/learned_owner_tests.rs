use super::*;
use codex_hepta_types::CellCapabilityProfileV1;
use codex_hepta_types::CellPersistenceClassV1;
use codex_hepta_types::CellRoleV1;
use codex_hepta_types::CellStepStatusV1;
use codex_hepta_types::CellUpdateModeV1;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;

fn d(seed: u8) -> Digest32 {
    Digest32::from_array([seed; 32])
}
fn id(value: &str) -> StableId {
    StableId::new(value).expect("id")
}

fn definition() -> CellDefinitionV2 {
    let role = CellRoleV1::Representation;
    let capability_profile = CellCapabilityProfileV1 {
        role,
        observation_schema_digest: d(1),
        output_schema_digest: d(2),
        state_schema_digest: d(3),
        input_port_digest: d(4),
        output_port_digest: d(5),
        termination_port_digest: d(6),
        owner_module: id("hepta.rep.owner"),
        persistence_class: CellPersistenceClassV1::Checkpointed,
        update_mode: CellUpdateModeV1::InferenceOnly,
        fallback_role: None,
        objective_digest: d(7),
        resource_budget_digest: d(8),
        evaluation_profile_digest: d(9),
        authority: AuthorityPosture::DENY_ALL,
    };
    CellDefinitionV2 {
        cell_id: id("cell.rep.durable"),
        generation: Generation::new(1).expect("gen"),
        scope_digest: d(10),
        lineage_digest: d(11),
        role,
        capability_profile,
        parameter_bundle_digest: d(12),
        state_schema_digest: d(3),
        port_abi_digest: d(13),
        owner_module: id("hepta.rep.owner"),
        objective_digest: d(7),
        fallback_role: None,
        evidence_owner: id("learning.eval.rep"),
        authority: AuthorityPosture::DENY_ALL,
    }
}

#[test]
fn state_owner_commits_reloads_persists_and_reopens() {
    let key = SigningKey::from_bytes(&[7; 32]);
    let definition = definition();
    let mut owner =
        DurableLearnedRoleOwnerV1::new(definition.clone(), id("owner.rep"), key.clone())
            .expect("owner");
    let state = b"representation-state-v1".to_vec();
    let genesis = owner
        .seed_initial_state(id("op.rep.genesis"), b"genesis-state".to_vec(), None, None)
        .expect("genesis");
    let step = CellStepReceiptV1 {
        cell_id: definition.cell_id.clone(),
        generation: definition.generation,
        scope_digest: definition.scope_digest,
        role: definition.role,
        capability_digest: definition.capability_digest().expect("cap"),
        input_frontier_digest: d(20),
        state_predecessor_digest: genesis.state_digest,
        state_successor_digest: Digest32::of_bytes(&state),
        output_digest: d(22),
        uncertainty_ppm: 1,
        ood_ppm: 2,
        resource_receipt_digest: d(23),
        evidence_digest: d(24),
        status: CellStepStatusV1::Accepted,
        authority: AuthorityPosture::DENY_ALL,
    };
    let receipt = owner
        .commit_step(id("op.rep"), &step, state.clone(), None, None)
        .expect("commit");
    assert_eq!(owner.reload(&receipt).expect("reload"), state);
    let path = std::env::temp_dir().join(format!("hepta-role-state-{}", std::process::id()));
    let _ = std::fs::remove_file(&path);
    owner.persist(&path).expect("persist");
    let reopened =
        DurableLearnedRoleOwnerV1::reopen(path.clone(), definition, id("owner.rep"), key)
            .expect("reopen");
    assert_eq!(
        reopened.reload(&receipt).expect("reloaded"),
        b"representation-state-v1"
    );
    let _ = std::fs::remove_file(path);
}

#[test]
fn rollback_keeps_the_immutable_definition_generation_and_schema() {
    let key = SigningKey::from_bytes(&[84; 32]);
    let definition = definition();
    for changed_generation in [false, true] {
        let mut state =
            StateCheckpointOwnerV1::new(id("owner.rep.bound"), key.clone()).expect("state owner");
        let receipt = state
            .commit(
                id("state.other-definition"),
                definition.cell_id.clone(),
                if changed_generation {
                    definition.generation.next().expect("different generation")
                } else {
                    definition.generation
                },
                if changed_generation {
                    definition.state_schema_digest
                } else {
                    Digest32::of_bytes(b"other-state-schema")
                },
                Digest32::ZERO,
                b"other-definition-state".to_vec(),
                None,
                None,
            )
            .expect("valid signed history for another definition binding");
        let root = tempfile::tempdir().expect("private state root");
        let path = root.path().join("state.snapshot");
        DurableStateOwnerV1::persist(&path, &state.snapshot()).expect("persist original history");
        let mut owner = DurableLearnedRoleOwnerV1::reopen(
            &path,
            definition.clone(),
            id("owner.rep.bound"),
            key.clone(),
        )
        .expect("authenticate state history");
        let before = owner.snapshot();
        assert!(owner.reload(&receipt).is_err());
        assert!(owner.rollback(&receipt).is_err());
        assert_eq!(owner.snapshot(), before);
        root.close().expect("remove owned snapshot");
    }
}
