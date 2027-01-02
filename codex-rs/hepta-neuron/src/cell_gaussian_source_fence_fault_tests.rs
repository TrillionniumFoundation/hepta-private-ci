use super::*;
use pretty_assertions::assert_eq;
use std::fs;

struct LostFenceAck {
    inner: FileAnchorWitnessStore,
    fail: bool,
    apply_before_failure: bool,
}

impl AnchorWitnessStore for LostFenceAck {
    fn current(&self) -> Result<Option<JournalAnchor>, WitnessStoreError> {
        self.inner.current()
    }

    fn compare_and_swap(
        &mut self,
        expected: Option<JournalAnchor>,
        next: JournalAnchor,
    ) -> Result<(), WitnessStoreError> {
        if self.fail {
            self.fail = false;
            if self.apply_before_failure {
                self.inner.compare_and_swap(expected, next)?;
            }
            return Err(WitnessStoreError::Unavailable);
        }
        self.inner.compare_and_swap(expected, next)
    }
}

#[test]
fn gaussian_fence_complete_lost_ack_recovers_without_another_record() {
    for apply_before_failure in [false, true] {
        let fixture = Fixture::new();
        let witness = LostFenceAck {
            inner: fixture.witness(),
            fail: false,
            apply_before_failure,
        };
        let mut journal = checked(CellOwnerJournalV1::open(
            fixture.file("journal"),
            witness,
            partitions(MODEL),
            /*max_records*/ 64,
        ));
        let source = seed(&mut journal);
        let request = freeze_request(&journal, &source);
        let snapshot = checked(journal.snapshot(&scope("run1")));
        journal.witness.fail = true;
        assert_eq!(
            journal.fence_gaussian_source(request.clone()),
            Err(CellExecutionError::CommitUncertain)
        );
        assert!(!journal.healthy);
        assert_eq!(
            journal.fence_gaussian_source(request.clone()),
            Err(CellExecutionError::CommitUncertain)
        );
        let complete = journal_bytes(&mut journal);
        checked(journal.recover());
        let receipt = checked(journal.fence_gaussian_source(request.clone()));
        assert_eq!(
            checked(journal.witness.current()),
            Some(receipt.fence_frame_anchor)
        );
        assert_eq!(journal_bytes(&mut journal), complete);
        assert_eq!(checked(journal.snapshot(&scope("run1"))), snapshot);
        drop(journal);
        let mut reopened = open(&fixture);
        assert_eq!(checked(reopened.fence_gaussian_source(request)), receipt);
        assert_eq!(journal_bytes(&mut reopened), complete);
        assert_eq!(checked(reopened.snapshot(&scope("run1"))), snapshot);
    }
}

#[test]
fn gaussian_fence_torn_tail_recovery_distinguishes_acknowledged_history() {
    for acknowledged in [false, true] {
        let fixture = Fixture::new();
        let witness = LostFenceAck {
            inner: fixture.witness(),
            fail: false,
            apply_before_failure: false,
        };
        let mut journal = checked(CellOwnerJournalV1::open(
            fixture.file("journal"),
            witness,
            partitions(MODEL),
            /*max_records*/ 64,
        ));
        let source = seed(&mut journal);
        let request = freeze_request(&journal, &source);
        let prefix = journal_bytes(&mut journal);
        let snapshot = checked(journal.snapshot(&scope("run1")));
        journal.witness.fail = !acknowledged;
        let result = journal.fence_gaussian_source(request.clone());
        if acknowledged {
            assert!(result.is_ok());
        } else {
            assert_eq!(result, Err(CellExecutionError::CommitUncertain));
        }
        let complete = journal_bytes(&mut journal);
        drop(journal);
        let truncated = &complete[..complete.len() - 1];
        checked(fs::write(fixture.0.join("journal"), truncated));
        let witness_before = checked(fs::read(fixture.0.join("witness")));
        let reopened = CellOwnerJournalV1::open(
            fixture.file("journal"),
            fixture.witness(),
            partitions(MODEL),
            /*max_records*/ 64,
        );
        if acknowledged {
            assert!(matches!(
                reopened,
                Err(CellExecutionError::AcknowledgedHistoryMissing)
            ));
            assert_eq!(checked(fs::read(fixture.0.join("journal"))), truncated);
            assert_eq!(checked(fs::read(fixture.0.join("witness"))), witness_before);
        } else {
            let mut reopened = checked(reopened);
            assert_eq!(journal_bytes(&mut reopened), prefix);
            assert_eq!(checked(reopened.snapshot(&scope("run1"))), snapshot);
            assert_eq!(
                checked(reopened.gaussian_source_fence_receipt(&scope("run1"))),
                None
            );
            checked(reopened.require_writable(&scope("run1")));
            assert_eq!(checked(fs::read(fixture.0.join("witness"))), witness_before);
            checked(reopened.fence_gaussian_source(request));
        }
    }
}

#[test]
fn gaussian_fence_replay_validates_original_source_even_with_a_recomputed_chain() {
    let fixture = Fixture::new();
    let mut journal = open(&fixture);
    let source = seed(&mut journal);
    let request = freeze_request(&journal, &source);
    let prefix = journal_bytes(&mut journal);
    let header = journal.header.clone();
    for field in 0..4 {
        let mut changed = request.clone();
        match field {
            0 => changed.expected_source.revision += 1,
            1 => changed.expected_source.journal_header_digest = d("other-header"),
            2 => changed.expected_source.observed_anchor.checkpoint_digest = d("other-prefix"),
            3 => changed.expected_source.checkpoint_digest = d("other-checkpoint"),
            _ => unreachable!(),
        }
        let payload = checked(crate::cell_journal::gaussian_fence_codec::encode(
            /*index*/ 0, &changed,
        ));
        let anchor = checked(crate::cell_journal::next_anchor(
            &header,
            Some(request.expected_source.observed_anchor),
            &payload,
        ));
        let mut bytes = prefix.clone();
        bytes.extend_from_slice(&(payload.len() as u32).to_be_bytes());
        bytes.extend_from_slice(&payload);
        bytes.extend_from_slice(anchor.checkpoint_digest.as_array());
        let copy = Fixture::new();
        checked(fs::write(copy.0.join("journal"), &bytes));
        let witness = copy.witness();
        let witness_before = checked(fs::read(copy.0.join("witness")));
        assert!(matches!(
            CellOwnerJournalV1::open(
                copy.file("journal"),
                witness,
                partitions(MODEL),
                /*max_records*/ 64
            ),
            Err(CellExecutionError::JournalCorrupt),
        ));
        assert_eq!(checked(fs::read(copy.0.join("journal"))), bytes);
        assert_eq!(checked(fs::read(copy.0.join("witness"))), witness_before);
    }
}
