use super::*;
use pretty_assertions::assert_eq;
use std::os::unix::fs::PermissionsExt;
use std::sync::mpsc;
use std::time::Duration;

#[test]
fn fifo_snapshot_is_rejected_without_waiting_for_a_writer() {
    let directory = tempfile::tempdir().unwrap();
    std::fs::set_permissions(
        directory.path(),
        std::fs::Permissions::from_mode(/*mode*/ 0o700),
    )
    .unwrap();
    let root = prepare_directory(directory.path()).unwrap();
    #[cfg(target_vendor = "apple")]
    assert!(
        std::process::Command::new("mkfifo")
            .args(["-m", "600"])
            .arg(directory.path().join("authority-leases.json"))
            .status()
            .expect("create FIFO fixture")
            .success()
    );
    #[cfg(not(target_vendor = "apple"))]
    let device = 0;
    #[cfg(not(target_vendor = "apple"))]
    rustix::fs::mknodat(
        &root,
        "authority-leases.json",
        rustix::fs::FileType::Fifo,
        rustix::fs::Mode::RUSR | rustix::fs::Mode::WUSR,
        device,
    )
    .unwrap();
    assert!(std::os::unix::fs::FileTypeExt::is_fifo(
        &std::fs::symlink_metadata(directory.path().join("authority-leases.json"))
            .unwrap()
            .file_type()
    ));
    let (tx, rx) = mpsc::channel();
    let worker = std::thread::spawn(move || {
        let result = open_private(&root, "authority-leases.json", Access::Read).map(|_| ());
        tx.send(result).unwrap();
        drop(directory);
    });
    assert_eq!(
        rx.recv_timeout(Duration::from_secs(/*secs*/ 2))
            .expect("FIFO snapshot open waited for a writer"),
        Err(AuthorityLeaseError::UnsafeStateDirectory)
    );
    worker.join().unwrap();
}

#[test]
fn revocation_retry_at_revision_limit_requires_the_exact_predecessor() {
    let directory = tempfile::tempdir().unwrap();
    std::fs::set_permissions(
        directory.path(),
        std::fs::Permissions::from_mode(/*mode*/ 0o700),
    )
    .unwrap();
    let registry = AuthorityLeaseRegistry::open_state_dir(
        directory.path(),
        "revision-owner".into(),
        AuthorityLeaseFrontier::for_empty_epoch(/*authority_epoch*/ 7).unwrap(),
    )
    .unwrap();
    let lease = AuthorityLease {
        schema_version: LEASE_SCHEMA_VERSION,
        lease_id: "limit-lease".into(),
        authority_epoch: 7,
        revision: u64::MAX - 1,
        binding: AuthorityLeaseBinding {
            principal_id: "agent-one".into(),
            operation_class: "provider.read".into(),
            destination_id: "provider:heptabao".into(),
            scope_sha256: [2; 32],
            payload_sha256: [3; 32],
        },
        issued_at_unix_ms: 1_000,
        expires_at_unix_ms: 30_000,
    };
    // Seed a valid near-exhaustion durable state without 2^64 owner mutations.
    {
        let mut state = registry.lock_state().unwrap();
        let mut next = state.clone();
        next.store_revision = 2;
        next.leases.insert(lease.lease_id.clone(), lease.clone());
        registry.persist_or_fence(&mut state, next).unwrap();
    }
    let receipt = registry
        .revoke(&lease.lease_id, u64::MAX - 1, [9; 32])
        .unwrap();
    let frontier = registry.frontier().unwrap();
    drop(registry);
    let registry =
        AuthorityLeaseRegistry::open_state_dir(directory.path(), "revision-owner".into(), frontier)
            .unwrap();
    assert_eq!(
        registry.revoke(&lease.lease_id, u64::MAX - 1, [9; 32]),
        Ok(receipt)
    );
    assert_eq!(
        registry.revoke(&lease.lease_id, u64::MAX, [9; 32]),
        Err(AuthorityLeaseError::Revoked)
    );
    assert_eq!(registry.frontier().unwrap(), frontier);
}

#[test]
fn lease_replacement_at_revision_limit_cannot_change_the_retained_record()
-> Result<(), Box<dyn std::error::Error>> {
    let directory = tempfile::tempdir()?;
    std::fs::set_permissions(
        directory.path(),
        std::fs::Permissions::from_mode(/*mode*/ 0o700),
    )?;
    let registry = AuthorityLeaseRegistry::open_state_dir(
        directory.path(),
        "replacement-limit-owner".into(),
        AuthorityLeaseFrontier::for_empty_epoch(/*authority_epoch*/ 7)?,
    )?;
    let predecessor = AuthorityLease {
        schema_version: LEASE_SCHEMA_VERSION,
        lease_id: "replacement-limit-lease".into(),
        authority_epoch: 7,
        revision: u64::MAX - 1,
        binding: AuthorityLeaseBinding {
            principal_id: "agent-one".into(),
            operation_class: "provider.read".into(),
            destination_id: "provider:heptabao".into(),
            scope_sha256: [2; 32],
            payload_sha256: [3; 32],
        },
        issued_at_unix_ms: 1_000,
        expires_at_unix_ms: 30_000,
    };
    // Test an accepted persisted-state boundary without 2^64 owner mutations.
    // Reopen validates the seed; the final transition uses the public API.
    {
        let mut state = registry.lock_state()?;
        let mut next = state.clone();
        next.store_revision = 2;
        next.leases
            .insert(predecessor.lease_id.clone(), predecessor.clone());
        registry.persist_or_fence(&mut state, next)?;
    }
    let seeded_frontier = registry.frontier()?;
    drop(registry);
    let registry = AuthorityLeaseRegistry::open_state_dir(
        directory.path(),
        "replacement-limit-owner".into(),
        seeded_frontier,
    )?;
    assert_eq!(
        registry
            .read_lease(&predecessor.lease_id)?
            .ok_or("lease absent")?
            .lease,
        predecessor
    );
    let original = AuthorityLease {
        revision: u64::MAX,
        ..predecessor
    };
    let committed = registry.put_lease(original.clone(), u64::MAX - 1)?;
    assert_eq!(committed.lease, original);
    let frontier = registry.frontier()?;
    let snapshot = directory.path().join("authority-leases.json");
    let before = std::fs::read(&snapshot)?;
    let mut changed = original.clone();
    changed.binding.payload_sha256[0] ^= 1;
    assert_eq!(
        registry.put_lease(changed, u64::MAX),
        Err(AuthorityLeaseError::RevisionMismatch)
    );
    assert_eq!(registry.frontier()?, frontier);
    assert_eq!(std::fs::read(&snapshot)?, before);
    assert_eq!(
        registry
            .read_lease(&original.lease_id)?
            .ok_or("lease absent")?
            .lease,
        original
    );
    drop(registry);
    let registry = AuthorityLeaseRegistry::open_state_dir(
        directory.path(),
        "replacement-limit-owner".into(),
        frontier,
    )?;
    let replayed = registry.put_lease(original, u64::MAX - 1)?;
    assert_eq!(replayed, committed);
    assert_eq!(registry.frontier()?, frontier);
    assert_eq!(std::fs::read(&snapshot)?, before);
    Ok(())
}
