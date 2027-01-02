//! Actual journal-owner boundary over the repository's captured Gaussian frames.
//! This executes no worker and makes no new numerical-provenance claim.

use super::*;
use crate::cell_fence::ParentFenceRecordV1;
use pretty_assertions::assert_eq;

#[path = "cell_gaussian_fence_transition_tests.rs"]
mod transitions;

#[test]
fn committed_gaussian_parent_is_not_an_ordinary_decision_fence_source() {
    let fixture = Fixture::new();
    let mut journal = open(&fixture);
    let receipt = seed(&mut journal);
    assert_eq!(receipt.disposition(), CellGaussianDispositionV1::Committed);
    let expected_snapshot = checked(journal.snapshot(&scope("run1")));
    let original = journal_bytes(&mut journal);
    let original_witness = checked(journal.witness.snapshot_bytes());

    for cold in [false, true] {
        if cold {
            drop(journal);
            journal = open(&fixture);
        }
        assert_eq!(
            checked(journal.gaussian_receipt(
                &scope("run1"),
                receipt.operation_id(),
                receipt.semantic_digest(),
            )),
            Some(receipt.clone()),
        );
        assert_eq!(
            journal.lookup(
                &scope("run1"),
                receipt.operation_id(),
                receipt.semantic_digest(),
            ),
            Err(CellExecutionError::OperationConflict),
        );
        assert_eq!(
            journal.witnessed_checkpoint(
                &scope("run1"),
                receipt.operation_id(),
                receipt.semantic_digest(),
            ),
            Err(CellExecutionError::OperationConflict),
        );

        let snapshot = checked(journal.snapshot(&scope("run1")));
        let checkpoint = snapshot
            .checkpoint
            .as_ref()
            .fixture_value("full Gaussian checkpoint");
        let record = ParentFenceRecordV1 {
            migration_operation_id: id("gaussian-boundary-observation"),
            source_operation_id: receipt.operation_id().clone(),
            source_request_digest: receipt.semantic_digest(),
            source_header_digest: Digest32::of_bytes(&journal.header),
            source_observed_anchor: journal.head.fixture_value("original shared anchor"),
            scope_digest: snapshot.scope.digest(),
            definition_digest: snapshot.definition_digest,
            source_frontier: snapshot.source_frontier,
            writer_epoch: snapshot.writer_epoch,
            revision: snapshot.revision,
            checkpoint_digest: checkpoint.digest(),
            // A nonzero selection placeholder exercises the ordinary checker.
            // It is not a Gaussian target genesis or migration authorization.
            genesis_digest: d("not-a-target-genesis-qualification"),
        };
        let payload = checked(crate::cell_journal::fence_codec::encode(0, &record));
        let anchor = checked(crate::cell_journal::next_anchor(
            &journal.header,
            journal.head,
            &payload,
        ));
        assert_eq!(
            journal
                .owner
                .check_parent_fence(&scope("run1"), &record, anchor),
            Err(CellExecutionError::OperationConflict),
        );
        assert_eq!(checked(journal.snapshot(&scope("run1"))), expected_snapshot);
        assert_eq!(journal_bytes(&mut journal), original);
        assert_eq!(checked(journal.witness.snapshot_bytes()), original_witness);
        assert_eq!(checked(journal.parent_fence_receipt(&scope("run1"))), None);
    }
}
