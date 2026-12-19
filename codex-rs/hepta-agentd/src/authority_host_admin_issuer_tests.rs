//! Actual original registry and receipt checks; no actual-Root qualification.
use super::*;
use anyhow::Context;
use codex_hepta_contracts::AuthorityTrustError;
use codex_hepta_contracts::authority_lease::AuthorityLeaseBinding;
use codex_hepta_contracts::authority_lease::AuthorityLeaseError;
use pretty_assertions::assert_eq;
use std::os::unix::fs::PermissionsExt;
use std::time::Duration;

struct Clock;
impl AuthorityClock for Clock {
    fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
        Ok(10_000)
    }
}

fn fixture()
-> Result<(AuthorityLeaseRegistry, AuthorityLease, tempfile::TempDir), Box<dyn std::error::Error>> {
    let directory = tempfile::Builder::new()
        .permissions(std::fs::Permissions::from_mode(0o700))
        .tempdir()
        .context("issuer fixture: create private directory")?;
    let registry = AuthorityLeaseRegistry::open_state_dir_with_clock(
        directory.path(),
        "original-root-issuer-revoke".into(),
        AuthorityLeaseFrontier::for_empty_epoch(1)?,
        Arc::new(Clock),
    )
    .context("issuer fixture: open registry")?;
    let original = AuthorityLease {
        schema_version: 1,
        lease_id: "original-root-issuer".into(),
        authority_epoch: 1,
        revision: 1,
        binding: AuthorityLeaseBinding {
            principal_id: "original-root".into(),
            operation_class: "original-issuer".into(),
            destination_id: "original-desktop".into(),
            scope_sha256: [3; 32],
            payload_sha256: [4; 32],
        },
        issued_at_unix_ms: 1_000,
        expires_at_unix_ms: 30_000,
    };
    registry
        .put_lease(original.clone(), 0)
        .context("issuer fixture: seed original lease")?;
    Ok((registry, original, directory))
}

#[test]
fn actual_issuer_receipt_matches_exact_retained_canonical_postimage()
-> Result<(), Box<dyn std::error::Error>> {
    let (registry, original, _directory) = fixture()?;
    let end = Instant::now() + Duration::from_secs(1);
    let receipt = registry
        .revoke_exact_before(&original, [9; 32], end)
        .context("exact receipt: revoke original issuer")?;
    let frontier = registry
        .frontier()
        .context("exact receipt: read committed frontier")?;
    assert_eq!(
        confirm_committed(&registry, &original, &receipt, end)
            .context("exact receipt: confirm canonical postimage")?,
        frontier
    );
    for field in 0..7 {
        let mut changed = receipt.clone();
        match field {
            0 => changed.lease_id.push('x'),
            1 => changed.authority_epoch += 1,
            2 => changed.previous_lease_revision += 1,
            3 => changed.lease_revision += 1,
            4 => changed.store_revision += 1,
            5 => changed.reason_sha256[0] ^= 1,
            6 => changed.revoked_at_unix_ms += 1,
            _ => unreachable!(),
        }
        assert!(confirm_committed(&registry, &original, &changed, end).is_err());
        assert_eq!(
            registry
                .frontier()
                .context("exact receipt: read frontier after changed receipt")?,
            frontier
        );
    }
    let mut changed_original = original;
    changed_original.binding.destination_id.push('x');
    assert!(confirm_committed(&registry, &changed_original, &receipt, end).is_err());
    assert_eq!(
        registry
            .frontier()
            .context("exact receipt: read frontier after changed original")?,
        frontier
    );
    Ok(())
}

