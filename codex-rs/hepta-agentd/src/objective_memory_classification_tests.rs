//! The clock/frontier service is a fixture; every lease mutation below uses
//! the original durable registry, including replacement, revoke and cold open.

use std::sync::Mutex;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::AuthorityFrontierStore;
use codex_hepta_contracts::AuthorityTrustError;
use codex_hepta_contracts::authority_lease::AuthorityLeaseFrontier;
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
            .map(|row| *row)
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
struct Authority {
    registry: Arc<AuthorityLeaseRegistry>,
    clock: Arc<Clock>,
    frontier: Arc<Frontier>,
    directory: tempfile::TempDir,
}
impl Authority {
    fn open() -> TestResult<Self> {
        let directory = tempfile::tempdir()?;
        let clock = Arc::new(Clock(AtomicU64::new(2_000)));
        let frontier = Arc::new(Frontier(Mutex::new(
            AuthorityLeaseFrontier::for_empty_epoch(1)?,
        )));
        let registry = Arc::new(AuthorityLeaseRegistry::open_state_dir_with_trust(
            &directory.path().join("authority"),
            "classification-owner".into(),
            clock.clone(),
            frontier.clone(),
        )?);
        Ok(Self {
            registry,
            clock,
            frontier,
            directory,
        })
    }

    fn pin(
        &self,
        row: &AgentdMemoryClassificationRecordV1,
    ) -> Result<Arc<AgentdMemoryClassificationOwnerV1>, AgentdError> {
        AgentdMemoryClassificationOwnerV1::pin(
            &self.registry,
            row.binding.principal.clone(),
            1,
            row.binding.scope_digest,
            row.binding.authority_domain_digest,
            row.binding.policy_digest,
            vec![row.clone()],
        )
    }
}
fn id(value: &str) -> StableId {
    StableId::new(value).expect("test identity")
}
fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}
fn record() -> AgentdMemoryClassificationRecordV1 {
    AgentdMemoryClassificationRecordV1::new(
        id("classification-record"),
        AgentdMemoryClassificationBindingV1 {
            memory_id: id("memory-item"),
            memory_revision: 7,
            content_digest: digest("exact content"),
            principal: id("actual-principal"),
            scope_digest: digest("original-scope"),
            authority_domain_digest: digest("original-domain"),
            policy_digest: digest("explicit-label-policy"),
            evidence_digest: digest("explicit-label-evidence"),
            classification: AgentdMemoryClassificationV1::ContextEligible,
        },
        1_000,
        5_000,
    )
    .expect("explicit classification")
}

#[test]
fn classification_digest_binds_every_field_and_original_lifetime_bound() -> TestResult {
    let row = record();
    for field in 0..13 {
        let mut changed = row.clone();
        match field {
            0 => changed.classification_id = id("other-classification"),
            1 => changed.binding.memory_id = id("other-memory"),
            2 => changed.binding.memory_revision += 1,
            3 => changed.binding.content_digest = digest("different bytes"),
            4 => changed.binding.principal = id("foreign-principal"),
            5 => changed.binding.scope_digest = digest("foreign-scope"),
            6 => changed.binding.authority_domain_digest = digest("foreign-domain"),
            7 => changed.binding.policy_digest = digest("foreign-policy"),
            8 => changed.binding.evidence_digest = digest("foreign-evidence"),
            9 => changed.binding.classification = AgentdMemoryClassificationV1::ContainsSecret,
            10 => changed.issued_unix_ms += 1,
            11 => changed.expires_unix_ms += 1,
            12 => changed.record_digest = digest("forged-complete-digest"),
            _ => unreachable!(),
        }
        assert!(changed.validate_shape().is_err(), "unbound field {field}");
    }
    let mut too_long = row.clone();
    too_long.expires_unix_ms = too_long.issued_unix_ms + MAX_AUTHORITY_LEASE_LIFETIME_MS + 1;
    too_long.record_digest = too_long.compute_digest();
    assert!(too_long.validate_shape().is_err());
    assert_eq!(row.record_digest, record().record_digest);
    Ok(())
}

