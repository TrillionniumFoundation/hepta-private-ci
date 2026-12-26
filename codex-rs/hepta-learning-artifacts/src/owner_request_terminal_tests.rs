use std::fs;
use std::path::Path;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;
use tempfile::TempDir;

use super::FsOwnerDurableStoreV1;
use super::LearningArtifactOwnerService;
use super::OwnerDurableStoreV1;
use super::OwnerJournalBindingV1;
use super::OwnerJournalError;
use super::OwnerRequestDispositionV1;
use super::OwnerRequestIdentityV1;
use super::OwnerRequestJournalV1;
use super::OwnerRequestOutcomeV1;
use super::request_journal_codec::AuditRecordV2;
use super::request_journal_codec::PreparedRecordV2;
use super::request_journal_codec::ResultRecordV2;
use super::request_store::MAX_OWNER_RECORD_BYTES;
use super::tests::configuration;
use crate::HostDurabilityError;
use crate::test_support::FixtureValue;
use crate::test_support::private_artifact_test_dir;

const PREPARED: &str = "host/requests/request.prepared";
const AUDIT: &str = "host/audit/request.audit";
const RESULT: &str = "host/results/request.result";

struct Fixture {
    directory: TempDir,
    owner: LearningArtifactOwnerService,
    store: Arc<dyn OwnerDurableStoreV1>,
}

fn fixture() -> Fixture {
    let directory = private_artifact_test_dir();
    let owner = LearningArtifactOwnerService::open(configuration(&directory)).fixture("owner");
    let store: Arc<dyn OwnerDurableStoreV1> =
        Arc::new(FsOwnerDurableStoreV1::from_owner(&owner).fixture("store"));
    Fixture {
        directory,
        owner,
        store,
    }
}

fn identity() -> OwnerRequestIdentityV1 {
    OwnerRequestIdentityV1::new(
        StableId::new("request").fixture("request ID"),
        Digest32::of_bytes(b"request bytes"),
        StableId::new("client").fixture("client ID"),
        "status".to_owned(),
    )
    .fixture("identity")
}

#[test]
fn journal_exact_replay_requires_audit_and_preserves_original_response() {
    let fixture = fixture();
    let journal = OwnerRequestJournalV1::new(Arc::clone(&fixture.store));
    let id = identity();
    assert!(matches!(
        journal.complete(&id, b"response"),
        Err(OwnerJournalError::Corrupt)
    ));
    assert!(matches!(
        journal.record_audit(
            &id,
            OwnerRequestOutcomeV1::Succeeded,
            /*occurred_at*/ 17,
            b"response"
        ),
        Err(OwnerJournalError::Corrupt)
    ));
    assert_eq!(
        journal.prepare(&id).fixture("first prepare"),
        OwnerRequestDispositionV1::PreparedNew
    );
    assert!(matches!(
        journal.complete(&id, b"response"),
        Err(OwnerJournalError::Corrupt)
    ));
    assert!(!fixture.directory.path().join(RESULT).exists());
    journal
        .record_audit(
            &id,
            OwnerRequestOutcomeV1::Succeeded,
            /*occurred_at*/ 17,
            b"response",
        )
        .fixture("known outcome");
    assert_eq!(
        journal.complete(&id, b"response").fixture("complete"),
        b"response"
    );
    assert_eq!(
        journal
            .complete(&id, b"response")
            .fixture("exact complete retry"),
        b"response"
    );
    assert_eq!(
        journal.prepare(&id).fixture("replay"),
        OwnerRequestDispositionV1::ReturnStored(b"response".to_vec())
    );
    let mut digest_drift = id.clone();
    digest_drift.request_digest = Digest32::of_bytes(b"different request");
    let mut client_drift = id.clone();
    client_drift.client_id = StableId::new("other-client").fixture("other client");
    let mut action_drift = id.clone();
    action_drift.action = "withdraw".to_owned();
    for drift in [digest_drift, client_drift, action_drift] {
        assert!(matches!(
            journal.prepare(&drift),
            Err(OwnerJournalError::ReplayConflict)
        ));
        assert!(matches!(
            journal.complete(&drift, b"response"),
            Err(OwnerJournalError::ReplayConflict)
        ));
    }
    assert!(matches!(
        journal.complete(&id, b"different response"),
        Err(OwnerJournalError::ReplayConflict)
    ));
    assert_eq!(
        journal.prepare(&id).fixture("original retained"),
        OwnerRequestDispositionV1::ReturnStored(b"response".to_vec())
    );
}

