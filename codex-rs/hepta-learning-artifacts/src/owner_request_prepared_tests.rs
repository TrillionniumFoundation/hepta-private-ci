use std::fs;
use std::path::Path;
use std::sync::Arc;
use std::sync::Mutex;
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
use super::request_journal_codec::PreparedRecordV2;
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
fn journal_prepared_reopen_requires_original_effect_reconciliation() {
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
}

/// Real durable writes with a lost acknowledgement or one deterministic
/// concurrent create between an observed absent read and the caller's create.
struct InterleavedStore {
    inner: Arc<dyn OwnerDurableStoreV1>,
    fail_after_write: AtomicBool,
    create_after_absent: Mutex<Option<Vec<u8>>>,
}

impl OwnerDurableStoreV1 for InterleavedStore {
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
        if relative == Path::new(PREPARED) && observed.is_none() {
            let concurrent = self
                .create_after_absent
                .lock()
                .fixture("fixture mutex")
                .take();
            if let Some(bytes) = concurrent {
                self.inner.write_new(relative, &bytes)?;
            }
        }
        Ok(observed)
    }
}

#[test]
fn journal_uncertain_prepared_write_requires_reconciliation() {
    let fixture = fixture();
    let id = identity();
    let fault = Arc::new(InterleavedStore {
        inner: Arc::clone(&fixture.store),
        fail_after_write: AtomicBool::new(/*v*/ true),
        create_after_absent: Mutex::new(/*t*/ None),
    });
    let journal = OwnerRequestJournalV1::new(fault);
    assert!(matches!(
        journal.prepare(&id),
        Err(OwnerJournalError::Durability(
            HostDurabilityError::Indeterminate(_)
        ))
    ));
    assert_eq!(
        journal.prepare(&id).fixture("reconcile durable create"),
        OwnerRequestDispositionV1::ReconciliationRequired
    );
    assert!(!fixture.directory.path().join(AUDIT).exists());
    assert!(!fixture.directory.path().join(RESULT).exists());
}

#[test]
fn journal_prepared_identity_framing_and_orphans_fail_closed() {
    for variant in 0..10 {
        let fixture = fixture();
        let id = identity();
        let mut candidate = id.clone();
        let mut stored = PreparedRecordV2::new(fixture.store.binding(), id).encode();
        let mut path = PREPARED;
        let expect_corruption = variant >= 5;
        match variant {
            0 => candidate.request_digest = Digest32::of_bytes(b"other request"),
            1 => candidate.client_id = StableId::new("other-client").fixture("client"),
            2 => candidate.action = "withdraw".to_owned(),
            3 | 4 => {
                let mut fields: Vec<String> = String::from_utf8(stored)
                    .fixture("UTF8")
                    .lines()
                    .map(str::to_owned)
                    .collect();
                fields[variant - 2] = Digest32::of_bytes(b"other owner binding").to_string();
                stored = format!("{}\n", fields.join("\n")).into_bytes();
            }
            5 => {
                stored = String::from_utf8(stored)
                    .fixture("UTF8")
                    .replace('\n', "\r\n")
                    .into_bytes()
            }
            6 => {
                stored.pop();
            }
            7 => {
                stored = String::from_utf8(stored)
                    .fixture("UTF8")
                    .replace("PREPARED-V2", "PREPARED-V1")
                    .into_bytes()
            }
            8 => {
                path = AUDIT;
                stored = b"orphan audit".to_vec();
            }
            _ => {
                path = RESULT;
                stored = b"orphan result".to_vec();
            }
        }
        fixture
            .store
            .write_new(Path::new(path), &stored)
            .fixture("retained evidence");
        let journal = OwnerRequestJournalV1::new(Arc::clone(&fixture.store));
        let result = journal.prepare(&candidate);
        if expect_corruption {
            assert!(matches!(result, Err(OwnerJournalError::Corrupt)));
        } else {
            assert!(matches!(result, Err(OwnerJournalError::ReplayConflict)));
        }
        assert_eq!(
            fs::read(fixture.directory.path().join(path)).fixture("unchanged evidence"),
            stored
        );
        if path != PREPARED {
            assert!(!fixture.directory.path().join(PREPARED).exists());
        }
    }
}

#[test]
fn journal_create_collision_returns_existing_state_without_recursive_prepare() {
    let fixture = fixture();
    let id = identity();
    let prepared = PreparedRecordV2::new(fixture.store.binding(), id.clone()).encode();
    let store = Arc::new(InterleavedStore {
        inner: Arc::clone(&fixture.store),
        fail_after_write: AtomicBool::new(/*v*/ false),
        create_after_absent: Mutex::new(Some(prepared.clone())),
    });
    let journal = OwnerRequestJournalV1::new(store);
    assert_eq!(
        journal.prepare(&id).fixture("concurrent create"),
        OwnerRequestDispositionV1::ReconciliationRequired
    );
    assert_eq!(
        fs::read(fixture.directory.path().join(PREPARED)).fixture("retained prepared"),
        prepared
    );
    assert!(!fixture.directory.path().join(RESULT).exists());
}
