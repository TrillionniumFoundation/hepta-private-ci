//! Original journal transactions over captured numeric frames; no worker runs.

use super::*;
use crate::cell_gaussian_failure_types::ReturnedGaussianFailureV1;
use pretty_assertions::assert_eq;

fn target() -> CellGaussianFreshSeedTargetV1 {
    let mut model = MODEL.to_vec();
    model[1448] ^= 1;
    CellGaussianFreshSeedTargetV1 {
        partition: CellJournalPartitionV1 {
            scope: scope("fresh-target"),
            definition: gaussian_definition(&model),
            source_frontier: d("target-frontier"),
            writer_epoch: 2,
        },
        objective_digest: d("target-objective"),
    }
}

fn request<W: AnchorWitnessStore>(
    journal: &CellOwnerJournalV1<W, CellGaussianKernelV1>,
    receipt: &CellGaussianReceiptV1,
) -> CellGaussianSourceFenceRequestV1 {
    let target = target();
    let plan = checked(journal.prepare_gaussian_fresh_seed(
        &scope("run1"),
        receipt.operation_id(),
        receipt.semantic_digest(),
        id("fresh-seed-selection"),
        target.clone(),
    ));
    assert_eq!(plan.target(), &target);
    CellGaussianSourceFenceRequestV1 {
        scope: scope("run1"),
        source_operation_id: receipt.operation_id().clone(),
        source_request_digest: receipt.semantic_digest(),
        migration_operation_id: id("fresh-seed-selection"),
        target,
        expected_plan_digest: plan.identity(),
    }
}

#[test]
fn typed_gaussian_fence_survives_cold_replay_without_transferring_state() {
    let fixture = Fixture::new();
    let mut journal = open(&fixture);
    let seeded = seed(&mut journal);
    let selection = request(&journal, &seeded);
    let snapshot = checked(journal.snapshot(&scope("run1")));
    let checkpoint = snapshot
        .checkpoint
        .as_ref()
        .fixture_value("original full state");
    let (plan, receipt) = checked(journal.fence_gaussian_fresh_seed(selection.clone()));
    assert_eq!(plan.identity(), selection.expected_plan_digest);
    assert_eq!(receipt.source.checkpoint_digest, checkpoint.digest());
    assert_eq!(
        receipt.source.complete_model_digest,
        Digest32::of_bytes(MODEL)
    );
    assert_ne!(
        receipt.target.complete_model_digest,
        receipt.source.complete_model_digest
    );
    assert_eq!(
        receipt.authority,
        codex_hepta_types::AuthorityPosture::DENY_ALL
    );
    let original = journal_bytes(&mut journal);
    let witness = checked(journal.witness.snapshot_bytes());
    for cold in [false, true] {
        if cold {
            drop(journal);
            journal = open(&fixture);
        }
        assert_eq!(checked(journal.snapshot(&scope("run1"))), snapshot);
        assert_eq!(
            checked(journal.gaussian_source_fence_receipt(&scope("run1"))),
            Some(receipt.clone())
        );
        assert_eq!(
            checked(journal.fence_gaussian_fresh_seed(selection.clone())),
            (plan.clone(), receipt.clone())
        );
        assert_eq!(
            journal.require_writable(&scope("run1")),
            Err(CellExecutionError::PartitionFenced)
        );
        assert_eq!(
            journal.parent_fence_receipt(&scope("run1")),
            Err(CellExecutionError::OperationConflict)
        );
        assert_eq!(
            journal.lookup(
                &scope("run1"),
                seeded.operation_id(),
                seeded.semantic_digest()
            ),
            Err(CellExecutionError::OperationConflict)
        );
        assert!(matches!(
            journal.admit_gaussian(
                input(
                    "blocked-observe",
                    CellGaussianTransitionV1::Observe(GaussianPairwiseObservationV1::Negative)
                ),
                || 21
            ),
            Err(CellExecutionError::PartitionFenced)
        ));
        assert_eq!(
            journal.reset_at_frontier(&scope("run1"), d("withdrawn-frontier"), 3),
            Err(CellExecutionError::PartitionFenced)
        );
        assert_eq!(
            journal.owner.install_genesis(&[checkpoint.clone()]),
            Err(CellExecutionError::PartitionFenced)
        );
        assert_eq!(
            checked(journal.witnessed_gaussian_checkpoint(
                &scope("run1"),
                seeded.operation_id(),
                seeded.semantic_digest()
            ))
            .partition_snapshot,
            snapshot
        );
        assert_eq!(journal_bytes(&mut journal), original);
        assert_eq!(checked(journal.witness.snapshot_bytes()), witness);
    }
}

