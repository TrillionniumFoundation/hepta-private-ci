use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::CellCapabilityProfileV1;
use codex_hepta_types::CellPersistenceClassV1;
use codex_hepta_types::CellRoleV1;
use codex_hepta_types::CellUpdateModeV1;
use codex_hepta_types::Generation;

use super::*;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;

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
fn stale_owner_cannot_publish_or_replay_over_a_newer_file() {
    let directory = tempfile::tempdir().expect("directory");
    let path = directory.path().join("definition.snapshot");
    let mut original = DurableCellDefinitionOwnerV1::open(&path).expect("open");
    original
        .publish(definition(/*generation*/ 1))
        .expect("first");
    let mut stale = DurableCellDefinitionOwnerV1::open(&path).expect("second owner");
    let stale_snapshot = stale.snapshot();
    original
        .publish(definition(/*generation*/ 2))
        .expect("second");
    let disk_before = fs::read(&path).expect("disk");
    let latest_snapshot = original.snapshot();

    assert!(matches!(
        stale.publish(definition(/*generation*/ 3)),
        Err(DurableDefinitionOwnerError::PredecessorMismatch { .. })
    ));
    assert!(matches!(
        stale.publish_if_head(definition(/*generation*/ 1), stale_snapshot.head_digest),
        Err(DurableDefinitionOwnerError::PredecessorMismatch { .. })
    ));
    assert_eq!(stale.snapshot(), stale_snapshot);
    assert_eq!(fs::read(&path).expect("unchanged"), disk_before);
    assert_eq!(
        DurableCellDefinitionOwnerV1::open(&path)
            .expect("reopen")
            .snapshot(),
        latest_snapshot
    );
}

#[test]
fn directory_sync_failure_is_indeterminate_after_real_replacement() {
    let directory = tempfile::tempdir().expect("directory");
    let path = directory.path().join("definition.snapshot");
    let original = DurableCellDefinitionOwnerV1::open(&path).expect("open");
    let original_snapshot = original.snapshot();
    let mut candidate = original.owner.clone();
    candidate
        .publish(definition(/*generation*/ 1))
        .expect("candidate");
    let result = persist_snapshot_with_sync(&path, &candidate, |_| {
        Err(std::io::Error::other("injected directory sync failure"))
    });
    assert!(matches!(
        result,
        Err(DurableDefinitionOwnerError::Indeterminate(_))
    ));
    assert_eq!(original.snapshot(), original_snapshot);
    assert_eq!(
        DurableCellDefinitionOwnerV1::open(&path)
            .expect("reopen")
            .snapshot(),
        candidate.snapshot()
    );
}

#[test]
fn replay_resynchronizes_current_definition_without_appending_or_changing_bytes() {
    let directory = tempfile::tempdir().expect("directory");
    let path = directory.path().join("definition.snapshot");
    let mut owner = DurableCellDefinitionOwnerV1::open(&path).expect("open");
    let value = definition(/*generation*/ 1);
    let appended = owner.publish(value.clone()).expect("first publication");
    assert_eq!(
        appended.disposition,
        DefinitionPublicationDispositionV1::Appended
    );
    let before = fs::read(&path).expect("complete snapshot bytes");
    let snapshot = owner.snapshot();
    let replay = owner.publish(value).expect("durable replay");
    assert_ne!(
        replay.disposition,
        DefinitionPublicationDispositionV1::Appended
    );
    assert_eq!(replay.sequence, appended.sequence);
    assert_eq!(owner.snapshot(), snapshot);
    assert_eq!(
        fs::read(&path).expect("unchanged complete snapshot"),
        before
    );
    assert_eq!(
        DurableCellDefinitionOwnerV1::open(&path)
            .expect("reopen")
            .snapshot(),
        snapshot
    );
}

#[test]
fn oversized_definition_file_is_rejected_without_loading_its_payload() {
    let directory = tempfile::tempdir().expect("directory");
    let path = directory.path().join("definition.snapshot");
    let file = File::create(&path).expect("file");
    file.set_len(MAX_FILE_BYTES + 1).expect("sparse length");
    drop(file);
    assert!(matches!(
        DurableCellDefinitionOwnerV1::open(&path),
        Err(DurableDefinitionOwnerError::InvalidSnapshot(_))
    ));
    assert_eq!(
        fs::metadata(&path).expect("metadata").len(),
        MAX_FILE_BYTES + 1
    );
}
