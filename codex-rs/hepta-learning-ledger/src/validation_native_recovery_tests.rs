//! Exercise the actual state owner and locked files with caller-local native
//! transport failures. The original journal and segmented codecs are reused.

use std::fs;
use std::fs::File;
use std::fs::OpenOptions;
use std::io::Write;
use std::path::PathBuf;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;

use crate::AppendDisposition;
use crate::DurableLedger;
use crate::DurableLedgerError;
use crate::LearningLedger;
use crate::LedgerAnchor;
use crate::LedgerError;
use crate::LedgerEvent;
use crate::LedgerRecovery;
use crate::LedgerSegmentLimits;
use crate::LedgerSnapshot;
use crate::SegmentedLedger;
use crate::validation_native_test_support as fixture;
use crate::validation_native_test_support::must;
use crate::validation_native_test_support::with_unavailable;

static NEXT: AtomicU64 = AtomicU64::new(0);

fn events() -> Vec<LedgerEvent> {
    vec![
        LedgerEvent::AuthenticatedDecisionV2(fixture::authenticated_decision()),
        fixture::retrieval_assignment(),
        LedgerEvent::AuthenticatedOutcomeV2(fixture::authenticated_outcome(
            "native-outcome-record",
            "native-outcome",
            /*predecessor*/ None,
            /*value*/ 120,
        )),
        LedgerEvent::CreditBatchV2(fixture::atomic_credit_batch(
            "native-outcome",
            /*terminal*/ 120,
        )),
    ]
}

// The retained retrieval owner keeps its original transport error category.
fn boundary_for(event: &LedgerEvent) -> LedgerError {
    if matches!(event, LedgerEvent::RetrievalAssignment(_)) {
        LedgerError::InternalInvariant
    } else {
        LedgerError::NativeBoundary
    }
}

fn binding() -> Digest32 {
    Digest32::of_bytes(b"native-validation-independent-owner-binding")
}

fn anchor(snapshot: &LedgerSnapshot) -> LedgerAnchor {
    LedgerAnchor {
        sequence: snapshot.records().len() as u64,
        chain_digest: snapshot.head_digest,
    }
}

struct Files {
    root: PathBuf,
}

impl Files {
    fn new() -> Self {
        let serial = NEXT.fetch_add(1, Ordering::Relaxed);
        let root = std::env::temp_dir().join(format!(
            "hepta-native-ledger-owner-{}-{serial}",
            std::process::id(),
        ));
        must(fs::create_dir(&root));
        Self { root }
    }

    fn new_file(&self, name: &str) -> File {
        must(
            OpenOptions::new()
                .read(true)
                .write(true)
                .create_new(true)
                .open(self.root.join(name)),
        )
    }

    fn file(&self, name: &str) -> File {
        must(
            OpenOptions::new()
                .read(true)
                .write(true)
                .open(self.root.join(name)),
        )
    }

    fn bytes(&self, name: &str) -> Vec<u8> {
        must(fs::read(self.root.join(name)))
    }

    fn incomplete_tail(&self, name: &str) {
        let mut file = must(OpenOptions::new().append(true).open(self.root.join(name)));
        must(file.write_all(b"tail"));
        must(file.sync_all());
    }
}

impl Drop for Files {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.root);
    }
}

#[test]
fn native_owner_failure_never_mutates_and_historical_retry_still_replays() {
    let rows = events();
    let mut ledger = LearningLedger::new();
    must(ledger.append(rows[0].clone()));
    for event in &rows[1..] {
        let before = ledger.snapshot();
        assert_eq!(
            with_unavailable(|| ledger.append(event.clone())),
            Err(boundary_for(event)),
        );
        assert_eq!(ledger.snapshot(), before);
        must(ledger.append(event.clone()));
    }
    let complete = ledger.snapshot();
    for event in &rows[1..] {
        let retry = must(with_unavailable(|| ledger.append(event.clone())));
        assert_eq!(retry.disposition, AppendDisposition::IdempotentReplay);
        assert_eq!(ledger.snapshot(), complete);
    }
    assert!(matches!(
        with_unavailable(|| LearningLedger::from_snapshot(complete.clone())),
        Err(LedgerError::InternalInvariant),
    ));
    assert_eq!(
        must(LearningLedger::from_snapshot(complete.clone())).snapshot(),
        complete
    );
}

