//! Structural failure records only; no child or native computation is executed.

use super::*;
use crate::cell_gaussian_failure_types::ReturnedGaussianFailureV1;
use pretty_assertions::assert_eq;

fn failure<K: CellKernelV1>(
    admission: &CellGaussianAdmissionV1<K>,
    completed_at_micros: u64,
) -> ReturnedGaussianFailureV1 {
    ReturnedGaussianFailureV1 {
        observation: CellGaussianWorkerFailureReadbackV1 {
            invocation_digest: admission.invocation_digest(),
            request_digest: Digest32::of_bytes(admission.request().as_bytes()),
            worker_digest: d("fixture-worker"),
            archive_digest: d("fixture-static-archive"),
            completed_at_micros,
            cost: CellGaussianWorkerCostV1 {
                elapsed_micros: 1,
                cpu_micros: None,
                peak_resident_bytes: None,
            },
            child_pid: 17,
            termination: CellGaussianChildTerminationV1::UnixSignal(4),
            reason: CellGaussianFailureReasonV1::ChildExit,
            cleanup_signal_sent: false,
            stdout_prefix: vec![1, 2, 3].into_boxed_slice(),
            stderr_prefix: b"structural fixture, not an observed child"
                .to_vec()
                .into_boxed_slice(),
        },
    }
}

#[test]
fn failed_observe_keeps_full_checkpoint_and_reopens_without_dispatch() {
    let fixture = Fixture::new();
    let mut journal = open(&fixture);
    let seeded = seed(&mut journal);
    let before = checked(journal.snapshot(&scope("run1")));
    let dispatch = checked(journal.admit_gaussian(
        input(
            "failed-observe",
            CellGaussianTransitionV1::Observe(GaussianPairwiseObservationV1::Negative),
        ),
        || 21,
    ));
    let admission = dispatch.admission().clone();
    drop(dispatch);
    let returned = failure(&admission, 22);
    let receipt = checked(journal.record_gaussian_failure(
        &scope("run1"),
        &id("failed-observe"),
        admission.semantic_digest(),
        returned.clone(),
        /*now_micros*/ 101,
    ));
    // Even after D, this is only failure cost: no numerical state or authority.
    assert_eq!(receipt.observation(), &returned.observation);
    assert_eq!(
        receipt.authority(),
        codex_hepta_types::AuthorityPosture::DENY_ALL
    );
    assert_eq!(receipt.cost().cpu_micros, None);
    assert_eq!(receipt.cost().peak_resident_bytes, None);
    assert_eq!(receipt.checkpoint_before(), receipt.checkpoint_after());
    let after = checked(journal.snapshot(&scope("run1")));
    assert_eq!(after.checkpoint, before.checkpoint);
    assert_eq!(after.revision, before.revision + 1);
    assert_eq!(checked(journal.pending_gaussian(&scope("run1"))), None);
    assert_eq!(
        journal.lookup(
            &scope("run1"),
            &id("failed-observe"),
            admission.semantic_digest(),
        ),
        Err(CellExecutionError::OperationConflict)
    );
    drop(journal);
    let mut journal = open(&fixture);
    assert_eq!(checked(journal.snapshot(&scope("run1"))), after);
    assert_eq!(
        checked(journal.gaussian_failure_receipt(
            &scope("run1"),
            &id("failed-observe"),
            admission.semantic_digest(),
        )),
        Some(receipt)
    );
    assert_eq!(
        checked(journal.gaussian_receipt(&scope("run1"), &id("seed"), seeded.semantic_digest(),)),
        Some(seeded)
    );
    assert!(matches!(
        journal.admit_gaussian(
            input(
                "failed-observe",
                CellGaussianTransitionV1::Observe(GaussianPairwiseObservationV1::Negative)
            ),
            || 23,
        ),
        Err(CellExecutionError::OperationAlreadyCommitted)
    ));
}

