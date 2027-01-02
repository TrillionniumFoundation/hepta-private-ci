use super::*;
use crate::cell_journal::next_anchor;
use pretty_assertions::assert_eq;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;

// Structural journal tests reuse the parent's captured numeric fixtures.
// They perform original File/witness operations, not worker/native execution.
#[test]
fn source_pair_uses_full_predecessor_across_expiry_shared_suffix_and_reopen() {
    let fixture = Fixture::new();
    let mut specs = partitions(MODEL);
    let mut second = specs[0].clone();
    second.scope = scope("run2");
    specs.push(second);
    let mut journal = checked(CellOwnerJournalV1::open(
        fixture.file("journal"),
        fixture.witness(),
        specs.clone(),
        /*max_records*/ 64,
    ));
    let seed_receipt = seed(&mut journal);
    let seed_snapshot = checked(journal.snapshot(&scope("run1")));
    let seed_anchor = journal.head.fixture_value("seed anchor");
    let seeded = CellWitnessedGaussianSourcePairV1 {
        journal_header_digest: Digest32::of_bytes(&journal.header),
        observed_current_head: seed_anchor,
        current_writer_epoch: seed_snapshot.writer_epoch,
        current_revision: seed_snapshot.revision,
        current: CellGaussianCommittedCheckpointV1 {
            commit_frame_anchor: seed_anchor,
            partition_snapshot: seed_snapshot,
            receipt: seed_receipt.clone(),
        },
        predecessor: None,
    };
    assert_eq!(
        checked(journal.witnessed_gaussian_source_pair(
            &scope("run1"),
            &id("seed"),
            seed_receipt.semantic_digest(),
        )),
        seeded
    );

    let dispatch = checked(journal.admit_gaussian(
        input(
            "expired",
            CellGaussianTransitionV1::Observe(GaussianPairwiseObservationV1::Negative),
        ),
        || 21,
    ));
    let admission = dispatch.admission();
    let expired = checked(journal.record_gaussian_return(
        &scope("run1"),
        &id("expired"),
        admission.semantic_digest(),
        first_return_fixture(admission, /*completed*/ 22),
        /*now_micros*/ 100,
    ));
    assert_eq!(expired.disposition(), CellGaussianDispositionV1::Expired);
    let mut after_expiry = seeded.clone();
    after_expiry.observed_current_head = journal.head.fixture_value("expired head");
    after_expiry.current_revision += 1;
    assert_eq!(
        checked(journal.witnessed_gaussian_source_pair(
            &scope("run1"),
            &id("seed"),
            seed_receipt.semantic_digest(),
        )),
        after_expiry
    );
    assert_eq!(
        journal.witnessed_gaussian_source_pair(
            &scope("run1"),
            &id("expired"),
            expired.semantic_digest(),
        ),
        Err(CellExecutionError::OperationConflict)
    );

    let mut first = input(
        "first",
        CellGaussianTransitionV1::Observe(GaussianPairwiseObservationV1::Negative),
    );
    first.monotonic_micros = 110;
    first.deadline_micros = 200;
    let dispatch = checked(journal.admit_gaussian(first, || 111));
    let admission = dispatch.admission();
    let receipt = checked(journal.record_gaussian_return(
        &scope("run1"),
        &id("first"),
        admission.semantic_digest(),
        first_return_fixture(admission, /*completed*/ 112),
        /*now_micros*/ 113,
    ));
    let snapshot = checked(journal.snapshot(&scope("run1")));
    let commit_anchor = journal.head.fixture_value("first anchor");
    let mut other = input("other-pending", CellGaussianTransitionV1::Seed);
    other.scope = scope("run2");
    other.monotonic_micros = 120;
    other.deadline_micros = 200;
    drop(checked(journal.admit_gaussian(other, || 121)));
    let expected = CellWitnessedGaussianSourcePairV1 {
        journal_header_digest: seeded.journal_header_digest,
        observed_current_head: journal.head.fixture_value("shared head"),
        current_writer_epoch: snapshot.writer_epoch,
        current_revision: snapshot.revision,
        current: CellGaussianCommittedCheckpointV1 {
            commit_frame_anchor: commit_anchor,
            partition_snapshot: snapshot,
            receipt: receipt.clone(),
        },
        predecessor: Some(seeded.current),
    };
    checked(journal.file.seek(SeekFrom::Start(7)));
    let before = (
        journal_bytes(&mut journal),
        checked(journal.witness.current()),
        checked(journal.snapshot(&scope("run1"))),
        checked(journal.pending_gaussian(&scope("run2"))),
    );
    assert_eq!(
        checked(journal.witnessed_gaussian_source_pair(
            &scope("run1"),
            &id("first"),
            receipt.semantic_digest(),
        )),
        expected
    );
    assert_eq!(checked(journal.file.stream_position()), 7);
    assert_eq!(
        journal.witnessed_gaussian_source_pair(
            &scope("run1"),
            &id("seed"),
            seed_receipt.semantic_digest(),
        ),
        Err(CellExecutionError::OperationConflict)
    );
    assert_eq!(
        (
            journal_bytes(&mut journal),
            checked(journal.witness.current()),
            checked(journal.snapshot(&scope("run1"))),
            checked(journal.pending_gaussian(&scope("run2"))),
        ),
        before
    );
    drop(journal);
    let mut journal = checked(CellOwnerJournalV1::open(
        fixture.file("journal"),
        fixture.witness(),
        specs,
        /*max_records*/ 64,
    ));
    assert_eq!(
        checked(journal.witnessed_gaussian_source_pair(
            &scope("run1"),
            &id("first"),
            receipt.semantic_digest(),
        )),
        expected
    );
}