#[test]
fn native_owner_keeps_normalization_and_identity_conflict_ahead_of_dispatch() {
    let LedgerEvent::RetrievalAssignment(mut assignment) = fixture::retrieval_assignment() else {
        panic!("retrieval fixture");
    };
    let mut ledger = LearningLedger::new();
    assignment.legal_candidate_indices = vec![0, 0];
    assert_eq!(
        with_unavailable(|| ledger.append(LedgerEvent::RetrievalAssignment(assignment))),
        Err(LedgerError::DuplicateRetrievalIndex),
    );
    assert!(ledger.records().is_empty());

    must(ledger.append(fixture::retrieval_assignment()));
    let before = ledger.snapshot();
    let LedgerEvent::RetrievalAssignment(mut assignment) = fixture::retrieval_assignment() else {
        panic!("retrieval fixture");
    };
    assignment.support_digest = Digest32::of_bytes(b"changed-payload");
    assert_eq!(
        with_unavailable(|| ledger.append(LedgerEvent::RetrievalAssignment(assignment))),
        Err(LedgerError::IdentityConflict(
            "retrieval-assignment-1".to_owned()
        )),
    );
    assert_eq!(ledger.snapshot(), before);
}

#[test]
fn native_durable_failure_preserves_bytes_and_recovery_never_truncates_on_transport_error() {
    let files = Files::new();
    let mut ledger = must(DurableLedger::create(
        files.new_file("ledger"),
        binding(),
        /*max_records*/ 16,
    ));
    let rows = events();
    let mut predecessor = must(ledger.append(Digest32::ZERO, rows[0].clone())).chain_digest;
    for event in &rows[1..] {
        let before = must(ledger.snapshot());
        let bytes = must(ledger.bytes_for_test());
        assert_eq!(
            with_unavailable(|| ledger.append(predecessor, event.clone())),
            Err(DurableLedgerError::Semantic(boundary_for(event))),
        );
        assert_eq!(must(ledger.snapshot()), before);
        assert_eq!(must(ledger.bytes_for_test()), bytes);
        predecessor = must(ledger.append(predecessor, event.clone())).chain_digest;
    }
    let snapshot = must(ledger.snapshot());
    let bytes = must(ledger.bytes_for_test());
    for (event, record) in rows.iter().zip(snapshot.records()).skip(1) {
        let retry = must(with_unavailable(|| {
            ledger.append(record.predecessor_chain_digest, event.clone())
        }));
        assert_eq!(retry.disposition, AppendDisposition::IdempotentReplay);
        assert_eq!(must(ledger.bytes_for_test()), bytes);
    }
    drop(ledger);

    files.incomplete_tail("ledger");
    let with_tail = files.bytes("ledger");
    let recovery = LedgerRecovery::Acknowledged(anchor(&snapshot));
    let failed = with_unavailable(|| {
        DurableLedger::recover(
            files.file("ledger"),
            binding(),
            /*max_records*/ 16,
            recovery,
        )
    });
    assert!(matches!(failed, Err(DurableLedgerError::Corrupt)));
    assert_eq!(files.bytes("ledger"), with_tail);
    let restored = must(DurableLedger::recover(
        files.file("ledger"),
        binding(),
        /*max_records*/ 16,
        recovery,
    ));
    assert_eq!(must(restored.snapshot()), snapshot);
    drop(restored);
    assert_eq!(files.bytes("ledger"), bytes);
}