#[test]
fn journal_reopened_owner_reconciles_the_original_known_rejection() {
    let Fixture {
        directory,
        owner,
        store,
    } = fixture();
    let id = identity();
    let journal = OwnerRequestJournalV1::new(Arc::clone(&store));
    assert_eq!(
        journal.prepare(&id).fixture("first prepare"),
        OwnerRequestDispositionV1::PreparedNew
    );
    assert_eq!(
        journal.prepare(&id).fixture("same process"),
        OwnerRequestDispositionV1::ReconciliationRequired
    );
    drop(journal);
    drop(store);
    drop(owner);
    let owner =
        LearningArtifactOwnerService::open(configuration(&directory)).fixture("reopened owner");
    let store: Arc<dyn OwnerDurableStoreV1> =
        Arc::new(FsOwnerDurableStoreV1::from_owner(&owner).fixture("reopened store"));
    let journal = OwnerRequestJournalV1::new(store);
    assert_eq!(
        journal.prepare(&id).fixture("after reopen"),
        OwnerRequestDispositionV1::ReconciliationRequired
    );
    journal
        .record_audit(
            &id,
            OwnerRequestOutcomeV1::Rejected,
            /*occurred_at*/ 19,
            b"original rejection",
        )
        .fixture("reconciled original outcome");
    assert_eq!(
        journal.prepare(&id).fixture("audit without result"),
        OwnerRequestDispositionV1::ReconciliationRequired
    );
    journal
        .complete(&id, b"original rejection")
        .fixture("complete reconciliation");
    assert_eq!(
        journal.prepare(&id).fixture("stored rejection"),
        OwnerRequestDispositionV1::ReturnStored(b"original rejection".to_vec())
    );
}

/// Interleave real durable writes with one observed read or lost acknowledgement.
struct InterleavedTerminalStore {
    inner: Arc<dyn OwnerDurableStoreV1>,
    fail_after_write: AtomicBool,
    complete_after_absent_read: Option<&'static str>,
}

impl OwnerDurableStoreV1 for InterleavedTerminalStore {
    fn root(&self) -> &Path {
        self.inner.root()
    }
    fn binding(&self) -> OwnerJournalBindingV1 {
        self.inner.binding()
    }
    fn ensure_directory(&self, relative: &Path) -> Result<(), OwnerJournalError> {
        self.inner.ensure_directory(relative)
    }
    fn write_new(&self, relative: &Path, bytes: &[u8]) -> Result<(), OwnerJournalError> {
        self.inner.write_new(relative, bytes)?;
        if self.fail_after_write.swap(/*val*/ false, Ordering::SeqCst) {
            return Err(OwnerJournalError::Durability(
                HostDurabilityError::Indeterminate(std::io::Error::other(
                    "lost acknowledgement after durable create",
                )),
            ));
        }
        Ok(())
    }
    fn read_optional(
        &self,
        relative: &Path,
        maximum_bytes: usize,
    ) -> Result<Option<Vec<u8>>, OwnerJournalError> {
        let observed = self.inner.read_optional(relative, maximum_bytes)?;
        if observed.is_none() && self.complete_after_absent_read.map(Path::new) == Some(relative) {
            let writer = OwnerRequestJournalV1::new(Arc::clone(&self.inner));
            let id = identity();
            writer.prepare(&id)?;
            writer.record_audit(
                &id,
                OwnerRequestOutcomeV1::Succeeded,
                /*occurred_at*/ 17,
                b"response",
            )?;
            writer.complete(&id, b"response")?;
        }
        Ok(observed)
    }
}

#[test]
fn journal_rechecks_prepare_when_another_writer_completed_after_an_absent_read() {
    let fixture = fixture();
    let reader = OwnerRequestJournalV1::new(Arc::new(InterleavedTerminalStore {
        inner: Arc::clone(&fixture.store),
        fail_after_write: AtomicBool::new(/*v*/ false),
        complete_after_absent_read: Some(PREPARED),
    }));

    assert_eq!(
        reader.prepare(&identity()).fixture("concurrent completion"),
        OwnerRequestDispositionV1::ReturnStored(b"response".to_vec())
    );
}

