use std::sync::Arc;
use std::sync::Mutex;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

use codex_hepta_context_compiler::ContextAdmissionBindingV2;
use codex_hepta_context_compiler::ContextRoleV2;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::AuthorityFrontierStore;
use codex_hepta_contracts::AuthorityTrustError;
use codex_hepta_contracts::authority_lease::AuthorityLeaseFrontier;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use pretty_assertions::assert_eq;

use super::*;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;

struct Clock(AtomicU64);
impl AuthorityClock for Clock {
    fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
        Ok(self.0.load(Ordering::SeqCst))
    }
}
struct Frontier(Mutex<AuthorityLeaseFrontier>);
impl AuthorityFrontierStore<AuthorityLeaseFrontier> for Frontier {
    fn load(&self, _: &str) -> Result<AuthorityLeaseFrontier, AuthorityTrustError> {
        self.0
            .lock()
            .map(|value| *value)
            .map_err(|_| AuthorityTrustError::Unavailable)
    }
    fn compare_and_set(
        &self,
        _: &str,
        expected: &AuthorityLeaseFrontier,
        next: &AuthorityLeaseFrontier,
    ) -> Result<(), AuthorityTrustError> {
        let mut current = self
            .0
            .lock()
            .map_err(|_| AuthorityTrustError::Unavailable)?;
        if *current != *expected {
            return Err(AuthorityTrustError::Conflict);
        }
        *current = *next;
        Ok(())
    }
}
struct Owner {
    registry: AuthorityLeaseRegistry,
    clock: Arc<Clock>,
    frontier: Arc<Frontier>,
    directory: tempfile::TempDir,
}
impl Owner {
    fn open() -> TestResult<Self> {
        let directory = tempfile::tempdir()?;
        let clock = Arc::new(Clock(AtomicU64::new(2_000)));
        let frontier = Arc::new(Frontier(Mutex::new(
            AuthorityLeaseFrontier::for_empty_epoch(1)?,
        )));
        let registry = AuthorityLeaseRegistry::open_state_dir_with_trust(
            &directory.path().join("authority"),
            "context-owner".into(),
            clock.clone(),
            frontier.clone(),
        )?;
        Ok(Self {
            registry,
            clock,
            frontier,
            directory,
        })
    }
}
fn id(value: &str) -> StableId {
    StableId::new(value).expect("test ID")
}
fn record(value: &str) -> ContextAdmissionRecordV2 {
    ContextAdmissionRecordV2::new(
        id(value),
        ContextAdmissionBindingV2 {
            item_id: id(value),
            role: ContextRoleV2::UntrustedEvidence,
            content_digest: Digest32::of_bytes(value.as_bytes()),
            source_digest: Digest32::of_bytes(b"actual-source-receipt"),
            generation_vector_digest: Digest32::of_bytes(b"generation"),
            scope_digest: Digest32::of_bytes(b"original-scope"),
            authority_domain_digest: Digest32::of_bytes(b"original-domain"),
            contains_secret: false,
        },
        1_000,
        5_000,
    )
    .expect("test record")
}

#[test]
fn issuer_commits_one_exact_record_without_renewing_or_hiding_a_write() -> TestResult {
    let owner = Owner::open()?;
    let mut secret = record("secret");
    secret.contains_secret = true;
    secret.record_digest = secret.compute_digest();
    let before = owner.registry.frontier()?;
    assert!(
        issue_context_admission_record_v1(&owner.registry, "principal".into(), 1, &secret).is_err()
    );
    assert_eq!(owner.registry.frontier()?, before);
    let selected = record("selected");
    let issued =
        issue_context_admission_record_v1(&owner.registry, "principal".into(), 1, &selected)?;
    assert_eq!(issued.lease.lease_id, selected.admission_id.as_str());
    assert_eq!(
        issued.lease.binding.payload_sha256,
        *selected.record_digest.as_array()
    );
    let verifier = owner.registry.verifier();
    let token = verifier.verify_use(&issued.lease.lease_id, 1, &issued.lease.binding)?;
    assert_eq!(
        verifier.with_verified_use(token, &issued.lease.binding, || 31)?,
        31
    );
    let committed = owner.registry.frontier()?;
    let repeated = issue_context_admission_record_v1(
        &owner.registry,
        "principal".into(),
        /*authority_epoch*/ 1,
        &selected,
    )?;
    assert_eq!(repeated, issued);
    assert_eq!(owner.registry.frontier()?, committed);
    let mut replacement = selected.clone();
    replacement.expires_unix_ms += 1;
    replacement.record_digest = replacement.compute_digest();
    assert!(
        issue_context_admission_record_v1(&owner.registry, "principal".into(), 1, &replacement)
            .is_err()
    );
    assert_eq!(owner.registry.frontier()?, committed);
    owner
        .clock
        .0
        .store(selected.expires_unix_ms, Ordering::SeqCst);
    assert!(
        issue_context_admission_record_v1(&owner.registry, "principal".into(), 1, &record("late"))
            .is_err()
    );
    assert_eq!(owner.registry.frontier()?, committed);
    Ok(())
}

#[path = "generation_memory_authority_read_tests.rs"]
mod read_tests;