#[test]
fn late_client_confirmation_preserves_committed_revoke_and_refuses_renewal()
-> Result<(), Box<dyn std::error::Error>> {
    let (registry, original, _directory) = fixture()?;
    let receipt = registry
        .revoke_exact_before(&original, [7; 32], Instant::now() + Duration::from_secs(1))
        .context("late confirmation: revoke original issuer")?;
    let frontier = registry
        .frontier()
        .context("late confirmation: read committed frontier")?;
    let elapsed = Instant::now()
        .checked_sub(Duration::from_secs(1))
        .ok_or("clock range")?;
    assert!(confirm_committed(&registry, &original, &receipt, elapsed).is_err());
    let retained = registry
        .read_revocation(&original.lease_id)
        .context("late confirmation: read retained revocation")?
        .ok_or("revocation absent")?;
    assert_eq!(retained.revocation.reason_sha256, [7; 32]);
    let mut renewed = original;
    renewed.revision = receipt
        .lease_revision
        .checked_add(1)
        .ok_or("revision range")?;
    renewed.expires_at_unix_ms += 1;
    assert_eq!(
        registry.put_lease(renewed, receipt.lease_revision),
        Err(AuthorityLeaseError::Revoked)
    );
    assert_eq!(
        registry
            .frontier()
            .context("late confirmation: read frontier after refused renewal")?,
        frontier
    );
    Ok(())
}

#[test]
fn terminal_confirmation_refuses_new_epoch_without_reconstructing_original_lease()
-> Result<(), Box<dyn std::error::Error>> {
    let (registry, original, _directory) = fixture()?;
    let end = Instant::now() + Duration::from_secs(1);
    let receipt = registry.revoke_exact_before(&original, [7; 32], end)?;
    let prior = registry.frontier()?;
    registry.advance_epoch(prior.store_revision, 2)?;
    let frontier = registry.frontier()?;
    assert!(confirm_committed(&registry, &original, &receipt, end).is_err());
    assert_eq!(registry.frontier()?, frontier);
    assert!(registry.read_lease(&original.lease_id)?.is_none());
    Ok(())
}

#[test]
fn terminal_confirmation_refuses_while_another_lane_holds_the_original_owner()
-> Result<(), Box<dyn std::error::Error>> {
    use std::sync::mpsc;

    let (registry, original, _directory) = fixture()?;
    let registry = Arc::new(registry);
    let mut blocker = original.clone();
    blocker.lease_id = "original-live-other-lane".into();
    registry.put_lease(blocker.clone(), /*expected_revision*/ 0)?;
    let end = Instant::now() + Duration::from_secs(8);
    let receipt = registry.revoke_exact_before(&original, [9; 32], end)?;
    let before = registry.frontier()?;
    let verifier = registry.verifier();
    let token = verifier.verify_use(&blocker.lease_id, blocker.revision, &blocker.binding)?;
    let (entered_tx, entered_rx) = mpsc::channel();
    let (release_tx, release_rx) = mpsc::channel();
    let holder = std::thread::spawn(move || {
        verifier.with_dispatch_boundary(token, &blocker.binding, || {
            entered_tx.send(()).map_err(io::Error::other)?;
            release_rx.recv().map_err(io::Error::other)
        })
    });
    if let Err(error) = entered_rx.recv_timeout(Duration::from_secs(2)) {
        drop(release_tx);
        let joined = holder.join();
        assert!(
            joined.is_ok(),
            "original owner worker panicked before entry"
        );
        return Err(Box::new(error));
    }

    let contender_registry = Arc::clone(&registry);
    let contender_original = original.clone();
    let contender_receipt = receipt.clone();
    let (finished_tx, finished_rx) = mpsc::channel();
    let contender = std::thread::spawn(move || {
        finished_tx.send(confirm_committed(
            &contender_registry,
            &contender_original,
            &contender_receipt,
            end,
        ))
    });
    // Record the actual result while the other lane still owns the live fence.
    // Always release and join both workers before inspecting it, so blocking
    // admission fails this case without leaving either worker behind.
    let while_held = finished_rx.recv_timeout(Duration::from_secs(2));
    let released = release_tx.send(());
    let held_result = holder.join();
    let contender_result = contender.join();
    assert!(released.is_ok());
    assert!(held_result.is_ok(), "original owner worker panicked");
    held_result.unwrap()??;
    assert!(contender_result.is_ok(), "confirmation worker panicked");
    assert!(contender_result.unwrap().is_ok());
    let error = while_held?.expect_err("busy original owner must refuse confirmation");
    assert_eq!(
        error
            .get_ref()
            .and_then(|cause| cause.downcast_ref::<AuthorityLeaseError>()),
        Some(&AuthorityLeaseError::Unavailable)
    );
    assert_eq!(registry.frontier()?, before);
    assert_eq!(
        confirm_committed(&registry, &original, &receipt, end)?,
        before
    );
    Ok(())
}
