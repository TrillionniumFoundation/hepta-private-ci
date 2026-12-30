use super::parent_fence::freeze_request;
use super::*;
use pretty_assertions::assert_eq;

struct LostAcknowledgement<W> {
    inner: W,
    fail: bool,
    apply_before_failure: bool,
}

impl<W: AnchorWitnessStore> AnchorWitnessStore for LostAcknowledgement<W> {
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
fn complete_fence_recovers_whether_witness_ack_was_applied_or_lost() {
    for apply_before_failure in [false, true] {
        let source = Source::new();
        let request = freeze_request(&source);
        let chosen = checked(source.prepare(children()));
        let old_head = checked(source.journal.head.ok_or("source head"));
        let snapshot = checked(source.journal.snapshot(&source.spec.scope));
        drop(source.journal);
        let witness = LostAcknowledgement {
            inner: source.fixture.witness(),
            fail: true,
            apply_before_failure,
        };
        let mut journal = checked(CellOwnerJournalV1::open(
            source.fixture.file("source"),
            witness,
            vec![source.spec.clone()],
            /*max_records*/ 64,
        ));
        assert_eq!(
            journal.fence_split_genesis(request.clone()),
            Err(CellExecutionError::CommitUncertain)
        );
        assert!(!journal.healthy);
        assert_eq!(
            journal.require_writable(&source.spec.scope),
            Err(CellExecutionError::CommitUncertain)
        );
        assert_eq!(
            journal.fence_split_genesis(request.clone()),
            Err(CellExecutionError::CommitUncertain)
        );
        let bytes = checked(crate::journal_lock::snapshot_bytes(&mut journal.file));
        let actual_witness = checked(journal.witness.current());
        assert_eq!(
            actual_witness.map(|anchor| anchor.sequence),
            Some(old_head.sequence + u64::from(apply_before_failure))
        );
        checked(journal.recover());
        assert_eq!(checked(journal.snapshot(&source.spec.scope)), snapshot);
        assert_eq!(
            journal.require_writable(&source.spec.scope),
            Err(CellExecutionError::PartitionFenced)
        );
        let frozen = checked(journal.fence_split_genesis(request.clone()));
        assert_eq!(frozen.0, chosen);
        assert_eq!(frozen.1.fence_frame_anchor.sequence, old_head.sequence + 1);
        assert_eq!(
            checked(journal.witness.current()),
            Some(frozen.1.fence_frame_anchor)
        );
        assert_eq!(
            checked(crate::journal_lock::snapshot_bytes(&mut journal.file)),
            bytes
        );
        drop(journal);
        let mut reopened = checked(TraceJournal::open(
            source.fixture.file("source"),
            source.fixture.witness(),
            vec![source.spec.clone()],
            /*max_records*/ 64,
        ));
        assert_eq!(checked(reopened.fence_split_genesis(request)), frozen);
        assert_eq!(
            checked(crate::journal_lock::snapshot_bytes(&mut reopened.file)),
            bytes
        );
        assert_eq!(source.model.0, 3);
        assert_eq!(source.encoder.0.borrow().len(), 3);
    }
}

#[test]
fn only_unacknowledged_incomplete_fence_tails_can_recover_as_writable() {
    for cut in ["size", "payload", "digest"] {
        let mut source = Source::new();
        let request = freeze_request(&source);
        let chosen = checked(source.prepare(children()));
        let prefix = checked(crate::journal_lock::snapshot_bytes(
            &mut source.journal.file,
        ));
        let old_head = source.journal.head;
        let snapshot = checked(source.journal.snapshot(&source.spec.scope));
        drop(source.journal);
        let witness = LostAcknowledgement {
            inner: source.fixture.witness(),
            fail: true,
            apply_before_failure: false,
        };
        let mut journal = checked(CellOwnerJournalV1::open(
            source.fixture.file("source"),
            witness,
            vec![source.spec.clone()],
            /*max_records*/ 64,
        ));
        assert_eq!(
            journal.fence_split_genesis(request.clone()),
            Err(CellExecutionError::CommitUncertain)
        );
        assert_eq!(checked(journal.witness.current()), old_head);
        let bytes = checked(crate::journal_lock::snapshot_bytes(&mut journal.file));
        drop(journal);
        let end = match cut {
            "size" => prefix.len() + 2,
            "payload" => prefix.len() + 9,
            "digest" => bytes.len() - 1,
            _ => panic!("unknown cut"),
        };
        checked(fs::write(source.fixture.0.join("source"), &bytes[..end]));
        let witness_before = checked(fs::read(source.fixture.0.join("witness")));
        let mut recovered = checked(TraceJournal::open(
            source.fixture.file("source"),
            source.fixture.witness(),
            vec![source.spec.clone()],
            /*max_records*/ 64,
        ));
        assert_eq!(
            checked(crate::journal_lock::snapshot_bytes(&mut recovered.file)),
            prefix
        );
        assert_eq!(checked(recovered.witness.snapshot_bytes()), witness_before);
        assert_eq!(recovered.head, old_head);
        assert_eq!(checked(recovered.snapshot(&source.spec.scope)), snapshot);
        assert_eq!(
            checked(recovered.parent_fence_receipt(&source.spec.scope)),
            None
        );
        checked(recovered.require_writable(&source.spec.scope));
        let frozen = checked(recovered.fence_split_genesis(request));
        assert_eq!(frozen.0, chosen);
        assert_eq!(
            frozen.1.fence_frame_anchor.sequence,
            checked(old_head.ok_or("source head")).sequence + 1
        );
        assert_eq!(source.model.0, 3);
    }
}

#[test]
fn witnessed_fence_deletion_or_corruption_preserves_evidence_and_fails_closed() {
    for cut in ["missing", "size", "digest", "corrupted digest"] {
        let mut source = Source::new();
        let request = freeze_request(&source);
        let prefix_len = source.journal.length as usize;
        checked(source.journal.fence_split_genesis(request));
        let mut bytes = checked(crate::journal_lock::snapshot_bytes(
            &mut source.journal.file,
        ));
        let witness_before = checked(source.journal.witness.snapshot_bytes());
        drop(source.journal);
        match cut {
            "missing" => bytes.truncate(prefix_len),
            "size" => bytes.truncate(prefix_len + 2),
            "digest" => bytes.truncate(bytes.len() - 1),
            "corrupted digest" => {
                let last = bytes.len() - 1;
                bytes[last] ^= 1;
            }
            _ => panic!("unknown cut"),
        }
        checked(fs::write(source.fixture.0.join("source"), &bytes));
        let result = TraceJournal::open(
            source.fixture.file("source"),
            source.fixture.witness(),
            vec![source.spec],
            /*max_records*/ 64,
        );
        let expected = if cut == "corrupted digest" {
            CellExecutionError::JournalCorrupt
        } else {
            CellExecutionError::AcknowledgedHistoryMissing
        };
        assert_eq!(result.err(), Some(expected));
        assert_eq!(checked(fs::read(source.fixture.0.join("source"))), bytes);
        assert_eq!(
            checked(fs::read(source.fixture.0.join("witness"))),
            witness_before
        );
    }
}

#[path = "cell_parent_fence_replay_tests.rs"]
mod replay;
