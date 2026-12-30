//! Nonwaiting owner admission still uses the original durable registry and tokens.
use super::*;
use std::error::Error;
use std::io;
use std::os::unix::fs::PermissionsExt;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::sync::mpsc;
use std::time::Duration;

#[derive(Debug)]
struct Clock;

impl AuthorityClock for Clock {
    fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
        Ok(2_000)
    }
}

fn fixture() -> Result<(Arc<AuthorityLeaseRegistry>, tempfile::TempDir), Box<dyn Error>> {
    let directory = tempfile::tempdir()?;
    std::fs::set_permissions(directory.path(), std::fs::Permissions::from_mode(0o700))?;
    let registry = AuthorityLeaseRegistry::open_state_dir_with_clock(
        directory.path(),
        "nonwaiting-original-owner".into(),
        AuthorityLeaseFrontier::for_empty_epoch(/*authority_epoch*/ 7)?,
        Arc::new(Clock),
    )?;
    Ok((Arc::new(registry), directory))
}

fn lease(id: &str) -> AuthorityLease {
    AuthorityLease {
        schema_version: 1,
        lease_id: id.into(),
        authority_epoch: 7,
        revision: 1,
        binding: AuthorityLeaseBinding {
            principal_id: "original-agent".into(),
            operation_class: "provider.read".into(),
            destination_id: "provider:original".into(),
            scope_sha256: [2; 32],
            payload_sha256: [3; 32],
        },
        issued_at_unix_ms: 1_000,
        expires_at_unix_ms: 30_000,
    }
}

#[test]
fn nonwaiting_reads_and_dispatch_refuse_while_another_lane_holds_the_original_owner()
-> Result<(), Box<dyn Error>> {
    let (registry, _directory) = fixture()?;
    let first = lease("first");
    let second = lease("second");
    registry.put_lease(first.clone(), /*expected_revision*/ 0)?;
    registry.put_lease(second.clone(), /*expected_revision*/ 0)?;
    let before = registry.frontier()?;
    let original = registry.verifier();
    let nonwaiting_template = original.without_owner_waiting();
    let nonwaiting = nonwaiting_template.clone();
    let held_token = original.verify_use("first", /*expected_revision*/ 1, &first.binding)?;
    let dispatch_token =
        original.verify_use("first", /*expected_revision*/ 1, &first.binding)?;
    let joint_first = original.verify_use("first", /*expected_revision*/ 1, &first.binding)?;
    let joint_second =
        original.verify_use("second", /*expected_revision*/ 1, &second.binding)?;
    let pinned_first =
        original.verify_use("first", /*expected_revision*/ 1, &first.binding)?;
    let pinned_second =
        original.verify_use("second", /*expected_revision*/ 1, &second.binding)?;
    let (entered_tx, entered_rx) = mpsc::channel();
    let (release_tx, release_rx) = mpsc::channel();
    let held_binding = first.binding.clone();
    let holder = std::thread::spawn(move || {
        original.with_dispatch_boundary(held_token, &held_binding, || {
            entered_tx.send(()).map_err(io::Error::other)?;
            release_rx.recv().map_err(io::Error::other)
        })
    });
    if let Err(error) = entered_rx.recv_timeout(Duration::from_secs(2)) {
        drop(release_tx);
        let joined = holder.join();
        assert!(joined.is_ok(), "owner worker panicked before entry");
        return Err(Box::new(error));
    }

    let callback_entries = Arc::new(AtomicUsize::new(0));
    let observed_entries = Arc::clone(&callback_entries);
    let contender_registry = Arc::clone(&registry);
    let (finished_tx, finished_rx) = mpsc::channel();
    let contender = std::thread::spawn(move || {
        let results = [
            ("frontier", nonwaiting.frontier().map(|_| ())),
            ("capacity", nonwaiting.capacity().map(|_| ())),
            ("read", nonwaiting.read_lease("first").map(|_| ())),
            (
                "revocation",
                nonwaiting.read_revocation("first").map(|_| ()),
            ),
            (
                "verify",
                nonwaiting
                    .verify_use("first", /*expected_revision*/ 1, &first.binding)
                    .map(|_| ()),
            ),
            (
                "dispatch",
                nonwaiting.with_dispatch_boundary(dispatch_token, &first.binding, || {
                    observed_entries.fetch_add(1, Ordering::SeqCst);
                }),
            ),
            (
                "joint",
                nonwaiting.with_joint_dispatch_boundary(
                    joint_first,
                    &first.binding,
                    joint_second,
                    &second.binding,
                    |_, _, _| {
                        observed_entries.fetch_add(1, Ordering::SeqCst);
                    },
                ),
            ),
            (
                "pinned issuer and joint",
                nonwaiting.with_pinned_issuer_joint_dispatch_boundary(
                    ("first", 1),
                    (pinned_first, &first.binding),
                    (pinned_second, &second.binding),
                    |_, _, _, _| {
                        observed_entries.fetch_add(1, Ordering::SeqCst);
                    },
                ),
            ),
            (
                "durable put",
                contender_registry
                    .try_put_lease(lease("must-stay-absent"), /*expected_revision*/ 0)
                    .map(|_| ()),
            ),
        ];
        finished_tx.send(results)
    });
    // Capture the result while the real dispatch callback still owns the fence.
    // Always release and join both workers before asserting the outcome, so a
    // regression to blocking admission fails without leaving a stuck worker.
    let while_held = finished_rx.recv_timeout(Duration::from_secs(2));
    let released = release_tx.send(());
    let held_result = holder.join();
    let contender_result = contender.join();
    assert!(released.is_ok());
    assert!(held_result.is_ok(), "owner worker panicked");
    held_result.unwrap()??;
    assert!(contender_result.is_ok(), "contender worker panicked");
    assert!(contender_result.unwrap().is_ok());
    let results = while_held?;
    for (operation, result) in results {
        assert_eq!(
            result,
            Err(AuthorityLeaseError::Unavailable),
            "{operation} must refuse before the other lane releases its owner fence"
        );
    }
    assert_eq!(callback_entries.load(Ordering::SeqCst), 0);
    assert_eq!(registry.frontier()?, before);
    assert_eq!(nonwaiting_template.frontier()?, before);
    assert!(registry.read_lease("must-stay-absent")?.is_none());
    Ok(())
}