#[test]
fn gaussian_fence_binds_target_material_and_source_frontier_without_effects() {
    let fixture = Fixture::new();
    let mut journal = open(&fixture);
    let seeded = seed(&mut journal);
    let selection = request(&journal, &seeded);
    let before = journal_bytes(&mut journal);
    let witness = checked(journal.witness.snapshot_bytes());
    for which in 0..9 {
        let mut altered = selection.clone();
        match which {
            0 => altered.target.partition.definition = gaussian_definition(MODEL),
            1 => altered.target.partition.source_frontier = d("other-target-frontier"),
            2 => altered.target.partition.writer_epoch += 1,
            3 => altered.target.objective_digest = d("other-target-objective"),
            4 => altered.target.partition.scope = scope("run1"),
            5 => altered.target.partition.scope.principal_digest = d("other-principal"),
            6 => {
                altered.target.partition.definition.runtime.weights_digest =
                    d("forged-model-binding")
            }
            7 => altered.migration_operation_id = id("changed-selection"),
            8 => altered.expected_plan_digest = Digest32::ZERO,
            _ => unreachable!(),
        }
        assert!(
            journal.fence_gaussian_fresh_seed(altered).is_err(),
            "target mutation {which}"
        );
        assert_eq!(journal_bytes(&mut journal), before);
        assert_eq!(checked(journal.witness.snapshot_bytes()), witness);
        assert_eq!(
            checked(journal.gaussian_source_fence_receipt(&scope("run1"))),
            None
        );
        checked(journal.require_writable(&scope("run1")));
    }
    checked(journal.reset_at_frontier(&scope("run1"), d("withdrawn-frontier"), 2));
    let after_reset = journal_bytes(&mut journal);
    assert_eq!(
        journal.fence_gaussian_fresh_seed(selection),
        Err(CellExecutionError::CommitConflict)
    );
    assert_eq!(journal_bytes(&mut journal), after_reset);
    assert_eq!(checked(journal.snapshot(&scope("run1"))).checkpoint, None);
}

#[test]
fn gaussian_source_export_refuses_pending_and_superseded_checkpoints() {
    let fixture = Fixture::new();
    let mut journal = open(&fixture);
    assert_eq!(
        journal.witnessed_gaussian_checkpoint(&scope("run1"), &id("seed"), d("none")),
        Err(CellExecutionError::CommitConflict)
    );
    let seeded = seed(&mut journal);
    let selection = request(&journal, &seeded);
    let dispatch = checked(journal.admit_gaussian(
        input(
            "first",
            CellGaussianTransitionV1::Observe(GaussianPairwiseObservationV1::Negative),
        ),
        || 21,
    ));
    let admission = dispatch.admission().clone();
    let pending_bytes = journal_bytes(&mut journal);
    assert_eq!(
        journal.fence_gaussian_fresh_seed(selection.clone()),
        Err(CellExecutionError::InferencePending)
    );
    assert_eq!(journal_bytes(&mut journal), pending_bytes);
    let committed = checked(journal.record_gaussian_return(
        &scope("run1"),
        &id("first"),
        admission.semantic_digest(),
        first_return_fixture(&admission, 22),
        23,
    ));
    let current_bytes = journal_bytes(&mut journal);
    assert_eq!(
        journal.witnessed_gaussian_checkpoint(
            &scope("run1"),
            seeded.operation_id(),
            seeded.semantic_digest()
        ),
        Err(CellExecutionError::CommitConflict)
    );
    assert_eq!(
        journal.fence_gaussian_fresh_seed(selection),
        Err(CellExecutionError::CommitConflict)
    );
    assert_eq!(journal_bytes(&mut journal), current_bytes);
    checked(journal.witnessed_gaussian_checkpoint(
        &scope("run1"),
        committed.operation_id(),
        committed.semantic_digest(),
    ));
}

#[test]
fn noncommitting_gaussian_terminals_cannot_be_exported_as_source_state() {
    for terminal in 0..3 {
        let fixture = Fixture::new();
        let mut journal = open(&fixture);
        let seeded = seed(&mut journal);
        let dispatch = checked(journal.admit_gaussian(
            input(
                "terminal",
                CellGaussianTransitionV1::Observe(GaussianPairwiseObservationV1::Negative),
            ),
            || 21,
        ));
        let admission = dispatch.admission().clone();
        if terminal == 2 {
            checked(journal.record_gaussian_failure(
                &scope("run1"),
                &id("terminal"),
                admission.semantic_digest(),
                ReturnedGaussianFailureV1 {
                    observation: CellGaussianWorkerFailureReadbackV1 {
                        invocation_digest: admission.invocation_digest(),
                        request_digest: Digest32::of_bytes(admission.request().as_bytes()),
                        worker_digest: d("fixture-worker"),
                        archive_digest: d("fixture-static-archive"),
                        completed_at_micros: 22,
                        cost: CellGaussianWorkerCostV1 {
                            elapsed_micros: 1,
                            cpu_micros: None,
                            peak_resident_bytes: None,
                        },
                        child_pid: 17,
                        termination: CellGaussianChildTerminationV1::UnixSignal(4),
                        reason: CellGaussianFailureReasonV1::ChildExit,
                        cleanup_signal_sent: false,
                        stdout_prefix: vec![].into_boxed_slice(),
                        stderr_prefix: vec![].into_boxed_slice(),
                    },
                },
                23,
            ));
        } else {
            let receipt = checked(journal.record_gaussian_return_with_cancellation(
                &scope("run1"),
                &id("terminal"),
                admission.semantic_digest(),
                first_return_fixture(&admission, 22),
                if terminal == 0 { 100 } else { 23 },
                terminal == 1,
            ));
            assert_eq!(
                receipt.disposition(),
                if terminal == 0 {
                    CellGaussianDispositionV1::Expired
                } else {
                    CellGaussianDispositionV1::Cancelled
                }
            );
        }
        drop(journal);
        let mut journal = open(&fixture);
        let bytes = journal_bytes(&mut journal);
        assert!(
            journal
                .witnessed_gaussian_checkpoint(
                    &scope("run1"),
                    &id("terminal"),
                    admission.semantic_digest()
                )
                .is_err()
        );
        checked(journal.witnessed_gaussian_checkpoint(
            &scope("run1"),
            seeded.operation_id(),
            seeded.semantic_digest(),
        ));
        assert_eq!(journal_bytes(&mut journal), bytes);
    }
}

