//! Actual Registry permissions around a scalar, never a training fixture or
//! an assertion that synthetic sources possess native Dataset authority.
use super::*;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::SystemAuthorityClock;
use codex_hepta_contracts::authority_lease::AuthorityLeaseError;
use codex_hepta_contracts::authority_lease::AuthorityLeaseFrontier;
use codex_hepta_contracts::authority_lease::AuthorityLeaseRegistry;
use pretty_assertions::assert_eq;
use std::cell::Cell;

fn fixture() -> Result<(
    tempfile::TempDir,
    AuthorityLeaseRegistry,
    ContinuedModelPermissionsV2,
    AuthorityLease,
)> {
    fixture_with_short_model(None)
}
fn fixture_with_short_model(
    short: Option<usize>,
) -> Result<(
    tempfile::TempDir,
    AuthorityLeaseRegistry,
    ContinuedModelPermissionsV2,
    AuthorityLease,
)> {
    let directory = tempfile::tempdir()?;
    let admin = AuthorityLeaseRegistry::open_state_dir(
        &directory.path().join("registry"),
        "continued-permission-mechanism".into(),
        AuthorityLeaseFrontier::for_empty_epoch(/*authority_epoch*/ 1)?,
    )?;
    let now = SystemAuthorityClock.now_unix_ms()?;
    let make = |id: &str, role: &str| AuthorityLease {
        schema_version: 1,
        lease_id: id.into(),
        authority_epoch: 1,
        revision: 1,
        binding: AuthorityLeaseBinding {
            principal_id: "research:dual-model-permission-fixture".into(),
            operation_class: role.into(),
            destination_id: "synthetic-scalar-no-model".into(),
            scope_sha256: Digest32::of_bytes(role.as_bytes()).into_array(),
            payload_sha256: [41; 32],
        },
        issued_at_unix_ms: now,
        expires_at_unix_ms: now + 30_000,
    };
    let mut leases = [
        make("mechanism-use", "ModelUse"),
        make("mechanism-update", "ModelUpdate"),
    ];
    if let Some(index) = short {
        leases[index].expires_at_unix_ms = now + 5_000;
    }
    let source = make("mechanism-source", "Replay-mechanism");
    for lease in [&leases[0], &leases[1], &source] {
        admin.put_lease(lease.clone(), /*expected_revision*/ 0)?;
    }
    let permissions = ContinuedModelPermissionsV2 {
        verifier: admin.verifier(),
        leases,
    };
    Ok((directory, admin, permissions, source))
}

#[test]
fn either_original_model_window_can_expire_during_actual_source_refresh() -> Result<()> {
    for index in 0..2 {
        let (_directory, _admin, permissions, source) = fixture_with_short_model(Some(index))?;
        let entered = Cell::new(0_u32);
        let calls = Cell::new(0_u32);
        let deadline = permissions.leases[index].expires_at_unix_ms;
        let current = || -> Result<u64> {
            entered.set(entered.get() + 1);
            // The two actual model consumers have already admitted. Delay the
            // real source refresh across their immutable absolute deadline.
            std::thread::sleep(std::time::Duration::from_millis(
                deadline.saturating_sub(SystemAuthorityClock.now_unix_ms()?) + 20,
            ));
            let token = permissions.verifier.verify_use(
                &source.lease_id,
                source.revision,
                &source.binding,
            )?;
            permissions
                .verifier
                .with_verified_use(token, &source.binding, || ())?;
            Ok(SystemAuthorityClock.now_unix_ms()?)
        };
        let entry = ReadoutNumericalSourceEntryV1::new(&current);
        let error = permissions
            .enter(&entry, |_| {
                calls.set(calls.get() + 1);
                6_u64
            })
            .err()
            .ok_or("expired model reached scalar")?;
        assert_eq!(
            error.downcast_ref::<AuthorityLeaseError>(),
            Some(&AuthorityLeaseError::Expired)
        );
        assert_eq!((entered.get(), calls.get()), (1, 0));
    }
    Ok(())
}

