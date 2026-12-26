//! Qualification-only issuers exercise the real recovery and final-use APIs.
//! These fixed test keys are not production trust or deployment evidence.

use super::*;
use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::sync::LazyLock;
use std::sync::Mutex;
use std::sync::mpsc;
use std::time::Duration;

use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::AuthorityTrustError;
use codex_hepta_contracts::FinalUseError;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_paths::HeptaAgentLayout;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use tempfile::TempDir;

use crate::CognitiveRecoveryRequirement;
use crate::CognitiveStore;
use crate::ProductionAuthorityToken;
use crate::cognitive_test_support::agent_id;
use crate::cognitive_test_support::layout;

const GRANT_ID: &str = "recovery-publication-qualification";

struct RenameHook {
    ready: mpsc::SyncSender<()>,
    resume: mpsc::Receiver<()>,
}

static RENAME_HOOKS: LazyLock<Mutex<BTreeMap<PathBuf, RenameHook>>> =
    LazyLock::new(|| Mutex::new(BTreeMap::new()));
static FAIL_DIRECTORY_SYNC: LazyLock<Mutex<BTreeSet<PathBuf>>> =
    LazyLock::new(|| Mutex::new(BTreeSet::new()));
static RECONCILIATION_HOOKS: LazyLock<Mutex<BTreeMap<PathBuf, RenameHook>>> =
    LazyLock::new(|| Mutex::new(BTreeMap::new()));

pub(in crate::cognitive_store) fn before_pointer_rename(root: &Path) {
    let hook = RENAME_HOOKS.lock().expect("rename hooks").remove(root);
    if let Some(hook) = hook {
        hook.ready.send(()).expect("notify revocation thread");
        hook.resume
            .recv_timeout(Duration::from_secs(5))
            .expect("resume actual pointer rename");
    }
}

pub(in crate::cognitive_store) fn after_pointer_rename(
    root: &Path,
) -> Result<(), CognitiveStoreError> {
    if FAIL_DIRECTORY_SYNC
        .lock()
        .expect("sync fault roots")
        .remove(root)
    {
        return Err(unavailable(std::io::Error::other(
            "qualification directory fsync failure after actual pointer rename",
        )));
    }
    Ok(())
}

pub(in crate::cognitive_store) fn before_candidate_reconciliation(root: &Path) {
    let hook = RECONCILIATION_HOOKS
        .lock()
        .expect("reconciliation hooks")
        .remove(root);
    if let Some(hook) = hook {
        hook.ready
            .send(())
            .expect("notify competing recovery owner");
        hook.resume
            .recv_timeout(Duration::from_secs(5))
            .expect("resume candidate reconciliation");
    }
}

fn pause_at_rename(root: &Path) -> (mpsc::Receiver<()>, mpsc::SyncSender<()>) {
    let (ready, arrived) = mpsc::sync_channel(1);
    let (resume, paused) = mpsc::sync_channel(1);
    assert!(
        RENAME_HOOKS
            .lock()
            .expect("rename hooks")
            .insert(
                root.to_path_buf(),
                RenameHook {
                    ready,
                    resume: paused
                }
            )
            .is_none()
    );
    (arrived, resume)
}

struct FixedClock;

impl AuthorityClock for FixedClock {
    fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
        Ok(1_000_000)
    }
}

#[derive(Clone, Copy)]
enum GrantBehavior {
    Valid,
    WrongBinding,
    RevokeBeforeClaim,
}

struct Fixture {
    _temporary: TempDir,
    layout: HeptaAgentLayout,
    anchor: CognitiveRecoveryAnchor,
    predecessor: PathBuf,
    lease: ProductionAuthorityLease,
    owner: FinalUseAuthority,
    issuer: SigningKey,
    behavior: GrantBehavior,
}