#[test]
fn classification_issuer_uses_cas0_and_explicit_denials_are_not_eligibility() -> TestResult {
    let authority = Authority::open()?;
    let row = record();
    let issued = issue_memory_classification_record_v1(&authority.registry, 1, &row)?;
    assert_eq!(issued.lease.revision, 1);
    assert_eq!(
        issued.lease.binding.operation_class,
        "memory-content-classification-v1"
    );
    assert_eq!(
        issued.lease.binding.payload_sha256,
        *row.record_digest.as_array()
    );
    let committed = authority.registry.frontier()?;
    issue_memory_classification_record_v1(&authority.registry, 1, &row)?;
    assert_eq!(
        authority.registry.frontier()?,
        committed,
        "original exact-repeat semantics"
    );
    let mut renewal = row.clone();
    renewal.expires_unix_ms += 1;
    renewal.record_digest = renewal.compute_digest();
    assert!(issue_memory_classification_record_v1(&authority.registry, 1, &renewal).is_err());
    assert!(issue_memory_classification_record_v1(&authority.registry, 2, &row).is_err());
    assert_eq!(authority.registry.frontier()?, committed);
    for (name, classification) in [
        ("unknown-label", AgentdMemoryClassificationV1::Unknown),
        ("secret-label", AgentdMemoryClassificationV1::ContainsSecret),
    ] {
        let mut denial = row.clone();
        denial.classification_id = id(name);
        denial.binding.classification = classification;
        denial.record_digest = denial.compute_digest();
        issue_memory_classification_record_v1(&authority.registry, 1, &denial)?;
        authority.pin(&denial)?;
    }
    Ok(())
}

#[test]
fn classification_pin_requires_original_namespace_principal_policy_and_complete_records()
-> TestResult {
    let authority = Authority::open()?;
    let row = record();
    assert!(
        authority.pin(&row).is_err(),
        "unissued labels are not admitted"
    );
    issue_memory_classification_record_v1(&authority.registry, 1, &row)?;
    let before = authority.registry.frontier()?;
    for fault in 0..8 {
        let mut rows = vec![row.clone()];
        let mut principal = row.binding.principal.clone();
        let mut epoch = 1;
        let mut scope = row.binding.scope_digest;
        let mut domain = row.binding.authority_domain_digest;
        let mut policy = row.binding.policy_digest;
        match fault {
            0 => principal = id("other-principal"),
            1 => epoch = 2,
            2 => scope = digest("other-scope"),
            3 => domain = digest("other-domain"),
            4 => policy = digest("other-policy"),
            5 => rows.clear(),
            6 => rows.push(row.clone()),
            7 => rows = vec![row.clone(); MAX_CONTEXT_CANDIDATES_V2 + 1],
            _ => unreachable!(),
        }
        assert!(
            AgentdMemoryClassificationOwnerV1::pin(
                &authority.registry,
                principal,
                epoch,
                scope,
                domain,
                policy,
                rows,
            )
            .is_err(),
            "fault {fault}"
        );
    }
    authority.pin(&row)?.current()?;
    assert_eq!(
        authority.registry.frontier()?,
        before,
        "all reads preserve the writer"
    );
    Ok(())
}

#[test]
fn classification_current_rejects_selected_mutations_time_and_epoch() -> TestResult {
    for fault in 0..5 {
        let authority = Authority::open()?;
        let row = record();
        let issued = issue_memory_classification_record_v1(&authority.registry, 1, &row)?;
        let pinned = authority.pin(&row)?;
        match fault {
            0 => {
                authority
                    .registry
                    .revoke(row.classification_id.as_str(), 1, [7; 32])?;
            }
            1 => {
                let mut replacement = issued.lease;
                replacement.revision += 1;
                authority.registry.put_lease(replacement, 1)?;
            }
            2 => {
                authority
                    .registry
                    .advance_epoch(authority.registry.frontier()?.store_revision, 2)?;
            }
            3 => authority
                .clock
                .0
                .store(row.expires_unix_ms, Ordering::SeqCst),
            4 => authority.clock.0.store(1_999, Ordering::SeqCst),
            _ => unreachable!(),
        }
        let before = authority.registry.frontier()?;
        assert!(pinned.current().is_err(), "fault {fault}");
        assert_eq!(authority.registry.frontier()?, before);
    }
    Ok(())
}

#[test]
fn classification_cold_reopen_cannot_adopt_the_original_weak_writer() -> TestResult {
    let authority = Authority::open()?;
    let row = record();
    issue_memory_classification_record_v1(&authority.registry, 1, &row)?;
    let pinned = authority.pin(&row)?;
    let original = pinned.current()?;
    assert_eq!(Arc::strong_count(&authority.registry), 1);
    drop(authority.registry);
    assert!(pinned.current().is_err());
    let reopened = Arc::new(AuthorityLeaseRegistry::open_state_dir_with_trust(
        &authority.directory.path().join("authority"),
        "classification-owner".into(),
        authority.clock,
        authority.frontier,
    )?);
    let fresh = AgentdMemoryClassificationOwnerV1::pin(
        &reopened,
        row.binding.principal.clone(),
        1,
        row.binding.scope_digest,
        row.binding.authority_domain_digest,
        row.binding.policy_digest,
        vec![row],
    )?;
    assert_eq!(fresh.current()?.leases, original.leases);
    assert!(
        pinned.current().is_err(),
        "a new owner does not repair the old capability"
    );
    Ok(())
}