#[test]
fn native_segmented_recovery_preserves_both_generations_and_releases_owner_on_failure() {
    let files = Files::new();
    let limits = LedgerSegmentLimits {
        records: 2,
        bytes: 4096,
    };
    let rows = events();
    let mut ledger = must(SegmentedLedger::create(
        files.new_file("owner"),
        files.new_file("0"),
        binding(),
        limits,
    ));
    let first = must(ledger.append(Digest32::ZERO, rows[0].clone()));
    must(ledger.append(first.chain_digest, rows[1].clone()));
    let predecessor = must(ledger.anchor());
    must(ledger.rotate(files.new_file("1"), predecessor));
    must(ledger.append(predecessor.chain_digest, rows[2].clone()));
    let checkpoint = must(ledger.checkpoint());
    let snapshot = must(ledger.snapshot());
    drop(ledger);
    let original = [files.bytes("0"), files.bytes("1")];
    let mut reopened = must(SegmentedLedger::recover(
        files.file("owner"),
        vec![files.file("0"), files.file("1")],
        binding(),
        limits,
        checkpoint,
    ));
    assert_eq!(
        with_unavailable(|| reopened.append(snapshot.head_digest, rows[3].clone())),
        Err(DurableLedgerError::Semantic(LedgerError::NativeBoundary)),
    );
    assert_eq!(must(reopened.snapshot()), snapshot);
    let retry = must(with_unavailable(|| {
        reopened.append(
            snapshot.records()[1].predecessor_chain_digest,
            rows[1].clone(),
        )
    }));
    assert_eq!(retry.disposition, AppendDisposition::IdempotentReplay);
    drop(reopened);
    assert_eq!([files.bytes("0"), files.bytes("1")], original);

    files.incomplete_tail("1");
    let with_tail = [files.bytes("0"), files.bytes("1")];
    let failed = with_unavailable(|| {
        SegmentedLedger::recover(
            files.file("owner"),
            vec![files.file("0"), files.file("1")],
            binding(),
            limits,
            checkpoint,
        )
    });
    assert!(matches!(failed, Err(DurableLedgerError::Corrupt)));
    assert_eq!([files.bytes("0"), files.bytes("1")], with_tail);
    let mut restored = must(SegmentedLedger::recover(
        files.file("owner"),
        vec![files.file("0"), files.file("1")],
        binding(),
        limits,
        checkpoint,
    ));
    assert_eq!(must(restored.snapshot()), snapshot);
    must(restored.append(snapshot.head_digest, rows[3].clone()));
    let actual = must(restored.snapshot());
    let mut expected = LearningLedger::new();
    for event in rows {
        must(expected.append(event));
    }
    assert_eq!(actual, expected.snapshot());
}

#[test]
fn native_outcome_recovery_preserves_transport_error_and_both_store_bytes() {
    let rows = events();
    let outcome_rows = [rows[0].clone(), rows[2].clone()];
    let files = Files::new();
    let mut durable = must(DurableLedger::create(
        files.new_file("outcome-ledger"),
        binding(),
        /*max_records*/ 16,
    ));
    let mut head = Digest32::ZERO;
    for event in &outcome_rows {
        head = must(durable.append(head, event.clone())).chain_digest;
    }
    let snapshot = must(durable.snapshot());
    let bytes = must(durable.bytes_for_test());
    drop(durable);
    files.incomplete_tail("outcome-ledger");
    let with_tail = files.bytes("outcome-ledger");
    let recovery = LedgerRecovery::Acknowledged(anchor(&snapshot));
    let failed = with_unavailable(|| {
        DurableLedger::recover(
            files.file("outcome-ledger"),
            binding(),
            /*max_records*/ 16,
            recovery,
        )
    });
    assert!(matches!(
        failed,
        Err(DurableLedgerError::Semantic(LedgerError::NativeBoundary))
    ));
    assert_eq!(files.bytes("outcome-ledger"), with_tail);
    let restored = must(DurableLedger::recover(
        files.file("outcome-ledger"),
        binding(),
        /*max_records*/ 16,
        recovery,
    ));
    assert_eq!(must(restored.snapshot()), snapshot);
    drop(restored);
    assert_eq!(files.bytes("outcome-ledger"), bytes);

    let limits = LedgerSegmentLimits {
        records: 2,
        bytes: 4096,
    };
    let mut segmented = must(SegmentedLedger::create(
        files.new_file("outcome-owner"),
        files.new_file("outcome-segment"),
        binding(),
        limits,
    ));
    let mut head = Digest32::ZERO;
    for event in outcome_rows {
        head = must(segmented.append(head, event)).chain_digest;
    }
    let checkpoint = must(segmented.checkpoint());
    let snapshot = must(segmented.snapshot());
    drop(segmented);
    let bytes = files.bytes("outcome-segment");
    files.incomplete_tail("outcome-segment");
    let with_tail = files.bytes("outcome-segment");
    let failed = with_unavailable(|| {
        SegmentedLedger::recover(
            files.file("outcome-owner"),
            vec![files.file("outcome-segment")],
            binding(),
            limits,
            checkpoint,
        )
    });
    assert!(matches!(
        failed,
        Err(DurableLedgerError::Semantic(LedgerError::NativeBoundary))
    ));
    assert_eq!(files.bytes("outcome-segment"), with_tail);
    let restored = must(SegmentedLedger::recover(
        files.file("outcome-owner"),
        vec![files.file("outcome-segment")],
        binding(),
        limits,
        checkpoint,
    ));
    assert_eq!(must(restored.snapshot()), snapshot);
    drop(restored);
    assert_eq!(files.bytes("outcome-segment"), bytes);
}
