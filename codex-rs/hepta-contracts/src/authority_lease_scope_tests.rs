//! Use the real durable owner's fixtures and original mutation APIs.
use super::*;
use crate::VerifiedUseAuthorityRefV1;
use pretty_assertions::assert_eq;

fn selected_scope() -> AuthorityLeaseScopeV1 {
    let binding = lease().binding;
    AuthorityLeaseScopeV1 {
        operation_class: binding.operation_class,
        destination_id: binding.destination_id,
        scope_sha256: binding.scope_sha256,
    }
}

#[test]
fn scoped_cut_keeps_all_principals_and_expired_revocations_after_cold_reopen() -> TestResult {
    let owner = Owner::open()?;
    let mut rows = Vec::new();
    for id in [
        "a",
        "b",
        "expired",
        "other-operation",
        "other-destination",
        "other-scope",
    ] {
        let mut row = lease();
        row.lease_id = id.into();
        match id {
            "b" => row.binding.principal_id = "another-principal".into(),
            "other-operation" => row.binding.operation_class = "another.operation".into(),
            "other-destination" => row.binding.destination_id = "another.destination".into(),
            "other-scope" => row.binding.scope_sha256 = [9; 32],
            _ => {}
        }
        owner.registry.put_lease(row.clone(), 0)?;
        rows.push(row);
    }
    for row in rows.iter().filter(|row| row.lease_id != "expired") {
        owner
            .registry
            .revoke(&row.lease_id, row.revision, [7; 32])?;
    }
    let verifier = owner.registry.verifier();
    let scope = selected_scope();
    let cut = verifier.read_scope_snapshot(&scope)?;
    assert_eq!(cut.frontier, owner.registry.frontier()?);
    assert_eq!(cut.owner_id, owner.registry.owner_id());
    assert_eq!(cut.scope, scope);
    assert_eq!(cut.observed_unix_ms, 2_000);
    assert_eq!(
        cut.leases
            .iter()
            .map(|row| row.lease.lease_id.as_str())
            .collect::<Vec<_>>(),
        ["a", "b", "expired"]
    );
    assert_eq!(
        cut.revocations
            .iter()
            .map(|row| row.revocation.lease_id.as_str())
            .collect::<Vec<_>>(),
        ["a", "b"]
    );
    assert!(
        cut.leases
            .iter()
            .all(|row| row.store_revision == cut.frontier.store_revision)
    );
    owner.clock.0.store(5_000, Ordering::SeqCst);
    assert_eq!(owner.registry.prune_expired_leases(6)?, 1);
    let expired = verifier.read_scope_snapshot(&scope)?;
    assert_eq!(expired.revocations, cut.revocations);
    assert_eq!(expired.leases.len(), 2);
    assert!(
        expired
            .leases
            .iter()
            .all(|row| row.lease.expires_at_unix_ms <= expired.observed_unix_ms)
    );
    assert_ne!(expired.frontier, cut.frontier);
    drop(verifier);
    drop(owner.registry);
    let reopened = AuthorityLeaseRegistry::open_state_dir_with_trust(
        &owner.directory.path().join("authority"),
        "snapshot-owner".into(),
        owner.clock,
        owner.frontier,
    )?;
    assert_eq!(reopened.verifier().read_scope_snapshot(&scope)?, expired);
    reopened.advance_epoch(expired.frontier.store_revision, 2)?;
    let next_epoch = reopened.verifier().read_scope_snapshot(&scope)?;
    assert_eq!(next_epoch.frontier.authority_epoch, 2);
    assert!(next_epoch.leases.is_empty());
    assert!(next_epoch.revocations.is_empty());
    assert_ne!(next_epoch.frontier, expired.frontier);
    Ok(())
}

#[test]
fn scoped_observation_clock_does_not_extend_a_real_lease() -> TestResult {
    let owner = Owner::open()?;
    let original = lease();
    owner.registry.put_lease(original.clone(), 0)?;
    let verifier = owner.registry.verifier();
    let scope = selected_scope();
    let before = verifier.read_scope_snapshot(&scope)?;
    let token = verifier.verify_use(&original.lease_id, original.revision, &original.binding)?;
    owner
        .clock
        .0
        .store(original.expires_at_unix_ms, Ordering::SeqCst);
    let at_expiry = verifier.read_scope_snapshot(&scope)?;
    assert_eq!(at_expiry.frontier, before.frontier);
    assert_eq!(at_expiry.leases, before.leases);
    assert_eq!(at_expiry.observed_unix_ms, original.expires_at_unix_ms);
    let entered = std::sync::atomic::AtomicBool::new(false);
    assert_eq!(
        deliver_authority_lease_with_witness(&verifier, token, &original.binding, || {
            entered.store(true, Ordering::SeqCst);
        })
        .err(),
        Some(AuthorityLeaseError::Expired)
    );
    assert!(!entered.load(Ordering::SeqCst));
    owner.clock.0.store(0, Ordering::SeqCst);
    assert_eq!(
        verifier.read_scope_snapshot(&scope),
        Err(AuthorityLeaseError::InvalidTrust)
    );
    Ok(())
}