#[test]
fn source_pair_rejects_wrong_identity_definition_pending_and_reset_without_writes() {
    let fixture = Fixture::new();
    let mut journal = open(&fixture);
    let receipt = seed(&mut journal);
    let before = (
        journal_bytes(&mut journal),
        checked(journal.witness.current()),
    );
    assert_eq!(
        journal.witnessed_gaussian_source_pair(
            &scope("run1"),
            &id("absent"),
            receipt.semantic_digest(),
        ),
        Err(CellExecutionError::OperationConflict)
    );
    assert_eq!(
        journal.witnessed_gaussian_source_pair(&scope("run1"), &id("seed"), d("wrong-semantic"),),
        Err(CellExecutionError::OperationConflict)
    );
    let original_definition = journal.specs[0].definition.clone();
    let mut changed = MODEL.to_vec();
    changed[1448] ^= 1;
    journal.specs[0].definition = gaussian_definition(&changed);
    assert_eq!(
        journal.witnessed_gaussian_source_pair(
            &scope("run1"),
            &id("seed"),
            receipt.semantic_digest(),
        ),
        Err(CellExecutionError::IncompatibleBundle)
    );
    journal.specs[0].definition = original_definition;
    assert!(journal.healthy);
    assert_eq!(
        (
            journal_bytes(&mut journal),
            checked(journal.witness.current())
        ),
        before
    );

    let dispatch = checked(journal.admit_gaussian(
        input(
            "pending",
            CellGaussianTransitionV1::Observe(GaussianPairwiseObservationV1::Negative),
        ),
        || 21,
    ));
    let admission = dispatch.admission().clone();
    drop(dispatch);
    drop(journal);
    let mut journal = open(&fixture);
    let before = (
        journal_bytes(&mut journal),
        checked(journal.witness.current()),
    );
    assert_eq!(
        journal.witnessed_gaussian_source_pair(
            &scope("run1"),
            &id("seed"),
            receipt.semantic_digest(),
        ),
        Err(CellExecutionError::InferencePending)
    );
    assert_eq!(
        (
            journal_bytes(&mut journal),
            checked(journal.witness.current())
        ),
        before
    );
    checked(journal.record_gaussian_return_with_cancellation(
        &scope("run1"),
        &id("pending"),
        admission.semantic_digest(),
        first_return_fixture(&admission, /*completed*/ 22),
        /*now_micros*/ 23,
        /*cancelled*/ true,
    ));
    checked(journal.reset_at_frontier(&scope("run1"), d("new-frontier"), /*writer_epoch*/ 2));
    let before = (
        journal_bytes(&mut journal),
        checked(journal.witness.current()),
    );
    assert_eq!(
        journal.witnessed_gaussian_source_pair(
            &scope("run1"),
            &id("seed"),
            receipt.semantic_digest(),
        ),
        Err(CellExecutionError::OperationConflict)
    );
    assert!(journal.healthy);
    assert_eq!(
        (
            journal_bytes(&mut journal),
            checked(journal.witness.current())
        ),
        before
    );
}