impl Fixture {
    async fn new(behavior: GrantBehavior) -> Self {
        let temporary = TempDir::new().expect("qualification root");
        let agent = agent_id(193);
        let layout = layout(&temporary, &agent);
        let store = CognitiveStore::open(&layout).await.expect("seed store");
        let anchor = store.recovery_anchor().await.expect("exact test cut");
        let predecessor = store.path().to_path_buf();
        store.close().await;
        let issuer = SigningKey::from_bytes(&[47; 32]);
        let authority_root = temporary.path().join("qualification-authority");
        fs::create_dir(&authority_root).expect("authority directory");
        use std::os::unix::fs::PermissionsExt;
        fs::set_permissions(&authority_root, fs::Permissions::from_mode(0o700))
            .expect("private qualification authority");
        let owner = FinalUseAuthority::open_state_dir_with_clock(
            &authority_root,
            "qualification-owner".to_string(),
            issuer.verifying_key().to_bytes(),
            FinalUseRevocations {
                authority_epoch: 7,
                revision: 1,
                revoked_grant_ids: BTreeSet::new(),
            },
            std::sync::Arc::new(FixedClock),
        )
        .expect("qualification authority");
        let lease = ProductionAuthorityLease::from_verified_parts(
            agent,
            Sha256Digest::for_bytes(b"publication-qualification-lease"),
            /*authority_epoch*/ 7,
            /*owner_epoch*/ 11,
            /*lease_expires_at_unix_seconds*/ u64::MAX,
            ProductionAuthorityToken::from_verified_bytes(
                b"publication-qualification-token".to_vec(),
            )
            .expect("qualification token"),
        )
        .expect("qualification lease");
        Self {
            _temporary: temporary,
            layout,
            anchor,
            predecessor,
            lease,
            owner,
            issuer,
            behavior,
        }
    }

    async fn recover_guarded(&self) -> Result<CognitiveStore, CognitiveRecoveryError> {
        CognitiveStore::open_with_recovery_guarded(
            &self.layout,
            CognitiveRecoveryRequirement::ExactCurrentCut(&self.anchor),
            &self.lease,
            self,
            CognitiveRecoveryPublication {
                authority: &self.owner,
                grants: self,
            },
        )
        .await
    }
}

impl ProductionAuthorityVerifier for Fixture {
    fn verify(&self, lease: &ProductionAuthorityLease, agent: &AgentId) -> Result<(), String> {
        if lease != &self.lease || agent != &self.lease.agent_id {
            return Err("qualification lease mismatch".to_string());
        }
        if self
            .owner
            .revocation_head()
            .map_err(|error| error.to_string())?
            .revoked_grant_ids
            .contains(GRANT_ID)
        {
            return Err("qualification lease revoked by its owner".to_string());
        }
        Ok(())
    }
}

impl CognitiveRecoveryGrantProvider for Fixture {
    fn signed_grant(&self, binding: &FinalUseBinding) -> Result<SignedFinalUseGrant, String> {
        let mut binding = binding.clone();
        match self.behavior {
            GrantBehavior::Valid => {}
            GrantBehavior::WrongBinding => binding.payload_sha256 = [99; 32],
            GrantBehavior::RevokeBeforeClaim => self
                .owner
                .update_revocations(revoked_head())
                .map_err(|error| error.to_string())?,
        }
        let grant = FinalUseGrant {
            schema_version: 1,
            signer_id: "qualification-owner".to_string(),
            authority_epoch: 7,
            grant_id: GRANT_ID.to_string(),
            nonce: [5; 32],
            binding,
            not_before_unix_ms: 999_000,
            expires_at_unix_ms: 1_030_000,
        };
        let signature = self
            .issuer
            .sign(&grant.signing_bytes().map_err(|error| error.to_string())?)
            .to_bytes()
            .to_vec();
        Ok(SignedFinalUseGrant { grant, signature })
    }
}

fn revoked_head() -> FinalUseRevocations {
    FinalUseRevocations {
        authority_epoch: 7,
        revision: 2,
        revoked_grant_ids: BTreeSet::from([GRANT_ID.to_string()]),
    }
}

