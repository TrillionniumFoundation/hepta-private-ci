//! Original state-history controls retained as source; no filesystem or host
//! durability is established by the in-memory snapshot reconstruction here.

use super::*;
use pretty_assertions::assert_eq;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("id")
}

#[test]
fn idempotent_state_operation_cannot_change_attestation_or_predecessor() {
    let key = SigningKey::from_bytes(&[53; 32]);
    let mut owner = StateCheckpointOwnerV1::new(id("state.owner.idempotent"), key).expect("owner");
    let cell = id("cell.idempotent");
    let operation = id("operation.idempotent");
    let generation = Generation::new(/*value*/ 1).expect("generation");
    let schema = Digest32::of_bytes(b"schema");
    let host = Some(Digest32::of_bytes(b"host.one"));
    let observer = Some(Digest32::of_bytes(b"observer.one"));
    let first = owner
        .commit(
            operation.clone(),
            cell.clone(),
            generation,
            schema,
            Digest32::ZERO,
            b"state".to_vec(),
            host,
            observer,
        )
        .expect("first commit");
    assert_eq!(
        owner
            .commit(
                operation.clone(),
                cell.clone(),
                generation,
                schema,
                Digest32::ZERO,
                b"state".to_vec(),
                host,
                observer,
            )
            .expect("identical retry"),
        first
    );
    for (predecessor, new_host, new_observer) in [
        (Digest32::of_bytes(b"foreign"), host, observer),
        (
            Digest32::ZERO,
            Some(Digest32::of_bytes(b"host.other")),
            observer,
        ),
        (
            Digest32::ZERO,
            host,
            Some(Digest32::of_bytes(b"observer.other")),
        ),
    ] {
        assert_eq!(
            owner.commit(
                operation.clone(),
                cell.clone(),
                generation,
                schema,
                predecessor,
                b"state".to_vec(),
                new_host,
                new_observer,
            ),
            Err(ProductionOwnerError::StateConflict(cell.clone()))
        );
    }
}

#[test]
fn tombstone_rejects_signed_historical_reload_and_rollback_after_reopen() {
    let key = SigningKey::from_bytes(&[54; 32]);
    let owner_id = id("state.owner.terminal");
    let cell = id("cell.terminal");
    let mut owner = StateCheckpointOwnerV1::new(owner_id.clone(), key.clone()).expect("owner");
    let first = owner
        .commit(
            id("operation.terminal"),
            cell.clone(),
            Generation::new(/*value*/ 2).expect("generation"),
            Digest32::of_bytes(b"schema"),
            Digest32::ZERO,
            b"state".to_vec(),
            /*host_evidence_digest*/ None,
            /*observer_evidence_digest*/ None,
        )
        .expect("first commit");
    assert!(matches!(
        owner.tombstone(
            cell.clone(),
            Generation::new(/*value*/ 1).expect("generation"),
            Digest32::of_bytes(b"retire")
        ),
        Err(ProductionOwnerError::StateConflict(_))
    ));
    owner
        .tombstone(
            cell.clone(),
            Generation::new(/*value*/ 3).expect("generation"),
            Digest32::of_bytes(b"retire"),
        )
        .expect("tombstone");
    assert_eq!(
        owner.reload(&cell, &first),
        Err(ProductionOwnerError::StateTombstoned(cell.clone()))
    );
    assert_eq!(
        owner.rollback(&cell, &first),
        Err(ProductionOwnerError::StateTombstoned(cell.clone()))
    );
    let mut reopened = StateCheckpointOwnerV1::from_snapshot(owner.snapshot(), owner_id, key)
        .expect("reopen tombstoned");
    assert_eq!(
        reopened.reload(&cell, &first),
        Err(ProductionOwnerError::StateTombstoned(cell.clone()))
    );
    assert_eq!(
        reopened.rollback(&cell, &first),
        Err(ProductionOwnerError::StateTombstoned(cell))
    );
}