#[test]
fn nonwaiting_handle_preserves_same_owner_tokens_and_complete_current_record_checks()
-> Result<(), Box<dyn Error>> {
    let (registry, _directory) = fixture()?;
    let (foreign, _foreign_directory) = fixture()?;
    let first = lease("first");
    registry.put_lease(first.clone(), /*expected_revision*/ 0)?;
    foreign.put_lease(first.clone(), /*expected_revision*/ 0)?;
    let original = registry.verifier();
    let nonwaiting = original.without_owner_waiting();
    let same_owner = original.verify_use("first", /*expected_revision*/ 1, &first.binding)?;
    assert_eq!(
        nonwaiting.with_dispatch_boundary(same_owner, &first.binding, || 11),
        Ok(11)
    );
    let foreign_token =
        foreign
            .verifier()
            .verify_use("first", /*expected_revision*/ 1, &first.binding)?;
    assert_eq!(
        nonwaiting.with_dispatch_boundary(foreign_token, &first.binding, || ()),
        Err(AuthorityLeaseError::BindingMismatch)
    );
    let wrong_binding_token =
        original.verify_use("first", /*expected_revision*/ 1, &first.binding)?;
    let mut wrong = first.binding.clone();
    wrong.payload_sha256 = [9; 32];
    assert_eq!(
        nonwaiting.with_dispatch_boundary(wrong_binding_token, &wrong, || ()),
        Err(AuthorityLeaseError::BindingMismatch)
    );

    let stale = original.verify_use("first", /*expected_revision*/ 1, &first.binding)?;
    let mut successor = first.clone();
    successor.revision = 2;
    successor.expires_at_unix_ms = 40_000;
    registry.try_put_lease(successor.clone(), /*expected_revision*/ 1)?;
    let entries = AtomicUsize::new(0);
    assert_eq!(
        nonwaiting.with_dispatch_boundary(stale, &first.binding, || {
            entries.fetch_add(1, Ordering::SeqCst);
        }),
        Err(AuthorityLeaseError::RevisionMismatch)
    );
    let revoked = original.verify_use("first", /*expected_revision*/ 2, &successor.binding)?;
    registry.revoke("first", /*expected_revision*/ 2, [7; 32])?;
    assert_eq!(
        nonwaiting.with_dispatch_boundary(revoked, &successor.binding, || {
            entries.fetch_add(1, Ordering::SeqCst);
        }),
        Err(AuthorityLeaseError::Revoked)
    );
    assert_eq!(entries.load(Ordering::SeqCst), 0);
    Ok(())
}

#[test]
fn nonwaiting_put_uses_the_original_durable_cas_and_reopen_record() -> Result<(), Box<dyn Error>> {
    let (registry, directory) = fixture()?;
    let first = lease("durable");
    let inserted = registry.try_put_lease(first.clone(), /*expected_revision*/ 0)?;
    assert_eq!(
        registry.try_put_lease(first.clone(), /*expected_revision*/ 0)?,
        inserted
    );
    let mut successor = first.clone();
    successor.revision = 2;
    successor.binding.payload_sha256 = [4; 32];
    assert_eq!(
        registry.try_put_lease(successor.clone(), /*expected_revision*/ 0),
        Err(AuthorityLeaseError::RevisionMismatch)
    );
    assert_eq!(
        registry.read_lease("durable")?.map(|read| read.lease),
        Some(first)
    );
    let replaced = registry.try_put_lease(successor.clone(), /*expected_revision*/ 1)?;
    let frontier = registry.frontier()?;
    drop(registry);
    let reopened = AuthorityLeaseRegistry::open_state_dir_with_clock(
        directory.path(),
        "nonwaiting-original-owner".into(),
        frontier,
        Arc::new(Clock),
    )?;
    assert_eq!(reopened.read_lease("durable")?, Some(replaced));
    assert_eq!(
        reopened
            .verifier()
            .without_owner_waiting()
            .read_lease("durable")?
            .map(|read| read.lease),
        Some(successor)
    );
    Ok(())
}