#[tokio::test]
async fn verifier_only_recovery_does_not_claim_a_publication_fence() {
    let fixture = Fixture::new(GrantBehavior::Valid).await;
    let root = fixture.layout.cognitive_root().canonicalize().unwrap();
    let (arrived, resume) = pause_at_rename(&root);
    let owner = fixture.owner.clone();
    let revoker = std::thread::spawn(move || {
        arrived.recv_timeout(Duration::from_secs(5)).unwrap();
        let outcome = owner.update_revocations(revoked_head());
        resume.send(()).unwrap();
        outcome
    });
    let store = CognitiveStore::open_with_recovery(
        &fixture.layout,
        CognitiveRecoveryRequirement::ExactCurrentCut(&fixture.anchor),
        &fixture.lease,
        &fixture,
    )
    .await
    .expect("legacy verifier-only boundary permits this ordering");
    assert_eq!(revoker.join().unwrap(), Ok(()));
    assert_ne!(store.path(), fixture.predecessor.as_path());
    assert_eq!(
        super::super::resolve_active_database_path(&root).unwrap(),
        store.path().to_path_buf()
    );
    assert!(
        fixture
            .verify(&fixture.lease, &fixture.lease.agent_id)
            .is_err()
    );
    store.close().await;
}

#[tokio::test]
async fn guarded_recovery_fences_revocation_through_actual_pointer_rename() {
    let fixture = Fixture::new(GrantBehavior::Valid).await;
    let root = fixture.layout.cognitive_root().canonicalize().unwrap();
    let (arrived, resume) = pause_at_rename(&root);
    let owner = fixture.owner.clone();
    let revoker = std::thread::spawn(move || {
        arrived.recv_timeout(Duration::from_secs(5)).unwrap();
        let outcome = owner.update_revocations(revoked_head());
        resume.send(()).unwrap();
        outcome
    });
    let store = fixture.recover_guarded().await.expect("guarded recovery");
    assert_eq!(
        revoker.join().unwrap(),
        Err(FinalUseError::DispatchInProgress)
    );
    assert_eq!(
        super::super::resolve_active_database_path(&root).unwrap(),
        store.path().to_path_buf()
    );
    assert_eq!(store.recovery_anchor().await.unwrap(), fixture.anchor);
    fixture.owner.update_revocations(revoked_head()).unwrap();
    assert!(
        fixture
            .verify(&fixture.lease, &fixture.lease.agent_id)
            .is_err()
    );
    store.close().await;
}

#[tokio::test]
async fn revoked_or_mismatched_publication_grant_never_changes_pointer() {
    for behavior in [
        GrantBehavior::RevokeBeforeClaim,
        GrantBehavior::WrongBinding,
    ] {
        let fixture = Fixture::new(behavior).await;
        let result = fixture.recover_guarded().await;
        assert!(matches!(
            result,
            Err(CognitiveRecoveryError::AccessDenied(_))
        ));
        let root = fixture.layout.cognitive_root();
        assert_eq!(
            super::super::resolve_active_database_path(root).unwrap(),
            fixture.predecessor
        );
        assert!(fs::read_dir(root).unwrap().all(|entry| {
            let name = entry.unwrap().file_name().to_string_lossy().into_owned();
            !name.starts_with(COGNITIVE_RECOVERED_DB_PREFIX)
                && !name.starts_with(&format!("{COGNITIVE_ACTIVE_DB_POINTER}.tmp-"))
        }));
    }
}

#[tokio::test]
async fn recovery_publication_nonce_is_not_reused_for_another_candidate() {
    let fixture = Fixture::new(GrantBehavior::Valid).await;
    let store = fixture.recover_guarded().await.unwrap();
    let active = store.path().to_path_buf();
    store.close().await;
    let result = fixture.recover_guarded().await;
    assert!(matches!(
        result,
        Err(CognitiveRecoveryError::AccessDenied(_))
    ));
    assert_eq!(
        super::super::resolve_active_database_path(fixture.layout.cognitive_root()).unwrap(),
        active
    );
}

