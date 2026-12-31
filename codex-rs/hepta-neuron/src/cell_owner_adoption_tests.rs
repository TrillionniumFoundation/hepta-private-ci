use super::*;
use crate::cell_test_support::*;
use crate::{CellStepEntryV1, commit_cell_step, enter_cell_step, infer_cell, prepare_cell_step};

fn successor(before: &CellDefinitionV1) -> CellDefinitionV1 {
    let mut after = before.clone();
    let generation = checked(before.runtime.generation.next());
    after.bundle_digest = d(&format!("bundle:{}", generation.get()));
    after.native.generation = generation;
    after.native.model_digest = d(&format!("head:{}", generation.get()));
    after.runtime.generation = generation;
    after.runtime.head_digest = after.native.model_digest;
    after.runtime.weights_digest = after.native.model_digest;
    after.runtime.model_manifest_digest = d(&format!("manifest:{}", generation.get()));
    after.runtime.native_config_digest = checked(after.native.digest());
    // Explicit numerical calibration fixture, not an independent qualification.
    after.runtime.calibration.generation = generation;
    after.runtime.calibration.calibration_artifact_digest = d(&format!("calibration:{}", generation.get()));
    after.runtime.calibration.ood_artifact_digest = d(&format!("ood:{}", generation.get()));
    after
}

fn request(owner: &CellPartitionOwnerV1, predecessor: CellDefinitionV1) -> CellDefinitionAdoptionV1 {
    CellDefinitionAdoptionV1 {
        operation_id: id("adopt:head"),
        expected: checked(owner.snapshot(&scope("run1"))),
        successor: successor(&predecessor), predecessor,
    }
}

#[test]
fn successor_cutover_resets_actual_state_and_fences_prepared_old_work() {
    let mut owner = owner(&["run1"]);
    let old = proposal(&mut owner, input("run1"));
    let historical = checked(commit_cell_step(&mut owner, old, /*now_micros*/ 13));
    let mut stale_input = input("run1");
    stale_input.operation_id = id("old-prepared");
    stale_input.monotonic_micros = 14;
    let stale = checked(prepare_cell_step(&definition(), &owner, &Encoder,
        stale_input, /*now_micros*/ 14));
    let request = request(&owner, definition());
    assert!(request.expected.checkpoint.is_some());
    let receipt = checked(owner.admit_successor_and_reset(&request));
    let mut expected = request.expected.clone();
    expected.definition_digest = checked(request.successor.semantic_digest());
    expected.writer_epoch += 1;
    expected.revision += 1;
    expected.checkpoint = None;
    pretty_assertions::assert_eq!(checked(owner.snapshot(&scope("run1"))), expected);
    pretty_assertions::assert_eq!(receipt.discarded_checkpoint(), historical.checkpoint_after);
    pretty_assertions::assert_eq!(receipt.authority(), AuthorityPosture::DENY_ALL);
    pretty_assertions::assert_eq!(checked(owner.admit_successor_and_reset(&request)), receipt);

    let mut model = Model { calls: 0, latency: 20 };
    assert!(infer_cell(stale, &mut owner, &mut model, /*now_micros*/ 15).is_err());
    pretty_assertions::assert_eq!(model.calls, 0);
    let mut next = input("run1");
    next.operation_id = id("new-independent-request");
    next.monotonic_micros = 15;
    assert!(matches!(prepare_cell_step(&definition(), &owner, &Encoder,
        next.clone(), /*now_micros*/ 15), Err(CellExecutionError::IncompatibleBundle)));
    assert!(prepare_cell_step(&request.successor, &owner, &Encoder,
        next, /*now_micros*/ 15).is_ok());
    let replay = checked(enter_cell_step(&definition(), &owner, &Encoder,
        input("run1"), /*now_micros*/ 15));
    match replay {
        CellStepEntryV1::Replayed(value) => pretty_assertions::assert_eq!(*value, historical),
        CellStepEntryV1::Ready(_) => panic!("old committed history was dispatched again"),
    }
}

