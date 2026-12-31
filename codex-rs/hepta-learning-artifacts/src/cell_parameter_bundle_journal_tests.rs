use super::*;
use crate::ArtifactStorageError;
use crate::FileCellBundleJournalWitnessV1;
use crate::cell_parameter_bundle::digest_head;
use crate::cell_parameter_bundle_journal_test_support::digest;
use crate::cell_parameter_bundle_journal_test_support::genesis;
use crate::cell_parameter_bundle_journal_test_support::id;
use crate::cell_parameter_bundle_journal_test_support::request;
use crate::cell_parameter_bundle_journal_test_support::successor;
use pretty_assertions::assert_eq;
use std::fs::OpenOptions;
use std::path::Path;
use std::path::PathBuf;

struct Files {
    directory: tempfile::TempDir,
    identity: Identity,
}
impl Files {
    fn new() -> Self {
        Self {
            directory: tempfile::tempdir().expect("private fixture directory"),
            identity: Identity {
                scope_digest: genesis().identity.scope_digest,
                storage_binding: digest("original-storage"),
            },
        }
    }
    fn journal(&self) -> PathBuf {
        self.directory.path().join("bundles")
    }
    fn witness(&self) -> PathBuf {
        self.directory.path().join("witness")
    }
    fn create_witness(&self, limit: usize) -> FileCellBundleJournalWitnessV1 {
        FileCellBundleJournalWitnessV1::create(
            CreateOnlyArtifactFile::create(self.witness()).expect("create witness"),
            self.identity,
            limit,
        )
        .expect("original witness")
    }
    fn create(&self, limit: usize) -> CellParameterBundleJournalV1<FileCellBundleJournalWitnessV1> {
        let witness = self.create_witness(limit);
        CellParameterBundleJournalV1::create(
            CreateOnlyArtifactFile::create(self.journal()).expect("create journal"),
            witness,
            self.identity,
            limit,
        )
        .expect("original journal")
    }
    fn open(
        &self,
        limit: usize,
    ) -> Result<CellParameterBundleJournalV1<FileCellBundleJournalWitnessV1>, E> {
        let witness =
            FileCellBundleJournalWitnessV1::open(open_file(&self.witness()), self.identity, limit)?;
        CellParameterBundleJournalV1::open(
            open_file(&self.journal()),
            witness,
            self.identity,
            limit,
        )
    }
}

fn open_file(path: &Path) -> File {
    OpenOptions::new()
        .read(true)
        .write(true)
        .open(path)
        .expect("open original file")
}
fn bytes(path: &Path) -> Vec<u8> {
    std::fs::read(path).expect("read original bytes")
}
fn replace_bytes(path: &Path, value: &[u8]) {
    let mut file = OpenOptions::new()
        .write(true)
        .truncate(true)
        .open(path)
        .expect("fixture mutation");
    file.write_all(value).expect("write fixture bytes");
    file.sync_all().expect("sync fixture mutation");
}
fn replayed(mut receipt: CellParameterBundleReceiptV1) -> CellParameterBundleReceiptV1 {
    receipt.disposition = CellParameterBundleAppendDispositionV1::IdempotentReplay;
    receipt
}

#[test]
fn original_file_cold_open_replays_full_requests_and_historical_ack() {
    let files = Files::new();
    let mut journal = files.create(/*limit*/ 4);
    let first = genesis();
    let first_request = request(
        first.clone(),
        "operation:separate-from-bundle",
        Digest32::ZERO,
    );
    let first_receipt = journal
        .publish(first_request.clone())
        .expect("durable first");
    let second = successor(&first);
    let second_receipt = journal
        .publish(request(
            second,
            "operation:second",
            first_receipt.head_digest,
        ))
        .expect("durable second");
    let mut rollback_owner = journal.owner().expect("healthy").clone();
    let rollback_receipt = rollback_owner
        .rollback_to_old_bundle(
            second_receipt.head_digest,
            &first.bundle_id,
            id("restore:first"),
        )
        .expect("original rollback plan");
    let rollback = rollback_owner
        .current()
        .expect("rollback successor")
        .clone();
    assert_eq!(
        journal
            .publish(request(
                rollback.clone(),
                "restore:first",
                second_receipt.head_digest
            ))
            .expect("durable rollback successor"),
        rollback_receipt
    );
    let original_records = journal.owner().expect("healthy").records().to_vec();
    let anchor = journal.current_anchor().expect("current witness");
    drop(journal);
    let before = bytes(&files.journal());
    let mut cold = files.open(/*limit*/ 4).expect("cold original files");
    assert_eq!(
        cold.owner().expect("cold owner").records(),
        original_records
    );
    assert_eq!(cold.current_anchor().expect("cold anchor"), anchor);
    assert_eq!(
        cold.publish(first_request).expect("historical operation"),
        replayed(first_receipt.clone())
    );
    assert_eq!(
        cold.replay_receipt(&second_receipt)
            .expect("historical receipt"),
        replayed(second_receipt)
    );
    assert_eq!(cold.owner().expect("owner").current(), Some(&rollback));
    assert_eq!(bytes(&files.journal()), before);
    let mut wrong_operation = first_receipt;
    wrong_operation.operation_id = id("bundle:1");
    assert!(cold.replay_receipt(&wrong_operation).is_err());
}

