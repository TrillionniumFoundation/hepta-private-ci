use pretty_assertions::assert_eq;

use super::*;
#[test]
fn snapshot_round_trip_reopens_signed_bytes_and_active_head() {
    let key = SigningKey::from_bytes(&[31; 32]);
    let owner_id = StableId::new("durable.state.owner").expect("id");
    let cell_id = StableId::new("cell.durable").expect("id");
    let mut owner = StateCheckpointOwnerV1::new(owner_id.clone(), key.clone()).expect("owner");
    let receipt = owner
        .commit(
            StableId::new("operation.durable.1").expect("id"),
            cell_id.clone(),
            Generation::new(1).expect("generation"),
            Digest32::of_bytes(b"schema"),
            Digest32::ZERO,
            b"real-state".to_vec(),
            None,
            None,
        )
        .expect("commit");
    let directory =
        std::env::temp_dir().join(format!("hepta-durable-state-{}", std::process::id()));
    std::fs::create_dir_all(&directory).expect("directory");
    let path = directory.join("state.snapshot");
    let digest = DurableStateOwnerV1::persist(&path, &owner.snapshot()).expect("persist");
    assert!(!digest.is_zero());
    let reopened = DurableStateOwnerV1::reopen(&path, owner_id, key).expect("reopen");
    assert_eq!(
        reopened.reload(&cell_id, &receipt).expect("reload"),
        b"real-state"
    );
    std::fs::remove_dir_all(directory).expect("cleanup");
}

#[test]
fn tampering_with_state_bytes_or_tombstone_receipt_is_rejected() {
    let key = SigningKey::from_bytes(&[32; 32]);
    let owner_id = StableId::new("durable.state.owner.tamper").expect("id");
    let cell_id = StableId::new("cell.durable.tamper").expect("id");
    let mut owner = StateCheckpointOwnerV1::new(owner_id.clone(), key.clone()).expect("owner");
    owner
        .commit(
            StableId::new("operation.durable.tamper").expect("id"),
            cell_id.clone(),
            Generation::new(1).expect("generation"),
            Digest32::of_bytes(b"schema"),
            Digest32::ZERO,
            b"state".to_vec(),
            None,
            None,
        )
        .expect("commit");
    owner
        .tombstone(
            cell_id,
            Generation::new(2).expect("generation"),
            Digest32::of_bytes(b"retire"),
        )
        .expect("tombstone");
    let directory =
        std::env::temp_dir().join(format!("hepta-durable-state-tamper-{}", std::process::id()));
    std::fs::create_dir_all(&directory).expect("directory");
    let path = directory.join("state.snapshot");
    DurableStateOwnerV1::persist(&path, &owner.snapshot()).expect("persist");
    let mut bytes = std::fs::read(&path).expect("read");
    let index = bytes.len().saturating_sub(80);
    bytes[index] ^= 1;
    std::fs::write(&path, bytes).expect("tamper");
    assert!(DurableStateOwnerV1::reopen(&path, owner_id, key).is_err());
    std::fs::remove_dir_all(directory).expect("cleanup");
}

#[test]
fn fenced_snapshot_persist_rejects_stale_predecessor() {
    let key = SigningKey::from_bytes(&[34; 32]);
    let owner_id = StableId::new("durable.state.owner.fence").expect("id");
    let cell_id = StableId::new("cell.durable.fence").expect("id");
    let mut owner = StateCheckpointOwnerV1::new(owner_id, key).expect("owner");
    owner
        .commit(
            StableId::new("operation.durable.fence.1").expect("id"),
            cell_id.clone(),
            Generation::new(1).expect("generation"),
            Digest32::of_bytes(b"schema"),
            Digest32::ZERO,
            b"first".to_vec(),
            None,
            None,
        )
        .expect("commit");
    let directory =
        std::env::temp_dir().join(format!("hepta-durable-state-fence-{}", std::process::id()));
    std::fs::create_dir_all(&directory).expect("directory");
    let path = directory.join("state.snapshot");
    let first_digest = DurableStateOwnerV1::persist_if_digest(&path, &owner.snapshot(), None)
        .expect("initial fenced persist");
    assert_eq!(
        DurableStateOwnerV1::snapshot_digest(&path).expect("digest"),
        Some(first_digest)
    );

    let mut successor = owner.clone();
    let first = successor
        .snapshot()
        .entries
        .first()
        .map(|(receipt, _)| receipt.clone())
        .expect("first receipt");
    successor
        .commit(
            StableId::new("operation.durable.fence.2").expect("id"),
            cell_id,
            Generation::new(1).expect("generation"),
            Digest32::of_bytes(b"schema"),
            first.state_digest,
            b"second".to_vec(),
            None,
            None,
        )
        .expect("successor");
    let second_digest = DurableStateOwnerV1::persist_if_digest(
        &path,
        &successor.snapshot(),
        Some(first_digest),
    )
    .expect("successor fenced persist");
    assert_ne!(first_digest, second_digest);

    let stale =
        DurableStateOwnerV1::persist_if_digest(&path, &owner.snapshot(), Some(first_digest));
    assert!(matches!(
        stale,
        Err(DurableStateError::PredecessorMismatch {
            expected: Some(expected),
            actual: Some(actual),
        }) if expected == first_digest && actual == second_digest
    ));
    std::fs::remove_dir_all(directory).expect("cleanup");
}

#[test]
fn snapshot_without_active_head_is_rejected_on_reopen() {
    let key = SigningKey::from_bytes(&[33; 32]);
    let owner_id = StableId::new("durable.state.owner.active-head").expect("id");
    let cell_id = StableId::new("cell.durable.active-head").expect("id");
    let mut owner = StateCheckpointOwnerV1::new(owner_id.clone(), key.clone()).expect("owner");
    owner
        .commit(
            StableId::new("operation.durable.active-head").expect("id"),
            cell_id,
            Generation::new(1).expect("generation"),
            Digest32::of_bytes(b"schema"),
            Digest32::ZERO,
            b"state".to_vec(),
            None,
            None,
        )
        .expect("commit");
    let mut snapshot = owner.snapshot();
    snapshot.active_heads.clear();
    let directory = std::env::temp_dir().join(format!(
        "hepta-durable-state-active-head-{}",
        std::process::id()
    ));
    std::fs::create_dir_all(&directory).expect("directory");
    let path = directory.join("state.snapshot");
    DurableStateOwnerV1::persist(&path, &snapshot).expect("persist");
    assert!(DurableStateOwnerV1::reopen(&path, owner_id, key).is_err());
    std::fs::remove_dir_all(directory).expect("cleanup");
}