#[test]
fn journal_does_not_mistake_a_concurrent_terminal_write_for_an_orphan() {
    let fixture = fixture();
    let id = identity();
    OwnerRequestJournalV1::new(Arc::clone(&fixture.store))
        .prepare(&id)
        .fixture("prepared");
    let reader = OwnerRequestJournalV1::new(Arc::new(InterleavedTerminalStore {
        inner: Arc::clone(&fixture.store),
        fail_after_write: AtomicBool::new(/*v*/ false),
        complete_after_absent_read: Some(AUDIT),
    }));

    assert_eq!(
        reader.prepare(&id).fixture("concurrent terminal write"),
        OwnerRequestDispositionV1::ReconciliationRequired
    );
    assert_eq!(
        reader.prepare(&id).fixture("stored response"),
        OwnerRequestDispositionV1::ReturnStored(b"response".to_vec())
    );
}

#[test]
fn journal_uncertain_writes_do_not_grant_duplicate_execution() {
    for stage in 0..3 {
        let fixture = fixture();
        let fault = Arc::new(InterleavedTerminalStore {
            inner: Arc::clone(&fixture.store),
            fail_after_write: AtomicBool::new(/*v*/ false),
            complete_after_absent_read: None,
        });
        let retained = Arc::clone(&fault);
        let journal = OwnerRequestJournalV1::new(retained);
        let id = identity();
        if stage > 0 {
            journal.prepare(&id).fixture("prepared");
        }
        if stage > 1 {
            journal
                .record_audit(
                    &id,
                    OwnerRequestOutcomeV1::Succeeded,
                    /*occurred_at*/ 17,
                    b"response",
                )
                .fixture("audit");
        }
        fault.fail_after_write.store(/*val*/ true, Ordering::SeqCst);
        let result = match stage {
            0 => journal.prepare(&id).map(|_| ()),
            1 => journal.record_audit(
                &id,
                OwnerRequestOutcomeV1::Succeeded,
                /*occurred_at*/ 17,
                b"response",
            ),
            _ => journal.complete(&id, b"response").map(|_| ()),
        };
        assert!(matches!(
            result,
            Err(OwnerJournalError::Durability(
                HostDurabilityError::Indeterminate(_)
            ))
        ));
        let expected = if stage == 2 {
            OwnerRequestDispositionV1::ReturnStored(b"response".to_vec())
        } else {
            OwnerRequestDispositionV1::ReconciliationRequired
        };
        assert_eq!(
            journal.prepare(&id).fixture("reconcile existing bytes"),
            expected
        );
    }
}

#[test]
fn journal_rejects_noncanonical_and_legacy_frames_without_overwriting() {
    for variant in 0..9 {
        let fixture = fixture();
        let id = identity();
        let prepared = PreparedRecordV2::new(fixture.store.binding(), id.clone()).encode();
        let audit = AuditRecordV2 {
            prepared_digest: Digest32::of_bytes(&prepared),
            outcome: OwnerRequestOutcomeV1::Succeeded,
            occurred_at: 17,
            response_digest: Digest32::of_bytes(b"ok"),
        }
        .encode();
        let result = ResultRecordV2::encode(
            Digest32::of_bytes(&prepared),
            Digest32::of_bytes(&audit),
            b"ok",
        )
        .fixture("result");
        let (path, corrupt) = match variant {
            0 => (
                PREPARED,
                String::from_utf8(prepared.clone())
                    .fixture("UTF8")
                    .replace('\n', "\r\n")
                    .into_bytes(),
            ),
            1 => (PREPARED, prepared[..prepared.len() - 1].to_vec()),
            2 => (
                PREPARED,
                String::from_utf8(prepared.clone())
                    .fixture("UTF8")
                    .replace("PREPARED-V2", "PREPARED-V1")
                    .into_bytes(),
            ),
            3 => (
                AUDIT,
                String::from_utf8(audit.clone())
                    .fixture("UTF8")
                    .replace("\n17\n", "\n017\n")
                    .into_bytes(),
            ),
            4 => (
                AUDIT,
                String::from_utf8(audit.clone())
                    .fixture("UTF8")
                    .replace("succeeded", "uncertain")
                    .into_bytes(),
            ),
            5 => (
                RESULT,
                String::from_utf8(result.clone())
                    .fixture("UTF8")
                    .replace("\n2\n", "\n02\n")
                    .into_bytes(),
            ),
            6 => (
                RESULT,
                String::from_utf8(result.clone())
                    .fixture("UTF8")
                    .replace("6f6b", "6F6B")
                    .into_bytes(),
            ),
            7 => (
                RESULT,
                String::from_utf8(result.clone())
                    .fixture("UTF8")
                    .replace("\n2\n", "\n184467440737095516160\n")
                    .into_bytes(),
            ),
            _ => (
                RESULT,
                ResultRecordV2::encode(
                    Digest32::of_bytes(&prepared),
                    Digest32::of_bytes(b"wrong audit"),
                    b"ok",
                )
                .fixture("unbound result"),
            ),
        };
        if path != PREPARED {
            fixture
                .store
                .write_new(Path::new(PREPARED), &prepared)
                .fixture("prepared");
        }
        if path == RESULT {
            fixture
                .store
                .write_new(Path::new(AUDIT), &audit)
                .fixture("audit");
        }
        fixture
            .store
            .write_new(Path::new(path), &corrupt)
            .fixture("malformed frame");
        let journal = OwnerRequestJournalV1::new(Arc::clone(&fixture.store));
        assert!(matches!(
            journal.prepare(&id),
            Err(OwnerJournalError::Corrupt)
        ));
        assert_eq!(
            fs::read(fixture.directory.path().join(path)).fixture("unchanged malformed evidence"),
            corrupt
        );
    }
}