#[test]
fn invalid_requests_and_capacity_leave_both_durable_files_unchanged() {
    let files = Files::new();
    let mut journal = files.create(/*limit*/ 1);
    let first = genesis();
    let initial = request(first.clone(), "operation:first", Digest32::ZERO);
    let receipt = journal.publish(initial.clone()).expect("first");
    let before = (bytes(&files.journal()), bytes(&files.witness()));
    let child = request(successor(&first), "operation:next", receipt.head_digest);
    assert_eq!(journal.publish(child), Err(E::Capacity));
    let mut changed = initial.clone();
    changed.expected_head_digest = digest("wrong predecessor");
    assert!(journal.publish(changed).is_err());
    let mut wrong_scope = genesis();
    wrong_scope.identity.scope_digest = digest("other scope");
    wrong_scope.seal().expect("other valid scope");
    assert!(
        journal
            .publish(request(
                wrong_scope,
                "operation:other-scope",
                receipt.head_digest
            ))
            .is_err()
    );
    assert_eq!(
        journal.publish(initial).expect("replay at capacity"),
        replayed(receipt)
    );
    assert_eq!((bytes(&files.journal()), bytes(&files.witness())), before);
}

#[test]
fn original_journal_and_witness_files_exclude_second_writers() {
    let files = Files::new();
    let journal = files.create(/*limit*/ 3);
    assert!(matches!(
        FileCellBundleJournalWitnessV1::open(
            open_file(&files.witness()),
            files.identity,
            /*max_records*/ 3
        ),
        Err(E::Storage(ArtifactStorageError::Busy))
    ));
    assert!(matches!(
        lock(open_file(&files.journal()), LockKind::Exclusive),
        Err(ArtifactStorageError::Busy)
    ));
    drop(journal);
    assert!(files.open(/*limit*/ 3).is_ok());
}

#[derive(Clone, Copy)]
enum Fault {
    BeforeWitness,
    AfterDurableWitness,
}
struct FaultOnce {
    original: FileCellBundleJournalWitnessV1,
    fault: Option<Fault>,
}
impl CellBundleJournalWitnessV1 for FaultOnce {
    fn identity(&self) -> Identity {
        self.original.identity()
    }
    fn current(&self) -> Result<Option<Anchor>, E> {
        self.original.current()
    }
    fn compare_and_swap(&mut self, expected: Option<Anchor>, next: Anchor) -> Result<(), E> {
        match self.fault.take() {
            Some(Fault::BeforeWitness) => Err(E::Storage(ArtifactStorageError::Unavailable)),
            Some(Fault::AfterDurableWitness) => {
                self.original.compare_and_swap(expected, next)?;
                Err(E::Storage(ArtifactStorageError::Unavailable))
            }
            None => self.original.compare_and_swap(expected, next),
        }
    }
}

fn cold_after_lost_ack(fault: Fault) {
    let files = Files::new();
    let witness = FaultOnce {
        original: files.create_witness(/*limit*/ 3),
        fault: Some(fault),
    };
    let mut journal = CellParameterBundleJournalV1::create(
        CreateOnlyArtifactFile::create(files.journal()).expect("create journal"),
        witness,
        files.identity,
        /*max_records*/ 3,
    )
    .expect("journal");
    let initial = request(genesis(), "operation:lost-ack", Digest32::ZERO);
    assert!(matches!(
        journal.publish(initial.clone()),
        Err(E::CommitUncertain(_))
    ));
    assert!(matches!(journal.owner(), Err(E::RecoveryRequired)));
    assert!(matches!(
        journal.publish(initial.clone()),
        Err(E::RecoveryRequired)
    ));
    let original_file = bytes(&files.journal());
    drop(journal);
    let mut cold = files
        .open(/*limit*/ 3)
        .expect("recover complete original frame");
    let replay = cold.publish(initial.clone()).expect("read original ACK");
    assert_eq!(replay.operation_id, initial.operation_id);
    assert_eq!(replay.bundle_id, initial.bundle.bundle_id);
    assert_eq!(
        replay.disposition,
        CellParameterBundleAppendDispositionV1::IdempotentReplay
    );
    assert_eq!(cold.owner().expect("owner").records(), &[initial.bundle]);
    assert_eq!(bytes(&files.journal()), original_file);
    drop(cold);
    assert_eq!(
        files
            .open(/*limit*/ 3)
            .expect("second reopen")
            .replay_receipt(&replay)
            .expect("original receipt"),
        replay
    );
}