#[test]
fn unrelated_writer_between_scoped_cut_and_witness_is_visible() -> TestResult {
    let owner = Owner::open()?;
    let original = lease();
    owner.registry.put_lease(original.clone(), 0)?;
    let verifier = owner.registry.verifier();
    let scope = selected_scope();
    let before = verifier.read_scope_snapshot(&scope)?;
    let token = verifier.verify_use(&original.lease_id, original.revision, &original.binding)?;
    let mut unrelated = original.clone();
    unrelated.lease_id = "unrelated-lease".into();
    unrelated.binding.scope_sha256 = [9; 32];
    std::thread::scope(|threads| {
        threads
            .spawn(|| owner.registry.put_lease(unrelated, 0))
            .join()
            .map_err(|_| "unrelated writer panicked")?
            .map_err(|error| -> Box<dyn std::error::Error> { Box::new(error) })
    })?;
    let ((), witness) =
        deliver_authority_lease_with_witness(&verifier, token, &original.binding, || ())?;
    let VerifiedUseAuthorityRefV1::AuthorityLease(reference) = &witness.authority_ref else {
        return Err("wrong witness authority family".into());
    };
    let after = verifier.read_scope_snapshot(&scope)?;
    assert_eq!(after.leases.len(), 1);
    assert_eq!(after.leases[0].lease, before.leases[0].lease);
    assert_eq!(after.revocations, before.revocations);
    assert_ne!(after.frontier, before.frontier);
    assert_eq!(reference.store_revision, after.frontier.store_revision);
    assert_ne!(reference.store_revision, before.frontier.store_revision);
    // Neither read nor consumer-entry witness retains a fence after return.
    owner
        .registry
        .revoke(&original.lease_id, original.revision, [8; 32])?;
    assert!(
        verifier
            .verify_use(&original.lease_id, original.revision, &original.binding)
            .is_err()
    );
    Ok(())
}

#[test]
fn scoped_cut_rejects_unclassifiable_tombstones_in_restored_store() -> TestResult {
    for missing_lease in [true, false] {
        let owner = Owner::open()?;
        let mut outside = lease();
        outside.binding.scope_sha256 = [9; 32];
        owner.registry.put_lease(outside.clone(), 0)?;
        owner
            .registry
            .revoke(&outside.lease_id, outside.revision, [7; 32])?;
        let mut damaged = owner.registry.lock_state()?.clone();
        if missing_lease {
            damaged.leases.remove(&outside.lease_id);
        } else {
            damaged
                .leases
                .get_mut(&outside.lease_id)
                .ok_or("test lease missing")?
                .revision += 1;
        }
        // Fault injection: the existing store schema accepts these relationships.
        // Normal revoke/prune never produce them. A scoped read cannot omit the
        // now-unclassifiable tombstone and pretend the selected scope is complete.
        assert!(state_valid(&damaged));
        owner.registry.0.store.persist(&damaged)?;
        *owner
            .frontier
            .0
            .lock()
            .map_err(|_| "test frontier poisoned")? = frontier_for_state(&damaged);
        drop(owner.registry);
        let restored = AuthorityLeaseRegistry::open_state_dir_with_trust(
            &owner.directory.path().join("authority"),
            "snapshot-owner".into(),
            owner.clock,
            owner.frontier,
        )?;
        assert_eq!(
            restored.verifier().read_scope_snapshot(&selected_scope()),
            Err(AuthorityLeaseError::InvalidTrust)
        );
    }
    Ok(())
}

#[test]
fn scoped_cut_rejects_invalid_namespace_and_failed_owner() -> TestResult {
    let owner = Owner::open()?;
    let original = lease();
    owner.registry.put_lease(original.clone(), 0)?;
    let verifier = owner.registry.verifier();
    let scope = selected_scope();
    for invalid in [
        AuthorityLeaseScopeV1 {
            operation_class: String::new(),
            ..scope.clone()
        },
        AuthorityLeaseScopeV1 {
            destination_id: "bad domain".into(),
            ..scope.clone()
        },
        AuthorityLeaseScopeV1 {
            scope_sha256: [0; 32],
            ..scope.clone()
        },
    ] {
        assert_eq!(
            verifier.read_scope_snapshot(&invalid),
            Err(AuthorityLeaseError::BindingMismatch)
        );
    }
    *owner
        .frontier
        .0
        .lock()
        .map_err(|_| "test frontier poisoned")? = AuthorityLeaseFrontier::for_empty_epoch(2)?;
    assert_eq!(
        owner
            .registry
            .revoke(&original.lease_id, original.revision, [7; 32]),
        Err(AuthorityLeaseError::AntiRollbackViolation)
    );
    assert_eq!(
        verifier.read_scope_snapshot(&scope),
        Err(AuthorityLeaseError::Unavailable)
    );
    Ok(())
}
