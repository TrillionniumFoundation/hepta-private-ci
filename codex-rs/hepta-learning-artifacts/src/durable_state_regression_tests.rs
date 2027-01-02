use super::*;
use pretty_assertions::assert_eq;

fn checkpoint() -> StateCheckpointOwnerV1 {
    let owner_id = StableId::new("durable.regression.owner").expect("owner id");
    let signing_key = SigningKey::from_bytes(&[73; 32]);
    let mut owner = StateCheckpointOwnerV1::new(owner_id, signing_key).expect("owner");
    let generation = 1;
    owner
        .commit(
            StableId::new("durable.regression.first").expect("operation"),
            StableId::new("durable.regression.cell").expect("cell"),
            Generation::new(generation).expect("generation"),
            Digest32::of_bytes(b"schema"),
            Digest32::ZERO,
            b"first state".to_vec(),
            /*host_evidence_digest*/ None,
            /*observer_evidence_digest*/ None,
        )
        .expect("commit");
    owner
}

#[test]
fn predecessor_comparison_binds_memory_and_preserves_initial_materialization() {
    let directory = tempfile::tempdir().expect("directory");
    let path = directory.path().join("state.snapshot");
    let original = checkpoint();
    let original_snapshot = original.snapshot();
    assert_eq!(
        DurableStateOwnerV1::expected_predecessor(&path, &original_snapshot).expect("initial"),
        None
    );
    let first_digest = DurableStateOwnerV1::persist(&path, &original_snapshot).expect("first");
    assert_eq!(
        DurableStateOwnerV1::expected_predecessor(&path, &original_snapshot).expect("matching"),
        Some(first_digest)
    );
    let mut successor = original.clone();
    let first = original_snapshot.entries[0].0.clone();
    successor
        .commit(
            StableId::new("durable.regression.second").expect("operation"),
            first.cell_id.clone(),
            first.generation,
            first.state_schema_digest,
            first.state_digest,
            b"second state".to_vec(),
            /*host_evidence_digest*/ None,
            /*observer_evidence_digest*/ None,
        )
        .expect("successor");
    let second_digest =
        DurableStateOwnerV1::persist_if_digest(&path, &successor.snapshot(), Some(first_digest))
            .expect("second");
    let disk_before = fs::read(&path).expect("disk");
    assert!(matches!(
        DurableStateOwnerV1::expected_predecessor(&path, &original_snapshot),
        Err(DurableStateError::PredecessorMismatch {
            expected: Some(expected),
            actual: Some(actual),
        }) if expected == first_digest && actual == second_digest
    ));
    assert_eq!(original.snapshot(), original_snapshot);
    assert_eq!(fs::read(&path).expect("unchanged"), disk_before);
}

#[test]
fn directory_sync_failure_does_not_acknowledge_replaced_state() {
    let directory = tempfile::tempdir().expect("directory");
    let path = directory.path().join("state.snapshot");
    let snapshot = checkpoint().snapshot();
    let result = DurableStateOwnerV1::persist_with_directory_sync(&path, &snapshot, |_| {
        Err(io::Error::other("injected directory sync failure"))
    });
    assert!(matches!(
        result,
        Err(DurableStateError::Indeterminate { snapshot_digest: Some(digest), .. })
            if digest == Digest32::of_bytes(&encode(&snapshot).expect("encoded snapshot"))
    ));
    assert_eq!(
        DurableStateOwnerV1::load(&path).expect("recover bytes"),
        snapshot
    );
}

#[test]
fn oversized_state_file_is_rejected_without_loading_its_payload() {
    let directory = tempfile::tempdir().expect("directory");
    let path = directory.path().join("state.snapshot");
    let file = File::create(&path).expect("file");
    let oversized = MAX_BYTES as u64 + 1;
    file.set_len(oversized).expect("sparse length");
    drop(file);
    assert!(matches!(
        DurableStateOwnerV1::snapshot_digest(&path),
        Err(DurableStateError::TooLarge)
    ));
    assert!(matches!(
        DurableStateOwnerV1::load(&path),
        Err(DurableStateError::TooLarge)
    ));
    assert_eq!(fs::metadata(&path).expect("metadata").len(), oversized);
}