#[test]
fn synced_frame_before_witness_failure_is_cold_recovered_once() {
    cold_after_lost_ack(Fault::BeforeWitness);
}
#[test]
fn lost_ack_after_actual_durable_witness_is_cold_recovered_once() {
    cold_after_lost_ack(Fault::AfterDurableWitness);
}

#[test]
fn incomplete_unwitnessed_tail_is_trimmed_only_after_original_ack_is_proved() {
    let files = Files::new();
    let mut journal = files.create(/*limit*/ 3);
    let first = genesis();
    let receipt = journal
        .publish(request(first, "operation:first", Digest32::ZERO))
        .expect("first");
    let stable = bytes(&files.journal());
    drop(journal);
    let mut tail = stable.clone();
    tail.extend_from_slice(&100_u32.to_be_bytes());
    tail.extend_from_slice(&[1; 21]);
    replace_bytes(&files.journal(), &tail);
    let cold = files
        .open(/*limit*/ 3)
        .expect("trim unwitnessed incomplete tail");
    assert_eq!(
        cold.replay_receipt(&receipt).expect("same ACK"),
        replayed(receipt)
    );
    assert_eq!(bytes(&files.journal()), stable);
}

#[test]
fn missing_witnessed_history_is_rejected_without_repair() {
    let files = Files::new();
    let mut journal = files.create(/*limit*/ 3);
    journal
        .publish(request(genesis(), "operation:acked", Digest32::ZERO))
        .expect("ACK");
    drop(journal);
    let mut damaged = bytes(&files.journal());
    damaged.truncate(damaged.len() - 7);
    replace_bytes(&files.journal(), &damaged);
    assert!(matches!(
        files.open(/*limit*/ 3),
        Err(E::AcknowledgedHistoryMissing)
    ));
    assert_eq!(bytes(&files.journal()), damaged);
    replace_bytes(&files.journal(), &damaged[..HEADER_BYTES]);
    assert!(matches!(
        files.open(/*limit*/ 3),
        Err(E::AcknowledgedHistoryMissing)
    ));
    assert_eq!(bytes(&files.journal()).len(), HEADER_BYTES);
}

#[test]
fn cold_replay_rejects_tampered_body_and_independently_rehashed_wrong_receipt() {
    let files = Files::new();
    let mut journal = files.create(/*limit*/ 3);
    let first = request(genesis(), "operation:first", Digest32::ZERO);
    let receipt = journal.publish(first.clone()).expect("ACK");
    drop(journal);
    let original = bytes(&files.journal());
    let mut corrupted = original.clone();
    corrupted[HEADER_BYTES + 9] ^= 1;
    replace_bytes(&files.journal(), &corrupted);
    assert!(files.open(/*limit*/ 3).is_err());
    assert_eq!(bytes(&files.journal()), corrupted);
    let mut incorrect = receipt;
    incorrect.sequence = 2;
    incorrect.head_digest = digest_head(
        first.expected_head_digest,
        /*sequence*/ 2,
        first.bundle.bundle_digest,
    );
    let payload = encode_record(&first, &incorrect).expect("internally consistent wrong sequence");
    let anchor = frame_anchor(
        files.identity,
        /*previous*/ None,
        &payload,
        incorrect.head_digest,
    )
    .expect("frame");
    let mut substituted = files.identity.header(MAGIC);
    substituted.extend_from_slice(&(payload.len() as u32).to_be_bytes());
    substituted.extend_from_slice(&payload);
    substituted.extend_from_slice(anchor.frame_digest.as_array());
    replace_bytes(&files.journal(), &substituted);
    // Actual original owner publish yields sequence 1; wire hashes alone cannot
    // turn sequence 2 into that owner's real receipt.
    assert!(matches!(files.open(/*limit*/ 3), Err(E::Corrupt)));
    assert_eq!(bytes(&files.journal()), substituted);
    replace_bytes(&files.journal(), &original);
    assert!(files.open(/*limit*/ 3).is_ok());
}

#[test]
fn wrong_identity_empty_or_torn_witness_and_oversized_journal_are_refused() {
    let files = Files::new();
    let journal = files.create(/*limit*/ 3);
    drop(journal);
    let mut wrong = files.identity;
    wrong.storage_binding = digest("other storage");
    assert!(matches!(
        FileCellBundleJournalWitnessV1::open(
            open_file(&files.witness()),
            wrong,
            /*max_records*/ 3
        ),
        Err(E::Identity)
    ));
    let original = bytes(&files.witness());
    replace_bytes(&files.witness(), &[]);
    assert!(matches!(files.open(/*limit*/ 3), Err(E::Corrupt)));
    let mut partial = original.clone();
    partial.push(1);
    replace_bytes(&files.witness(), &partial);
    assert!(matches!(files.open(/*limit*/ 3), Err(E::Corrupt)));
    replace_bytes(&files.witness(), &original);
    open_file(&files.journal())
        .set_len(MAX_JOURNAL_BYTES + 1)
        .expect("sparse over-limit file");
    assert!(matches!(files.open(/*limit*/ 3), Err(E::Capacity)));
}
