//! Real file/witness lifecycle fixtures; imported numeric frames are structural
//! inputs only. These tests never invoke a model or a native worker.

use super::*;
use pretty_assertions::assert_eq;

fn freeze_request<W: AnchorWitnessStore>(
    journal: &CellOwnerJournalV1<W, CellGaussianKernelV1>,
    source: &CellGaussianReceiptV1,
) -> CellGaussianSourceFenceRequestV1 {
    CellGaussianSourceFenceRequestV1 {
        scope: scope("run1"),
        source_operation_id: source.operation_id().clone(),
        source_semantic_digest: source.semantic_digest(),
        migration_operation_id: id("migration"),
        expected_source: checked(journal.gaussian_source_fence_binding(
            &scope("run1"),
            source.operation_id(),
            source.semantic_digest(),
        )),
        proposal_digest: d("opaque-migration-proposal"),
    }
}

#[test]
fn gaussian_fence_cold_retry_preserves_full_source_and_blocks_mutation() {
    let fixture = Fixture::new();
    let mut journal = open(&fixture);
    let source = seed(&mut journal);
    let snapshot = checked(journal.snapshot(&scope("run1")));
    let request = freeze_request(&journal, &source);
    assert_eq!(
        journal.lookup(
            &scope("run1"),
            source.operation_id(),
            source.semantic_digest()
        ),
        Err(CellExecutionError::OperationConflict),
    );
    let receipt = checked(journal.fence_gaussian_source(request.clone()));
    assert_eq!(receipt.request, request);
    assert_eq!(
        receipt.fence_frame_anchor.sequence,
        request.expected_source.observed_anchor.sequence + 1
    );
    assert_eq!(
        receipt.authority(),
        codex_hepta_types::AuthorityPosture::DENY_ALL
    );
    assert_eq!(checked(journal.snapshot(&scope("run1"))), snapshot);
    let original = journal_bytes(&mut journal);
    for _ in 0..2 {
        assert_eq!(
            checked(journal.fence_gaussian_source(request.clone())),
            receipt
        );
        assert_eq!(
            checked(journal.gaussian_source_fence_receipt(&scope("run1"))),
            Some(receipt.clone())
        );
        assert_eq!(checked(journal.parent_fence_receipt(&scope("run1"))), None);
        assert_eq!(
            journal.gaussian_source_fence_binding(
                &scope("run1"),
                source.operation_id(),
                source.semantic_digest()
            ),
            Err(CellExecutionError::PartitionFenced),
        );
        assert_eq!(
            checked(journal.gaussian_receipt(
                &scope("run1"),
                source.operation_id(),
                source.semantic_digest()
            )),
            Some(source.clone())
        );
        assert_eq!(
            journal.require_writable(&scope("run1")),
            Err(CellExecutionError::PartitionFenced)
        );
        assert_eq!(
            journal.reset_at_frontier(&scope("run1"), d("new-source"), /*writer_epoch*/ 2),
            Err(CellExecutionError::PartitionFenced),
        );
        assert!(matches!(
            journal.admit_gaussian(input("later", CellGaussianTransitionV1::Seed), || 30),
            Err(CellExecutionError::PartitionFenced),
        ));
        let mut conflict = request.clone();
        conflict.proposal_digest = d("different-proposal");
        assert_eq!(
            journal.fence_gaussian_source(conflict),
            Err(CellExecutionError::OperationConflict)
        );
        assert_eq!(journal_bytes(&mut journal), original);
        drop(journal);
        journal = open(&fixture);
        assert_eq!(checked(journal.snapshot(&scope("run1"))), snapshot);
    }
    let advanced = JournalAnchor {
        sequence: receipt.fence_frame_anchor.sequence + 1,
        checkpoint_digest: d("independent-witness-advanced"),
    };
    checked(
        journal
            .witness
            .compare_and_swap(Some(receipt.fence_frame_anchor), advanced),
    );
    assert_eq!(
        journal.gaussian_source_fence_receipt(&scope("run1")),
        Err(CellExecutionError::CommitUncertain)
    );
    assert_eq!(
        journal.fence_gaussian_source(request),
        Err(CellExecutionError::CommitUncertain)
    );
    assert_eq!(journal_bytes(&mut journal), original);
}