#[test]
fn reopen_rejects_signed_history_gap_or_duplicate_head() {
    let key = SigningKey::from_bytes(&[55; 32]);
    let owner_id = id("state.owner.chain");
    let cell = id("cell.chain");
    let schema = Digest32::of_bytes(b"schema");
    let generation = Generation::new(/*value*/ 1).expect("generation");
    let mut owner = StateCheckpointOwnerV1::new(owner_id.clone(), key.clone()).expect("owner");
    let first = owner
        .commit(
            id("operation.chain.1"),
            cell.clone(),
            generation,
            schema,
            Digest32::ZERO,
            b"state.first".to_vec(),
            /*host_evidence_digest*/ None,
            /*observer_evidence_digest*/ None,
        )
        .expect("first");
    owner
        .commit(
            id("operation.chain.2"),
            cell,
            generation,
            schema,
            first.state_digest,
            b"state.second".to_vec(),
            /*host_evidence_digest*/ None,
            /*observer_evidence_digest*/ None,
        )
        .expect("second");
    let mut gap = owner.snapshot();
    gap.entries.remove(/*index*/ 0);
    assert!(StateCheckpointOwnerV1::from_snapshot(gap, owner_id.clone(), key.clone()).is_err());
    let mut duplicate = owner.snapshot();
    duplicate
        .active_heads
        .push(duplicate.active_heads[0].clone());
    assert!(
        StateCheckpointOwnerV1::from_snapshot(duplicate, owner_id.clone(), key.clone()).is_err()
    );
    let mut reordered = owner.snapshot();
    reordered.entries.reverse();
    assert!(StateCheckpointOwnerV1::from_snapshot(reordered, owner_id, key).is_err());
}

#[test]
fn byte_identical_state_cannot_downgrade_the_signed_generation() {
    let key = SigningKey::from_bytes(&[56; 32]);
    let owner_id = id("state.owner.generation-fence");
    let cell = id("cell.generation-fence");
    let schema = Digest32::of_bytes(b"schema");
    let mut owner = StateCheckpointOwnerV1::new(owner_id.clone(), key.clone()).expect("owner");
    let gen1 = Generation::new(1).expect("generation");
    let gen2 = Generation::new(2).expect("generation");
    let first = owner
        .commit(
            id("operation.generation.1"),
            cell.clone(),
            gen1,
            schema,
            Digest32::ZERO,
            b"unchanged".to_vec(),
            None,
            None,
        )
        .expect("first");
    let second = owner
        .commit(
            id("operation.generation.2"),
            cell.clone(),
            gen2,
            schema,
            first.state_digest,
            b"unchanged".to_vec(),
            None,
            None,
        )
        .expect("second");
    assert_eq!(second.state_digest, first.state_digest);
    owner
        .rollback(&cell, &first)
        .expect("rollback to old state");
    assert_eq!(
        owner.commit(
            id("operation.generation.downgrade"),
            cell.clone(),
            gen1,
            schema,
            first.state_digest,
            b"changed".to_vec(),
            None,
            None,
        ),
        Err(ProductionOwnerError::StateConflict(cell.clone()))
    );
    owner
        .commit(
            id("operation.generation.3"),
            cell.clone(),
            gen2,
            schema,
            first.state_digest,
            b"changed".to_vec(),
            None,
            None,
        )
        .expect("current generation");
    StateCheckpointOwnerV1::from_snapshot(owner.snapshot(), owner_id, key)
        .expect("signed generation monotonicity survives reopen");
}