#[tokio::test]
async fn guarded_post_rename_sync_failure_retains_active_candidate_and_claim() {
    let fixture = Fixture::new(GrantBehavior::Valid).await;
    let root = fixture.layout.cognitive_root().canonicalize().unwrap();
    assert!(FAIL_DIRECTORY_SYNC.lock().unwrap().insert(root.clone()));
    let result = fixture.recover_guarded().await;
    assert!(matches!(
        result,
        Err(CognitiveRecoveryError::Indeterminate(ref message))
            if message.contains("qualification directory fsync failure")
    ));
    let active = super::super::resolve_active_database_path(&root).unwrap();
    assert_ne!(active, fixture.predecessor);
    assert!(active.is_file());
    assert!(fixture.predecessor.is_file());
    // This traverses the actual recovery error/cleanup path, then opens the
    // database which the successful pointer rename made active.
    let retained = CognitiveStore::open(&fixture.layout).await.unwrap();
    assert_eq!(retained.path(), active.as_path());
    assert_eq!(retained.recovery_anchor().await.unwrap(), fixture.anchor);
    retained.close().await;

    // An uncertain effect does not refund its nonce. A fresh inactive candidate
    // from this denied retry is cleaned up without deleting the active one.
    let retry = fixture.recover_guarded().await;
    assert!(matches!(
        retry,
        Err(CognitiveRecoveryError::AccessDenied(_))
    ));
    assert_eq!(
        super::super::resolve_active_database_path(&root).unwrap(),
        active
    );
    let recovered: Vec<_> = fs::read_dir(&root)
        .unwrap()
        .map(|entry| entry.unwrap().path())
        .filter(|path| {
            path.file_name()
                .and_then(|name| name.to_str())
                .is_some_and(valid_recovered_database_filename)
        })
        .collect();
    assert_eq!(recovered, vec![active]);
    assert!(fs::read_dir(&root).unwrap().all(|entry| {
        !entry
            .unwrap()
            .file_name()
            .to_string_lossy()
            .starts_with(&format!("{COGNITIVE_ACTIVE_DB_POINTER}.tmp-"))
    }));
    // The callback error releases the active-effect guard.
    fixture.owner.update_revocations(revoked_head()).unwrap();
}

#[tokio::test]
async fn recovery_error_keeps_exclusive_store_owner_through_reconciliation() {
    let fixture = Fixture::new(GrantBehavior::Valid).await;
    let root = fixture.layout.cognitive_root().canonicalize().unwrap();
    assert!(FAIL_DIRECTORY_SYNC.lock().unwrap().insert(root.clone()));
    let (ready, arrived) = mpsc::sync_channel(1);
    let (resume, paused) = mpsc::sync_channel(1);
    assert!(
        RECONCILIATION_HOOKS
            .lock()
            .unwrap()
            .insert(
                root.clone(),
                RenameHook {
                    ready,
                    resume: paused
                }
            )
            .is_none()
    );
    let contender = std::thread::spawn(move || {
        arrived.recv_timeout(Duration::from_secs(5)).unwrap();
        let admission = super::super::CognitiveStoreOpenGuard::acquire_exclusive(&root);
        let fenced = matches!(
            &admission,
            Err(CognitiveStoreError::Unavailable(message))
                if message.contains("cannot fence active store handles")
        );
        drop(admission);
        resume.send(()).unwrap();
        fenced
    });
    let result = fixture.recover_guarded().await;
    assert!(matches!(
        result,
        Err(CognitiveRecoveryError::Indeterminate(_))
    ));
    assert!(
        contender.join().unwrap(),
        "recovery cleanup must still exclude a second actual store owner"
    );
}
