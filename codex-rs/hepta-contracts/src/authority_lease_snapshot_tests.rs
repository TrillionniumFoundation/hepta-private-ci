//! Coherent reads over the real durable lease owner and its mutation fence.

use super::*;
use pretty_assertions::assert_eq;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;
use std::sync::mpsc;
use std::time::Duration;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;

struct Clock(AtomicU64);

impl AuthorityClock for Clock {
    fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
        Ok(self.0.load(Ordering::SeqCst))
    }
}

struct Frontier(Mutex<AuthorityLeaseFrontier>);

impl AuthorityFrontierStore<AuthorityLeaseFrontier> for Frontier {
    fn load(&self, _owner_id: &str) -> Result<AuthorityLeaseFrontier, AuthorityTrustError> {
        self.0
            .lock()
            .map(|value| *value)
            .map_err(|_| AuthorityTrustError::Unavailable)
    }

    fn compare_and_set(
        &self,
        _owner_id: &str,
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
            "snapshot-owner".into(),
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

fn lease() -> AuthorityLease {
    AuthorityLease {
        schema_version: 1,
        lease_id: "snapshot-lease".into(),
        authority_epoch: 1,
        revision: 1,
        binding: AuthorityLeaseBinding {
            principal_id: "consumer".into(),
            operation_class: "context.read".into(),
            destination_id: "context.compiler".into(),
            scope_sha256: [1; 32],
            payload_sha256: [2; 32],
        },
        issued_at_unix_ms: 1_000,
        expires_at_unix_ms: 5_000,
    }
}

/// Independent original read APIs are a reference only while this test owns
/// the administrative handle and performs no concurrent mutation.
fn original_reads(
    registry: &AuthorityLeaseRegistry,
) -> Result<AuthorityLeaseSnapshotV1, AuthorityLeaseError> {
    Ok(AuthorityLeaseSnapshotV1 {
        owner_id: registry.owner_id().to_owned(),
        lease_id: "snapshot-lease".into(),
        frontier: registry.frontier()?,
        lease: registry.read_lease("snapshot-lease")?,
        revocation: registry.read_revocation("snapshot-lease")?,
    })
}

#[test]
fn snapshot_retains_one_cut_through_cas_revocation_and_cold_reopen() -> TestResult {
    let owner = Owner::open()?;
    let verifier = owner.registry.verifier();
    assert_eq!(
        verifier.read_snapshot("snapshot-lease")?,
        original_reads(&owner.registry)?
    );
    let original = lease();
    owner
        .registry
        .put_lease(original.clone(), /*expected_revision*/ 0)?;
    let before = verifier.read_snapshot(&original.lease_id)?;
    assert_eq!(before, original_reads(&owner.registry)?);
    let stale_token =
        verifier.verify_use(&original.lease_id, original.revision, &original.binding)?;

    let mut replacement = original.clone();
    replacement.revision += 1;
    replacement.binding.payload_sha256 = [3; 32];
    owner
        .registry
        .put_lease(replacement.clone(), original.revision)?;
    let replaced = verifier.read_snapshot(&original.lease_id)?;
    assert_eq!(replaced, original_reads(&owner.registry)?);
    assert_ne!(before, replaced);
    assert_eq!(
        verifier.with_verified_use(stale_token, &original.binding, || ()),
        Err(AuthorityLeaseError::RevisionMismatch)
    );

    owner
        .registry
        .revoke(&replacement.lease_id, replacement.revision, [4; 32])?;
    let revoked = verifier.read_snapshot(&original.lease_id)?;
    assert_eq!(revoked, original_reads(&owner.registry)?);
    assert_ne!(replaced, revoked);
    assert_eq!(
        verifier
            .verify_use(
                &replacement.lease_id,
                replacement.revision + 1,
                &replacement.binding
            )
            .err(),
        Some(AuthorityLeaseError::Revoked)
    );
    assert_eq!(
        before.lease.as_ref().map(|read| &read.lease),
        Some(&original)
    );

    drop(verifier);
    drop(owner.registry);
    let reopened = AuthorityLeaseRegistry::open_state_dir_with_trust(
        &owner.directory.path().join("authority"),
        "snapshot-owner".into(),
        owner.clock,
        owner.frontier,
    )?;
    assert_eq!(
        reopened.verifier().read_snapshot(&original.lease_id)?,
        revoked
    );
    Ok(())
}

#[test]
fn snapshot_preserves_expired_read_and_pruned_revision_lineage() -> TestResult {
    let owner = Owner::open()?;
    let original = lease();
    owner
        .registry
        .put_lease(original.clone(), /*expected_revision*/ 0)?;
    let verifier = owner.registry.verifier();
    let before = verifier.read_snapshot(&original.lease_id)?;
    let stale_token =
        verifier.verify_use(&original.lease_id, original.revision, &original.binding)?;
    owner
        .clock
        .0
        .store(original.expires_at_unix_ms, Ordering::SeqCst);
    assert_eq!(verifier.read_snapshot(&original.lease_id)?, before);
    assert_eq!(
        verifier
            .verify_use(&original.lease_id, original.revision, &original.binding)
            .err(),
        Some(AuthorityLeaseError::Expired)
    );
    assert_eq!(owner.registry.prune_expired_leases(/*max_to_prune*/ 1)?, 1);
    let pruned = verifier.read_snapshot(&original.lease_id)?;
    assert_eq!(pruned, original_reads(&owner.registry)?);
    assert!(pruned.lease.is_none());
    assert_ne!(pruned.frontier, before.frontier);
    assert_eq!(
        owner
            .registry
            .put_lease(original.clone(), /*expected_revision*/ 0),
        Err(AuthorityLeaseError::RevisionMismatch)
    );

    let mut renewed = original.clone();
    renewed.revision += 1;
    renewed.issued_at_unix_ms = 5_000;
    renewed.expires_at_unix_ms = 10_000;
    owner.registry.put_lease(renewed, original.revision)?;
    assert_eq!(
        verifier.read_snapshot(&original.lease_id)?,
        original_reads(&owner.registry)?
    );
    assert_eq!(
        verifier.with_verified_use(stale_token, &original.binding, || ()),
        Err(AuthorityLeaseError::RevisionMismatch)
    );

    let frontier = owner.registry.frontier()?;
    owner
        .registry
        .advance_epoch(frontier.store_revision, /*new_authority_epoch*/ 2)?;
    let advanced = verifier.read_snapshot(&original.lease_id)?;
    assert_eq!(advanced, original_reads(&owner.registry)?);
    assert!(advanced.lease.is_none());
    assert!(advanced.revocation.is_none());
    assert_ne!(advanced.frontier, pruned.frontier);
    Ok(())
}

#[test]
fn snapshot_never_combines_two_actual_writer_cuts() -> TestResult {
    let owner = Owner::open()?;
    owner.registry.put_lease(lease(), /*expected_revision*/ 0)?;
    let verifier = owner.registry.verifier();
    let mut before = original_reads(&owner.registry)?;
    std::thread::scope(|scope| {
        let (start_tx, start_rx) = mpsc::channel();
        let (done_tx, done_rx) = mpsc::channel();
        let worker = scope.spawn(move || {
            let _directory = owner.directory;
            let registry = owner.registry;
            let mut current = lease();
            for step in 0_u8..18 {
                start_rx
                    .recv_timeout(Duration::from_secs(5))
                    .map_err(|_| AuthorityLeaseError::Unavailable)?;
                let result = (|| {
                    match step {
                        0..=15 => {
                            let previous = current.revision;
                            current.revision += 1;
                            current.binding.payload_sha256 = [step + 3; 32];
                            registry.put_lease(current.clone(), previous)?;
                        }
                        16 => {
                            registry.revoke(&current.lease_id, current.revision, [9; 32])?;
                        }
                        17 => {
                            let frontier = registry.frontier()?;
                            registry.advance_epoch(
                                frontier.store_revision,
                                /*new_authority_epoch*/ 2,
                            )?;
                        }
                        _ => unreachable!(),
                    }
                    original_reads(&registry)
                })();
                done_tx
                    .send(result)
                    .map_err(|_| AuthorityLeaseError::Unavailable)?;
            }
            Ok::<_, AuthorityLeaseError>(())
        });

        let read_result = (|| -> TestResult {
            for _ in 0..18 {
                start_tx.send(())?;
                let observed = verifier.read_snapshot("snapshot-lease")?;
                let after = done_rx.recv_timeout(Duration::from_secs(5))??;
                assert!(
                    observed == before || observed == after,
                    "snapshot combines separate writer cuts: {observed:?}; before: {before:?}; after: {after:?}"
                );
                before = after;
            }
            Ok(())
        })();
        // Close the writer's input and join before propagating any read error.
        // Scope also joins on an assertion panic; its local sender drops first.
        drop(start_tx);
        let write_result = worker.join();
        read_result?;
        write_result.map_err(|_| "authority snapshot writer panicked")??;
        assert_eq!(verifier.read_snapshot("snapshot-lease")?, before);
        Ok(())
    })
}

#[test]
fn snapshot_rejects_invalid_ids_and_actual_frontier_failure() -> TestResult {
    let owner = Owner::open()?;
    owner.registry.put_lease(lease(), /*expected_revision*/ 0)?;
    let verifier = owner.registry.verifier();
    for invalid in ["", "two leases", "lease?other", "lease\0suffix"] {
        assert_eq!(
            verifier.read_snapshot(invalid),
            Err(AuthorityLeaseError::InvalidLease)
        );
    }
    assert_eq!(
        verifier.read_snapshot(&"a".repeat(129)),
        Err(AuthorityLeaseError::InvalidLease)
    );

    *owner
        .frontier
        .0
        .lock()
        .map_err(|_| "external frontier poisoned")? = AuthorityLeaseFrontier::for_empty_epoch(2)?;
    assert_eq!(
        owner.registry.revoke(
            "snapshot-lease",
            /*expected_revision*/ 1,
            /*reason_sha256*/ [7; 32]
        ),
        Err(AuthorityLeaseError::AntiRollbackViolation)
    );
    assert_eq!(
        verifier.read_snapshot("snapshot-lease"),
        Err(AuthorityLeaseError::Unavailable)
    );
    assert_eq!(
        verifier
            .verify_use(
                "snapshot-lease",
                /*expected_revision*/ 1,
                &lease().binding
            )
            .err(),
        Some(AuthorityLeaseError::Unavailable)
    );
    Ok(())
}

#[path = "authority_lease_scope_tests.rs"]
mod scope_tests;