#[test]
fn gaussian_fence_rechecks_every_expected_source_claim_before_append() {
    let fixture = Fixture::new();
    let mut journal = open(&fixture);
    let source = seed(&mut journal);
    let request = freeze_request(&journal, &source);
    let original = journal_bytes(&mut journal);
    let snapshot = checked(journal.snapshot(&scope("run1")));
    for field in 0..10 {
        let mut changed = request.clone();
        let expected = match field {
            0 => {
                changed.expected_source.journal_header_digest = d("wrong-header");
                CellExecutionError::CommitConflict
            }
            1 => {
                changed.expected_source.observed_anchor.sequence += 1;
                CellExecutionError::CommitConflict
            }
            2 => {
                changed.expected_source.observed_anchor.checkpoint_digest = d("wrong-anchor");
                CellExecutionError::CommitConflict
            }
            3 => {
                changed.expected_source.definition_digest = d("wrong-definition");
                CellExecutionError::CommitConflict
            }
            4 => {
                changed.expected_source.source_frontier = d("wrong-frontier");
                CellExecutionError::CommitConflict
            }
            5 => {
                changed.expected_source.writer_epoch += 1;
                CellExecutionError::CommitConflict
            }
            6 => {
                changed.expected_source.revision += 1;
                CellExecutionError::CommitConflict
            }
            7 => {
                changed.expected_source.checkpoint_digest = d("wrong-checkpoint");
                CellExecutionError::CommitConflict
            }
            8 => {
                changed.source_semantic_digest = d("wrong-semantics");
                CellExecutionError::OperationConflict
            }
            9 => {
                changed.proposal_digest = Digest32::ZERO;
                CellExecutionError::InvalidInput
            }
            _ => unreachable!(),
        };
        assert_eq!(journal.fence_gaussian_source(changed), Err(expected));
        assert_eq!(journal_bytes(&mut journal), original);
        assert_eq!(checked(journal.snapshot(&scope("run1"))), snapshot);
    }
    let ordinary_fixture = Fixture::new();
    let mut ordinary = ordinary_fixture.open();
    let ordinary_before = journal_bytes(&mut ordinary);
    assert_eq!(
        ordinary.gaussian_source_fence_binding(
            &scope("run1"),
            source.operation_id(),
            source.semantic_digest()
        ),
        Err(CellExecutionError::IncompatibleBundle),
    );
    assert_eq!(journal_bytes(&mut ordinary), ordinary_before);
}

#[test]
fn gaussian_fence_pending_and_noncommitted_receipts_cannot_replace_current_source() {
    for cancelled in [false, true] {
        let fixture = Fixture::new();
        let mut journal = open(&fixture);
        let source = seed(&mut journal);
        let stale = freeze_request(&journal, &source);
        let before = checked(journal.snapshot(&scope("run1")));
        let dispatch = checked(journal.admit_gaussian(
            input(
                "late",
                CellGaussianTransitionV1::Observe(GaussianPairwiseObservationV1::Negative),
            ),
            || 21,
        ));
        let admission = dispatch.admission();
        assert_eq!(
            journal.gaussian_source_fence_binding(
                &scope("run1"),
                source.operation_id(),
                source.semantic_digest()
            ),
            Err(CellExecutionError::InferencePending),
        );
        let mut pending_claim = stale.clone();
        pending_claim.expected_source.observed_anchor = journal.head.fixture_value("pending head");
        assert_eq!(
            journal.fence_gaussian_source(pending_claim),
            Err(CellExecutionError::InferencePending)
        );
        let late = checked(journal.record_gaussian_return_with_cancellation(
            &scope("run1"),
            &id("late"),
            admission.semantic_digest(),
            first_return_fixture(admission, /*completed*/ 22),
            /*now_micros*/ 100,
            cancelled,
        ));
        let after = checked(journal.snapshot(&scope("run1")));
        assert_eq!(after.checkpoint, before.checkpoint);
        assert_eq!(after.revision, before.revision + 1);
        assert_eq!(
            journal.gaussian_source_fence_binding(
                &scope("run1"),
                late.operation_id(),
                late.semantic_digest()
            ),
            Err(CellExecutionError::CommitConflict),
        );
        assert_eq!(
            journal.fence_gaussian_source(stale),
            Err(CellExecutionError::CommitConflict)
        );
        let request = freeze_request(&journal, &source);
        assert_eq!(request.expected_source.revision, after.revision);
        checked(journal.fence_gaussian_source(request));
        drop(journal);
        let journal = open(&fixture);
        assert_eq!(checked(journal.snapshot(&scope("run1"))), after);
    }
}

#[test]
fn gaussian_fence_shared_reservation_and_other_partition_progress_remain_original() {
    for max_records in [4, 64] {
        let fixture = Fixture::new();
        let mut specs = partitions(MODEL);
        let mut second = specs[0].clone();
        second.scope = scope("run2");
        specs.push(second);
        let mut journal = checked(CellOwnerJournalV1::open(
            fixture.file("journal"),
            fixture.witness(),
            specs,
            max_records,
        ));
        let source = seed(&mut journal);
        let stale = freeze_request(&journal, &source);
        let mut other = input("other-seed", CellGaussianTransitionV1::Seed);
        other.scope = scope("run2");
        let dispatch = checked(journal.admit_gaussian(other, || 11));
        let admission = dispatch.admission();
        assert_eq!(
            journal.fence_gaussian_source(stale),
            Err(CellExecutionError::CommitConflict)
        );
        let request = freeze_request(&journal, &source);
        let before = journal_bytes(&mut journal);
        let fenced = if max_records == 4 {
            assert_eq!(
                journal.fence_gaussian_source(request),
                Err(CellExecutionError::CapacityExceeded)
            );
            assert_eq!(journal_bytes(&mut journal), before);
            None
        } else {
            Some(checked(journal.fence_gaussian_source(request)))
        };
        checked(journal.record_gaussian_return(
            &scope("run2"),
            &id("other-seed"),
            admission.semantic_digest(),
            returned(admission, SEED, /*completed*/ 12),
            /*now_micros*/ 13,
        ));
        checked(journal.require_writable(&scope("run2")));
        if let Some(receipt) = fenced {
            let after_other = journal_bytes(&mut journal);
            assert_eq!(
                checked(journal.fence_gaussian_source(receipt.request.clone())),
                receipt
            );
            assert_eq!(journal_bytes(&mut journal), after_other);
        }
    }
}

#[path = "cell_gaussian_source_fence_fault_tests.rs"]
mod faults;
