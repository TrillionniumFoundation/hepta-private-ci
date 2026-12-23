use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::CellCapabilityProfileV1;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;

use super::*;
use codex_hepta_types::CellPersistenceClassV1;
use codex_hepta_types::CellRoleV1;
use codex_hepta_types::CellUpdateModeV1;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("id")
}

fn definition(generation: u64) -> CellDefinitionV2 {
    let digest = Digest32::of_bytes(&[generation as u8]);
    CellDefinitionV2 {
        cell_id: id("cell.durable"),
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
        evidence_owner: id("hepta.observer"),
        authority: AuthorityPosture::DENY_ALL,
    }
}

#[test]
fn publication_survives_reopen_and_rejects_tamper() {
    let path = std::env::temp_dir().join(format!(
        "hepta-cell-definition-{}-{}.bin",
        std::process::id(),
        std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .expect("clock")
            .as_nanos()
    ));
    let mut owner = DurableCellDefinitionOwnerV1::open(&path).expect("open");
    owner.publish(definition(1)).expect("publish");
    owner.publish(definition(2)).expect("publish");
    let restored = DurableCellDefinitionOwnerV1::open(&path).expect("reload");
    assert_eq!(restored.head_digest(), owner.head_digest());
    assert_eq!(
        restored.latest(&id("cell.durable")),
        owner.latest(&id("cell.durable"))
    );
    let mut bytes = fs::read(&path).expect("read");
    *bytes.last_mut().expect("bytes") ^= 0x80;
    fs::write(&path, bytes).expect("tamper");
    assert!(DurableCellDefinitionOwnerV1::open(&path).is_err());
    let _ = fs::remove_file(path);
}

#[test]
fn fenced_publication_rejects_stale_registry_head() {
    let path = std::env::temp_dir().join(format!(
        "hepta-cell-definition-fence-{}-{}.bin",
        std::process::id(),
        std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .expect("clock")
            .as_nanos()
    ));
    let mut owner = DurableCellDefinitionOwnerV1::open(&path).expect("open");
    let first = owner
        .publish_if_head(definition(1), Digest32::ZERO)
        .expect("first");
    assert_eq!(first.sequence.get(), 1);
    let stale = owner.publish_if_head(definition(2), Digest32::ZERO);
    assert!(matches!(
        stale,
        Err(DurableDefinitionOwnerError::PredecessorMismatch {
            expected,
            actual
        }) if expected == Digest32::ZERO && actual == owner.head_digest()
    ));
    owner
        .publish_if_head(definition(2), owner.head_digest())
        .expect("successor");
    let _ = fs::remove_file(path);
}