#[test]
fn successor_cutover_rejects_stale_snapshot_wrong_generation_and_pending_dispatch() {
    let mut owner = owner(&["run1"]);
    let valid = request(&owner, definition());
    let mut stale_revision = valid.clone();
    stale_revision.expected.revision += 1;
    let mut stale_source = valid.clone();
    stale_source.expected.source_frontier = d("other-frontier");
    let mut gap = valid.clone();
    gap.successor = successor(&gap.successor);
    let mut wrong_predecessor = valid.clone();
    wrong_predecessor.predecessor.bundle_digest = d("other-bundle");
    for invalid in [stale_revision, stale_source, gap, wrong_predecessor] {
        assert!(owner.admit_successor_and_reset(&invalid).is_err());
        pretty_assertions::assert_eq!(checked(owner.snapshot(&scope("run1"))), valid.expected);
    }
    let pending = proposal(&mut owner, input("run1"));
    let pending_before = checked(owner.pending_inference(&scope("run1")));
    pretty_assertions::assert_eq!(owner.admit_successor_and_reset(&valid),
        Err(CellExecutionError::InferencePending));
    pretty_assertions::assert_eq!(checked(owner.snapshot(&scope("run1"))), valid.expected);
    pretty_assertions::assert_eq!(checked(owner.pending_inference(&scope("run1"))), pending_before);
    checked(commit_cell_step(&mut owner, pending, /*now_micros*/ 13));
}

#[test]
fn cutover_history_is_bounded_and_cannot_rewind_later_state_or_reuse_operation_ids() {
    let mut owner = checked(CellPartitionOwnerV1::new(
        /*max_partitions*/ 1, /*max_receipts_per_partition*/ 1));
    checked(owner.admit(scope("run1"), &definition(), d("frontier"), /*writer_epoch*/ 1));
    let first = request(&owner, definition());
    let receipt = checked(owner.admit_successor_and_reset(&first));
    let current = checked(owner.snapshot(&scope("run1")));
    let mut conflicting = first.clone();
    conflicting.successor.bundle_digest = d("different-successor");
    pretty_assertions::assert_eq!(owner.admit_successor_and_reset(&conflicting),
        Err(CellExecutionError::OperationConflict));
    let mut colliding = input("run1");
    colliding.operation_id = first.operation_id.clone();
    assert!(matches!(prepare_cell_step(&first.successor, &owner, &Encoder,
        colliding, /*now_micros*/ 15), Err(CellExecutionError::OperationConflict)));
    pretty_assertions::assert_eq!(checked(owner.snapshot(&scope("run1"))), current);

    checked(owner.reset_at_frontier(&scope("run1"), d("new-frontier"), /*writer_epoch*/ 3));
    let later = checked(owner.snapshot(&scope("run1")));
    pretty_assertions::assert_eq!(checked(owner.admit_successor_and_reset(&first)), receipt);
    pretty_assertions::assert_eq!(checked(owner.snapshot(&scope("run1"))), later);
    let mut second = request(&owner, first.successor);
    second.operation_id = id("adopt:later-head");
    pretty_assertions::assert_eq!(owner.admit_successor_and_reset(&second),
        Err(CellExecutionError::CapacityExceeded));
    pretty_assertions::assert_eq!(checked(owner.snapshot(&scope("run1"))), later);
}

#[test]
fn final_host_rejection_can_drop_prepared_cutover_without_semantic_mutation() {
    let mut owner = owner(&["run1"]);
    let transition = request(&owner, definition());
    {
        let prepared = checked(owner.prepare_successor_and_reset(&transition));
        // An external live-owner check rejected before the installation point.
        drop(prepared);
    }
    pretty_assertions::assert_eq!(checked(owner.snapshot(&scope("run1"))), transition.expected);
    pretty_assertions::assert_eq!(checked(owner.acknowledged_definition_adoption(
        &scope("run1"), &transition.operation_id, checked(transition.digest()))), None);
    let receipt = checked(owner.prepare_successor_and_reset(&transition)).commit();
    pretty_assertions::assert_eq!(checked(owner.acknowledged_definition_adoption(
        &scope("run1"), &transition.operation_id, checked(transition.digest()))), Some(receipt));
}