#[test]
fn either_model_permission_or_current_source_revocation_prevents_continued_entry() -> Result<()> {
    for revoked in 0..3 {
        let (_directory, admin, permissions, source) = fixture()?;
        let verifier = admin.verifier();
        let current = || -> Result<u64> {
            let token = verifier.verify_use(&source.lease_id, source.revision, &source.binding)?;
            Ok(verifier.with_verified_use(token, &source.binding, || {
                SystemAuthorityClock.now_unix_ms()
            })??)
        };
        let entry = ReadoutNumericalSourceEntryV1::new(&current);
        let calls = Cell::new(0_u32);
        let actual = permissions.enter(&entry, |_| {
            calls.set(calls.get() + 1);
            6_u64
        })?;
        assert_eq!(actual, 6);
        let revoked_lease = if revoked == 2 {
            &source
        } else {
            &permissions.leases[revoked]
        };
        let id = &revoked_lease.lease_id;
        let original_token = verifier.verify_use(id, 1, &revoked_lease.binding)?;
        let receipt = admin.revoke(id, /*expected_revision*/ 1, [42; 32])?;
        let error = permissions
            .enter(&entry, |_| {
                calls.set(calls.get() + 1);
                6_u64
            })
            .err()
            .ok_or("revoked permission reached scalar")?;
        // verify_use loads current rev2 before checking the requested rev1.
        // This exact stale-CAS error is not a substitute for proving revoke.
        assert_eq!(
            error.downcast_ref::<AuthorityLeaseError>(),
            Some(&AuthorityLeaseError::RevisionMismatch)
        );
        assert_eq!(
            (receipt.previous_lease_revision, receipt.lease_revision),
            (1, 2)
        );
        let tombstone = admin
            .read_revocation(id)?
            .ok_or("actual revoke tombstone absent")?;
        assert_eq!(
            (
                tombstone.revocation.lease_revision,
                tombstone.revocation.reason_sha256
            ),
            (2, [42; 32])
        );
        assert_eq!(
            verifier
                .verify_use(id, receipt.lease_revision, &revoked_lease.binding)
                .err(),
            Some(AuthorityLeaseError::Revoked)
        );
        // An already returned rev1 token is also refused at its original
        // consumer boundary; it is not upgraded to the new revision.
        assert_eq!(
            verifier
                .with_verified_use(original_token, &revoked_lease.binding, || calls
                    .set(calls.get() + 1))
                .err(),
            Some(AuthorityLeaseError::Revoked)
        );
        assert_eq!(calls.get(), 1);
    }
    Ok(())
}

#[test]
fn continued_entry_preserves_return_after_actual_update_revocation_and_rejects_role_rebinding()
-> Result<()> {
    let (_directory, admin, mut permissions, source) = fixture()?;
    let verifier = admin.verifier();
    let current = || -> Result<u64> {
        let token = verifier.verify_use(&source.lease_id, source.revision, &source.binding)?;
        Ok(verifier.with_verified_use(token, &source.binding, || {
            SystemAuthorityClock.now_unix_ms()
        })??)
    };
    let entry = ReadoutNumericalSourceEntryV1::new(&current);
    let calls = Cell::new(0_u32);
    let original_binding = permissions.leases[1].binding.clone();
    permissions.leases[1].binding = permissions.leases[0].binding.clone();
    assert!(
        permissions
            .enter(&entry, |_| {
                calls.set(calls.get() + 1);
                6_u64
            })
            .is_err()
    );
    assert_eq!(calls.get(), 0);
    permissions.leases[1].binding = original_binding;
    let value = permissions.enter(&entry, |_| -> Result<Vec<u64>> {
        calls.set(calls.get() + 1);
        let actual = vec![2_u64 * 3];
        admin.revoke(
            &permissions.leases[1].lease_id,
            /*expected_revision*/ 1,
            [43; 32],
        )?;
        Ok(actual)
    })??;
    let [use_post, update_post] = permissions.check_current();
    assert_eq!(value, vec![6]);
    assert_eq!(calls.get(), 1);
    use_post?;
    assert_eq!(
        update_post
            .err()
            .and_then(|e| e.downcast_ref::<AuthorityLeaseError>().copied()),
        Some(AuthorityLeaseError::RevisionMismatch)
    );
    let tombstone = admin
        .read_revocation(&permissions.leases[1].lease_id)?
        .ok_or("actual update tombstone absent")?;
    assert_eq!(
        (
            tombstone.revocation.lease_revision,
            tombstone.revocation.reason_sha256
        ),
        (2, [43; 32])
    );
    assert_eq!(
        verifier
            .verify_use(
                &permissions.leases[1].lease_id,
                tombstone.revocation.lease_revision,
                &permissions.leases[1].binding
            )
            .err(),
        Some(AuthorityLeaseError::Revoked)
    );
    Ok(())
}