#[test]
fn malformed_failure_preserves_original_pending_reserve_and_journal_bytes() {
    let fixture = Fixture::new();
    let mut journal = open(&fixture);
    let dispatch = checked(
        journal.admit_gaussian(input("failed-seed", CellGaussianTransitionV1::Seed), || 11),
    );
    let admission = dispatch.admission().clone();
    drop(dispatch);
    let before = journal_bytes(&mut journal);
    let snapshot = checked(journal.snapshot(&scope("run1")));
    let original = failure(&admission, 12);
    for which in 0..6 {
        let mut returned = original.clone();
        match which {
            0 => returned.observation.child_pid = 0,
            1 => returned.observation.termination = CellGaussianChildTerminationV1::UnixSignal(0),
            2 => returned.observation.invocation_digest = d("wrong-original-invocation"),
            3 => returned.observation.termination = CellGaussianChildTerminationV1::ExitCode(0),
            4 => {
                returned.observation.stdout_prefix =
                    vec![0; GAUSSIAN_PAIRWISE_FRAME_BYTES_V1 + 2].into_boxed_slice()
            }
            5 => returned.observation.completed_at_micros = 10,
            _ => unreachable!(),
        }
        assert!(
            journal
                .record_gaussian_failure(
                    &scope("run1"),
                    &id("failed-seed"),
                    admission.semantic_digest(),
                    returned,
                    /*now_micros*/ 13,
                )
                .is_err()
        );
        assert_eq!(journal_bytes(&mut journal), before);
        assert_eq!(checked(journal.snapshot(&scope("run1"))), snapshot);
        assert_eq!(
            checked(journal.pending_gaussian(&scope("run1"))),
            Some(admission.clone())
        );
    }
    assert_eq!(
        checked(journal.gaussian_failure_receipt(
            &scope("run1"),
            &id("failed-seed"),
            admission.semantic_digest(),
        )),
        None
    );
}

#[test]
fn failed_terminal_lost_witness_ack_recovers_exact_cost_without_worker() {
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
        /*max_records*/ 64,
    ));
    let dispatch = checked(
        journal.admit_gaussian(input("failed-seed", CellGaussianTransitionV1::Seed), || 11),
    );
    let admission = dispatch.admission().clone();
    drop(dispatch);
    let returned = failure(&admission, 12);
    fail.store(true, Ordering::SeqCst);
    assert_eq!(
        journal.record_gaussian_failure(
            &scope("run1"),
            &id("failed-seed"),
            admission.semantic_digest(),
            returned.clone(),
            /*now_micros*/ 13,
        ),
        Err(CellExecutionError::CommitUncertain)
    );
    checked(journal.recover());
    let receipt = checked(journal.gaussian_failure_receipt(
        &scope("run1"),
        &id("failed-seed"),
        admission.semantic_digest(),
    ))
    .fixture_value("recovered exact original failure");
    assert_eq!(receipt.observation(), &returned.observation);
    assert_eq!(checked(journal.pending_gaussian(&scope("run1"))), None);
    assert!(matches!(
        journal.admit_gaussian(input("failed-seed", CellGaussianTransitionV1::Seed), || 14,),
        Err(CellExecutionError::OperationAlreadyCommitted)
    ));
    let expected = checked(journal.snapshot(&scope("run1")));
    drop(journal);
    let journal = open(&fixture);
    assert_eq!(checked(journal.snapshot(&scope("run1"))), expected);
    assert_eq!(
        checked(journal.gaussian_failure_receipt(
            &scope("run1"),
            &id("failed-seed"),
            admission.semantic_digest(),
        )),
        Some(receipt)
    );
}

#[test]
fn failed_terminal_uses_the_original_two_record_capacity_and_blocks_new_admission() {
    let fixture = Fixture::new();
    let mut journal = checked(CellOwnerJournalV1::open(
        fixture.file("journal"),
        fixture.witness(),
        partitions(MODEL),
        /*max_records*/ 2,
    ));
    let dispatch = checked(
        journal.admit_gaussian(input("failed-seed", CellGaussianTransitionV1::Seed), || 11),
    );
    let admission = dispatch.admission().clone();
    drop(dispatch);
    let _receipt = checked(journal.record_gaussian_failure(
        &scope("run1"),
        &id("failed-seed"),
        admission.semantic_digest(),
        failure(&admission, 12),
        /*now_micros*/ 13,
    ));
    let before = journal_bytes(&mut journal);
    let snapshot = checked(journal.snapshot(&scope("run1")));
    assert!(matches!(
        journal.admit_gaussian(
            input("independent-new-seed", CellGaussianTransitionV1::Seed),
            || 14,
        ),
        Err(CellExecutionError::CapacityExceeded)
    ));
    assert_eq!(journal_bytes(&mut journal), before);
    assert_eq!(checked(journal.snapshot(&scope("run1"))), snapshot);
}