#[test]
fn journal_counts_headers_before_creating_audit_or_terminal() {
    let fixture = fixture();
    let journal = OwnerRequestJournalV1::new(Arc::clone(&fixture.store));
    let id = identity();
    journal.prepare(&id).fixture("prepared");
    let oversized = vec![b'x'; MAX_OWNER_RECORD_BYTES / 2];
    assert!(matches!(
        journal.record_audit(
            &id,
            OwnerRequestOutcomeV1::Succeeded,
            /*occurred_at*/ 17,
            &oversized
        ),
        Err(OwnerJournalError::Capacity)
    ));
    assert!(matches!(
        journal.complete(&id, &oversized),
        Err(OwnerJournalError::Capacity)
    ));
    assert!(!fixture.directory.path().join(AUDIT).exists());
    assert!(!fixture.directory.path().join(RESULT).exists());
    let bounded = vec![b'x'; MAX_OWNER_RECORD_BYTES / 2 - 256];
    journal
        .record_audit(
            &id,
            OwnerRequestOutcomeV1::Succeeded,
            /*occurred_at*/ 17,
            &bounded,
        )
        .fixture("bounded audit");
    assert_eq!(
        journal.complete(&id, &bounded).fixture("bounded complete"),
        bounded
    );
    assert!(
        fs::metadata(fixture.directory.path().join(RESULT))
            .fixture("actual frame metadata")
            .len()
            <= MAX_OWNER_RECORD_BYTES as u64
    );
    assert_eq!(
        journal.prepare(&id).fixture("bounded replay"),
        OwnerRequestDispositionV1::ReturnStored(bounded)
    );
}

#[test]
fn journal_audit_outcome_and_timestamp_are_immutable() {
    let fixture = fixture();
    let journal = OwnerRequestJournalV1::new(Arc::clone(&fixture.store));
    let id = identity();
    journal.prepare(&id).fixture("prepared");
    journal
        .record_audit(
            &id,
            OwnerRequestOutcomeV1::Rejected,
            /*occurred_at*/ 17,
            b"rejected",
        )
        .fixture("original audit");
    let original = fs::read(fixture.directory.path().join(AUDIT)).fixture("original bytes");
    journal
        .record_audit(
            &id,
            OwnerRequestOutcomeV1::Rejected,
            /*occurred_at*/ 17,
            b"rejected",
        )
        .fixture("exact audit retry");
    for (outcome, occurred_at) in [
        (OwnerRequestOutcomeV1::Succeeded, 17),
        (OwnerRequestOutcomeV1::Rejected, 18),
    ] {
        assert!(matches!(
            journal.record_audit(&id, outcome, occurred_at, b"rejected"),
            Err(OwnerJournalError::ReplayConflict)
        ));
        assert_eq!(
            fs::read(fixture.directory.path().join(AUDIT)).fixture("audit retained"),
            original
        );
    }
    journal
        .complete(&id, b"rejected")
        .fixture("terminal rejection");
    assert_eq!(
        journal.prepare(&id).fixture("terminal replay"),
        OwnerRequestDispositionV1::ReturnStored(b"rejected".to_vec())
    );
}