#[test]
fn reopen_rejects_a_validly_signed_generation_downgrade() {
    let key = SigningKey::from_bytes(&[57; 32]);
    let owner_id = id("state.owner.signed-generation-downgrade");
    let cell = id("cell.signed-generation-downgrade");
    let schema = Digest32::of_bytes(b"schema");
    let gen1 = Generation::new(1).expect("generation");
    let gen2 = Generation::new(2).expect("generation");
    let mut owner = StateCheckpointOwnerV1::new(owner_id.clone(), key.clone()).expect("owner");
    let first = owner
        .commit(
            id("operation.signed-generation.1"),
            cell.clone(),
            gen1,
            schema,
            Digest32::ZERO,
            b"unchanged".to_vec(),
            None,
            None,
        )
        .expect("first");
    let second = owner
        .commit(
            id("operation.signed-generation.2"),
            cell.clone(),
            gen2,
            schema,
            first.state_digest,
            b"unchanged".to_vec(),
            None,
            None,
        )
        .expect("second");
    assert_eq!(first.state_digest, second.state_digest);
    owner
        .commit(
            id("operation.signed-generation.3"),
            cell,
            gen2,
            schema,
            second.state_digest,
            b"changed".to_vec(),
            None,
            None,
        )
        .expect("third");

    let mut snapshot = owner.snapshot();
    StateCheckpointOwnerV1::from_snapshot(snapshot.clone(), owner_id.clone(), key.clone())
        .expect("unmodified signed history reopens");
    let receipt = &mut snapshot.entries[2].0;
    assert_eq!(receipt.generation, gen2);
    assert_eq!(receipt.predecessor_state_digest, first.state_digest);
    receipt.generation = gen1;
    receipt.receipt_digest = receipt.content_digest();
    receipt.signature = key.sign(&receipt.signing_bytes()).to_bytes();
    assert_eq!(receipt.verify(&key.verifying_key()), Ok(()));

    assert!(matches!(
        StateCheckpointOwnerV1::from_snapshot(snapshot, owner_id, key),
        Err(ProductionOwnerError::InvalidReceipt)
    ));
}

#[test]
fn rejected_first_commit_does_not_create_a_ghost_cell() {
    let key = SigningKey::from_bytes(&[57; 32]);
    let cell = id("cell.never-committed");
    let mut owner = StateCheckpointOwnerV1::new(id("state.owner.ghost"), key).expect("owner");
    assert_eq!(
        owner.commit(
            id("operation.rejected"),
            cell.clone(),
            Generation::new(1).expect("generation"),
            Digest32::of_bytes(b"schema"),
            Digest32::of_bytes(b"missing-parent"),
            b"state".to_vec(),
            None,
            None,
        ),
        Err(ProductionOwnerError::StateConflict(cell.clone()))
    );
    assert!(owner.snapshot().entries.is_empty());
    assert!(owner.snapshot().active_heads.is_empty());
    assert_eq!(
        owner.tombstone(
            cell.clone(),
            Generation::new(1).expect("generation"),
            Digest32::of_bytes(b"reason"),
        ),
        Err(ProductionOwnerError::StateNotFound(cell))
    );
}

#[test]
fn serving_reload_requires_current_state_and_current_generation() {
    let key = SigningKey::from_bytes(&[58; 32]);
    let cell = id("cell.active-only");
    let schema = Digest32::of_bytes(b"schema");
    let gen1 = Generation::new(1).expect("generation");
    let gen2 = Generation::new(2).expect("generation");
    let mut owner = StateCheckpointOwnerV1::new(id("state.owner.active-only"), key).expect("owner");
    let first = owner
        .commit(
            id("operation.active.1"),
            cell.clone(),
            gen1,
            schema,
            Digest32::ZERO,
            b"first".to_vec(),
            None,
            None,
        )
        .expect("first");
    let second = owner
        .commit(
            id("operation.active.2"),
            cell.clone(),
            gen1,
            schema,
            first.state_digest,
            b"second".to_vec(),
            None,
            None,
        )
        .expect("second");
    assert_eq!(
        owner.reload_active(&cell, &second).expect("current"),
        b"second"
    );
    assert_eq!(
        owner.reload_active(&cell, &first),
        Err(ProductionOwnerError::StateConflict(cell.clone()))
    );
    owner.rollback(&cell, &first).expect("rollback");
    assert_eq!(
        owner.reload_active(&cell, &first).expect("rollback head"),
        b"first"
    );
    let third = owner
        .commit(
            id("operation.active.3"),
            cell.clone(),
            gen2,
            schema,
            first.state_digest,
            b"first".to_vec(),
            None,
            None,
        )
        .expect("same bytes next generation");
    assert_eq!(
        owner.reload_active(&cell, &third).expect("latest gen"),
        b"first"
    );
    assert_eq!(
        owner.reload_active(&cell, &first),
        Err(ProductionOwnerError::StateConflict(cell))
    );
}
