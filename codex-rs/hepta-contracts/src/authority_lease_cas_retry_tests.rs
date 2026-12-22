//! Owner-CAS retries retain the predecessor revision across durable state transitions.

use super::*;
use pretty_assertions::assert_eq;

struct FixedClock;

impl AuthorityClock for FixedClock {
    fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
        Ok(2_000)
    }
}

fn open_registry(
    directory: &Path,
    frontier: AuthorityLeaseFrontier,
) -> Result<AuthorityLeaseRegistry, AuthorityLeaseError> {
    AuthorityLeaseRegistry::open_state_dir_with_clock(
        &directory.join("owner"),
        "cas-retry-owner".to_string(),
        frontier,
        Arc::new(FixedClock),
    )
}

fn fixture() -> Result<(tempfile::TempDir, AuthorityLeaseRegistry), Box<dyn std::error::Error>> {
    let directory = tempfile::tempdir()?;
    let registry = open_registry(
        directory.path(),
        AuthorityLeaseFrontier::for_empty_epoch(/*authority_epoch*/ 7)?,
    )?;
    Ok((directory, registry))
}

fn lease(revision: u64) -> AuthorityLease {
    AuthorityLease {
        schema_version: LEASE_SCHEMA_VERSION,
        lease_id: "cas-retry-lease".to_string(),
        authority_epoch: 7,
        revision,
        binding: AuthorityLeaseBinding {
            principal_id: "cas-retry-principal".to_string(),
            operation_class: "provider.read".to_string(),
            destination_id: "provider:local".to_string(),
            scope_sha256: [2; 32],
            payload_sha256: [3; 32],
        },
        issued_at_unix_ms: 1_000,
        expires_at_unix_ms: 30_000,
    }
}

fn assert_rejected_retry(
    registry: &AuthorityLeaseRegistry,
    directory: &Path,
    desired: &AuthorityLease,
    expected_revision: u64,
) -> Result<(), Box<dyn std::error::Error>> {
    let frontier = registry.frontier()?;
    let state_path = directory.join("owner/authority-leases.json");
    let state_bytes = std::fs::read(&state_path)?;
    assert_eq!(
        registry.put_lease(desired.clone(), expected_revision),
        Err(AuthorityLeaseError::RevisionMismatch)
    );
    assert_eq!(registry.frontier()?, frontier);
    assert_eq!(std::fs::read(&state_path)?, state_bytes);
    assert_eq!(
        registry
            .read_lease(&desired.lease_id)?
            .map(|read| read.lease),
        Some(desired.clone())
    );
    Ok(())
}

#[test]
fn identical_creation_retry_requires_the_original_predecessor()
-> Result<(), Box<dyn std::error::Error>> {
    let (directory, registry) = fixture()?;
    let desired = lease(/*revision*/ 1);
    let created = registry.put_lease(desired.clone(), /*expected_revision*/ 0)?;
    assert_eq!(
        registry.put_lease(desired.clone(), /*expected_revision*/ 0)?,
        created
    );
    for expected_revision in [1, 99, u64::MAX] {
        assert_rejected_retry(&registry, directory.path(), &desired, expected_revision)?;
    }
    assert_eq!(
        registry.put_lease(desired, /*expected_revision*/ 0)?,
        created
    );
    Ok(())
}

#[test]
fn identical_replacement_retry_requires_the_original_predecessor()
-> Result<(), Box<dyn std::error::Error>> {
    let (directory, registry) = fixture()?;
    registry.put_lease(lease(/*revision*/ 1), /*expected_revision*/ 0)?;
    let desired = lease(/*revision*/ 2);
    let replaced = registry.put_lease(desired.clone(), /*expected_revision*/ 1)?;
    assert_eq!(
        registry.put_lease(desired.clone(), /*expected_revision*/ 1)?,
        replaced
    );
    for expected_revision in [0, 2, 99, u64::MAX] {
        assert_rejected_retry(&registry, directory.path(), &desired, expected_revision)?;
    }
    assert_eq!(
        registry.put_lease(desired, /*expected_revision*/ 1)?,
        replaced
    );
    Ok(())
}

#[test]
fn identical_retry_checks_the_predecessor_after_reopening() -> Result<(), Box<dyn std::error::Error>>
{
    let (directory, registry) = fixture()?;
    registry.put_lease(lease(/*revision*/ 1), /*expected_revision*/ 0)?;
    let desired = lease(/*revision*/ 2);
    let replaced = registry.put_lease(desired.clone(), /*expected_revision*/ 1)?;
    let frontier = registry.frontier()?;
    drop(registry);

    let reopened = open_registry(directory.path(), frontier)?;
    assert_eq!(
        reopened.put_lease(desired.clone(), /*expected_revision*/ 1)?,
        replaced
    );
    assert_rejected_retry(
        &reopened,
        directory.path(),
        &desired,
        /*expected_revision*/ 0,
    )?;
    assert_rejected_retry(
        &reopened,
        directory.path(),
        &desired,
        /*expected_revision*/ 2,
    )?;
    assert_eq!(reopened.frontier()?, frontier);
    Ok(())
}

#[test]
fn identical_retry_preserves_the_pruned_lease_predecessor() -> Result<(), Box<dyn std::error::Error>>
{
    let (directory, registry) = fixture()?;
    let mut expired = lease(/*revision*/ 1);
    expired.expires_at_unix_ms = 1_500;
    registry.put_lease(expired, /*expected_revision*/ 0)?;
    assert_eq!(registry.prune_expired_leases(/*max_to_prune*/ 1)?, 1);

    let desired = lease(/*revision*/ 2);
    let renewed = registry.put_lease(desired.clone(), /*expected_revision*/ 1)?;
    assert_rejected_retry(
        &registry,
        directory.path(),
        &desired,
        /*expected_revision*/ 0,
    )?;
    assert_rejected_retry(
        &registry,
        directory.path(),
        &desired,
        /*expected_revision*/ 2,
    )?;
    assert_eq!(
        registry.put_lease(desired, /*expected_revision*/ 1)?,
        renewed
    );
    Ok(())
}