#[test]
fn gaussian_source_fence_keeps_capacity_and_uncertain_witness_boundaries() {
    let fixture = Fixture::new();
    let mut journal = checked(CellOwnerJournalV1::open(
        fixture.file("journal"),
        fixture.witness(),
        partitions(MODEL),
        2,
    ));
    let seeded = seed(&mut journal);
    let selection = request(&journal, &seeded);
    let bytes = journal_bytes(&mut journal);
    assert_eq!(
        journal.fence_gaussian_fresh_seed(selection),
        Err(CellExecutionError::CapacityExceeded)
    );
    assert_eq!(journal_bytes(&mut journal), bytes);
    checked(journal.require_writable(&scope("run1")));

    let fixture = Fixture::new();
    let fail = Arc::new(AtomicBool::new(false));
    let witness = FailOnce {
        inner: fixture.witness(),
        fail: Arc::clone(&fail),
    };
    let mut journal = checked(CellOwnerJournalV1::open(
        fixture.file("journal"),
        witness,
        partitions(MODEL),
        64,
    ));
    let seeded = seed(&mut journal);
    let selection = request(&journal, &seeded);
    fail.store(true, Ordering::SeqCst);
    assert_eq!(
        journal.fence_gaussian_fresh_seed(selection.clone()),
        Err(CellExecutionError::CommitUncertain)
    );
    assert_eq!(
        journal.require_writable(&scope("run1")),
        Err(CellExecutionError::CommitUncertain)
    );
    checked(journal.recover());
    let original = checked(journal.gaussian_source_fence_receipt(&scope("run1")))
        .fixture_value("original recovered source fence");
    let bytes = journal_bytes(&mut journal);
    assert_eq!(
        checked(journal.fence_gaussian_fresh_seed(selection.clone())).1,
        original
    );
    assert_eq!(journal_bytes(&mut journal), bytes);
    drop(journal);
    let mut journal = open(&fixture);
    assert_eq!(
        checked(journal.fence_gaussian_fresh_seed(selection)).1,
        original
    );
    assert_eq!(
        journal.require_writable(&scope("run1")),
        Err(CellExecutionError::PartitionFenced)
    );
}

#[test]
fn gaussian_fence_codec_rejects_wrong_source_domain_model_and_policy() {
    let fixture = Fixture::new();
    let mut journal = open(&fixture);
    let seeded = seed(&mut journal);
    let selected = checked(journal.prepare_gaussian_fresh_seed(
        &scope("run1"),
        seeded.operation_id(),
        seeded.semantic_digest(),
        id("codec-selection"),
        target(),
    ));
    let original = journal_bytes(&mut journal);
    for which in 0..7 {
        let mut record = selected.record.clone();
        match which {
            0 => record.source.request_digest = d("ordinary-or-wrong-request"),
            1 => record.source.complete_model_digest = d("other-complete-model"),
            2 => record.source.source_frontier = d("withdrawn-source"),
            3 => record.source.observed_anchor.sequence += 1,
            _ => {}
        }
        let mut payload = checked(crate::cell_journal::gaussian_fence_codec::encode(
            0, &record,
        ));
        match which {
            4 => payload[0] = 6,
            5 => {
                let index = payload.len() - 169;
                payload[index] = 2;
            }
            6 => payload.push(0),
            _ => {}
        }
        let anchor = checked(crate::cell_journal::next_anchor(
            &journal.header,
            journal.head,
            &payload,
        ));
        let frame = crate::cell_journal::FrameContext {
            header: &journal.header,
            previous: journal.head,
            anchor,
        };
        assert_eq!(
            crate::cell_journal::apply_frame(
                &payload,
                &journal.specs,
                &mut journal.owner,
                &frame,
                None
            ),
            Err(CellExecutionError::JournalCorrupt),
            "record mutation {which}"
        );
        checked(journal.require_writable(&scope("run1")));
        assert_eq!(journal_bytes(&mut journal), original);
    }
}