#[test]
fn source_pair_replays_corrupt_suffix_restores_cursor_and_fences_without_repair() {
    let fixture = Fixture::new();
    let mut specs = partitions(MODEL);
    let mut other = specs[0].clone();
    other.scope = scope("run2");
    specs.push(other);
    let mut journal = checked(CellOwnerJournalV1::open(
        fixture.file("journal"),
        fixture.witness(),
        specs,
        /*max_records*/ 64,
    ));
    let receipt = seed(&mut journal);
    let mut pending = input("other-pending", CellGaussianTransitionV1::Seed);
    pending.scope = scope("run2");
    drop(checked(journal.admit_gaussian(pending, || 14)));
    let mut bytes = journal_bytes(&mut journal);
    let mut offset = journal.header.len();
    let mut head = None;
    while offset < bytes.len() {
        let size = u32::from_be_bytes(checked(bytes[offset..offset + 4].try_into())) as usize;
        let end = offset + 4 + size + 32;
        if end == bytes.len() {
            bytes[offset + 4] = u8::MAX;
        }
        let anchor = checked(next_anchor(
            &journal.header,
            head,
            &bytes[offset + 4..end - 32],
        ));
        bytes[end - 32..end].copy_from_slice(anchor.checkpoint_digest.as_array());
        head = Some(anchor);
        offset = end;
    }
    checked(journal.file.rewind());
    checked(journal.file.write_all(&bytes));
    checked(journal.file.seek(SeekFrom::Start(9)));
    let witness = checked(journal.witness.current());
    assert_eq!(
        journal.witnessed_gaussian_source_pair(
            &scope("run1"),
            &id("seed"),
            receipt.semantic_digest(),
        ),
        Err(CellExecutionError::JournalCorrupt)
    );
    assert!(!journal.healthy);
    assert_eq!(checked(journal.file.stream_position()), 9);
    assert_eq!(
        (
            journal_bytes(&mut journal),
            checked(journal.witness.current())
        ),
        (bytes, witness)
    );
    assert_eq!(
        journal.reset_at_frontier(
            &scope("run1"),
            d("blocked-after-corruption"),
            /*writer_epoch*/ 2,
        ),
        Err(CellExecutionError::CommitUncertain)
    );
}

#[test]
fn source_pair_rejects_advanced_independent_witness_without_cas_or_repair() {
    let fixture = Fixture::new();
    let mut journal = open(&fixture);
    let receipt = seed(&mut journal);
    let original = journal.head.fixture_value("original head");
    let advanced = JournalAnchor {
        sequence: original.sequence + 1,
        checkpoint_digest: d("independent-new-head"),
    };
    checked(journal.witness.compare_and_swap(Some(original), advanced));
    let bytes = journal_bytes(&mut journal);
    checked(journal.file.seek(SeekFrom::Start(11)));
    assert_eq!(
        journal.witnessed_gaussian_source_pair(
            &scope("run1"),
            &id("seed"),
            receipt.semantic_digest(),
        ),
        Err(CellExecutionError::CommitUncertain)
    );
    assert!(!journal.healthy);
    assert_eq!(checked(journal.file.stream_position()), 11);
    assert_eq!(
        (
            journal_bytes(&mut journal),
            checked(journal.witness.current())
        ),
        (bytes, Some(advanced)),
    );
}
