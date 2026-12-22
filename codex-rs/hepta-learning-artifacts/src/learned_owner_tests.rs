use pretty_assertions::assert_eq;

use super::*;
use codex_hepta_types::CellCapabilityProfileV1;
use codex_hepta_types::CellPersistenceClassV1;
use codex_hepta_types::CellRoleV1;
use codex_hepta_types::CellStepStatusV1;
use codex_hepta_types::CellUpdateModeV1;
use codex_hepta_types::Generation;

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
    let saved_digest = DurableStateOwnerV1::snapshot_digest(&path)
        .expect("snapshot")
        .expect("present");
    let mut fresh_instance =
        DurableLearnedRoleOwnerV1::new(definition.clone(), id("owner.rep"), key.clone())
            .expect("fresh");
    assert!(
        fresh_instance
            .seed_initial_state_persisted(
                &path,
                id("op.rep.reseed"),
                b"foreign-genesis".to_vec(),
                None,
                None,
            )
            .is_err()
    );
    assert_eq!(
        DurableStateOwnerV1::snapshot_digest(&path).expect("unchanged"),
        Some(saved_digest),
    );
    let reopened = DurableLearnedRoleOwnerV1::reopen(
        path.clone(),
        definition.clone(),
        id("owner.rep"),
        key.clone(),
    )
    .expect("reopen");
    assert_eq!(
        reopened.reload(&receipt).expect("reloaded"),
        b"representation-state-v1"
    );
    let mut foreign = definition.clone();
    foreign.cell_id = id("cell.foreign");
    assert!(
        DurableLearnedRoleOwnerV1::reopen(&path, foreign, id("owner.rep"), key.clone(),)
            .is_err()
    );
    let mut next_generation = definition;
    next_generation.generation = Generation::new(2).expect("generation");
    assert!(
        DurableLearnedRoleOwnerV1::reopen(&path, next_generation, id("owner.rep"), key,)
            .is_err()
    );
    let _ = std::fs::remove_file(path);
}
