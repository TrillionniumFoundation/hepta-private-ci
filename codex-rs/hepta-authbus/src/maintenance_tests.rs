#![cfg(test)]

use std::future::Future;
use std::os::unix::fs::PermissionsExt;
use std::task::Context;
use std::task::Poll;
use std::task::Waker;

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;

use super::*;
use crate::AuthBusAuthorityOwner;
use crate::IssuerPurpose;
use crate::IssuerSpec;
use crate::PolicyEffect;
use crate::PolicySpec;
use crate::QuotaReservation;
use crate::QuotaSpec;
use crate::ReservationRequest;
use crate::ReservationState;
use crate::TrustedTimeAttestationClaims;

fn id(value: impl Into<String>) -> StableId {
    StableId::new(value).expect("valid test identity")
}

fn maintenance() -> AuthorityMaintenanceConfig {
    AuthorityMaintenanceConfig {
        sweep_limit: 1,
        terminal_compaction_limit: 1,
        terminal_compaction_before_ms: 1,
        active_reservation_warning: 1,
        expired_reservation_warning: 1,
        indeterminate_reservation_warning: 1,
    }
}

struct Fixture {
    owner: AuthBusAuthorityOwner,
    key: SigningKey,
    _root: tempfile::TempDir,
}

impl Fixture {
    async fn new() -> Self {
        let root = tempfile::tempdir_in(
            std::env::temp_dir()
                .canonicalize()
                .expect("canonical temporary directory"),
        )
        .expect("private authority root");
        for path in [root.path().join("database"), root.path().join("witness")] {
            std::fs::create_dir(&path).expect("create private parent");
            std::fs::set_permissions(&path, std::fs::Permissions::from_mode(/*mode*/ 0o700))
                .expect("private parent permissions");
        }
        let owner = AuthBusAuthorityOwner::bootstrap_new(
            &root.path().join("database/authority.sqlite"),
            root.path().join("witness/checkpoint.json"),
            "signed-maintenance-test",
        )
        .await
        .expect("actual owner bootstrap");
        let key = SigningKey::from_bytes(&[81; 32]);
        owner
            .admin()
            .enroll_issuer(
                IssuerPurpose::TrustedTime,
                IssuerSpec {
                    issuer_id: id("issuer:maintenance-time"),
                    key_epoch: Generation::new(/*value*/ 1).expect("epoch"),
                    verifying_key: key.verifying_key().into(),
                },
            )
            .await
            .expect("explicit time issuer enrollment");
        Self {
            owner,
            key,
            _root: root,
        }
    }

    fn signed(&self, wall_time_ms: u64, source_revision: u64) -> SignedTrustedTimeAttestation {
        let claims = TrustedTimeAttestationClaims {
            issuer_id: id("issuer:maintenance-time"),
            key_epoch: Generation::new(/*value*/ 1).expect("epoch"),
            wall_time_ms,
            source_revision,
            source_digest: Digest32::of_bytes(
                format!("maintenance-source:{wall_time_ms}:{source_revision}").as_bytes(),
            ),
            challenge: None,
        };
        SignedTrustedTimeAttestation {
            signature: crate::AuthBusSignature::Ed25519(
                self.key.sign(&claims.signing_bytes()).to_bytes(),
            ),
            claims,
        }
    }

    async fn reservations(&self) -> Vec<QuotaReservation> {
        let time = self
            .owner
            .effects()
            .observe_trusted_time_attestation(
                &self.signed(/*wall_time_ms*/ 1_000, /*source_revision*/ 1),
            )
            .await
            .expect("independently signed setup time");
        let policy = self
            .owner
            .admin()
            .create_policy(
                PolicySpec {
                    policy_id: id("policy:maintenance"),
                    principal: id("principal:maintenance"),
                    action: id("action:maintenance"),
                    scope_digest: Digest32::of_bytes(b"maintenance-scope"),
                    effect: PolicyEffect::Allow,
                    not_before_ms: 1,
                    expires_at_ms: 20_000,
                },
                time.clone(),
            )
            .await
            .expect("policy");
        let decision = self
            .owner
            .effects()
            .authorize(
                &policy.principal,
                &policy.action,
                policy.scope_digest,
                policy.revision,
                time.clone(),
            )
            .await
            .expect("policy decision");
        let quota = self
            .owner
            .admin()
            .create_quota(
                QuotaSpec {
                    quota_key: id("quota:maintenance"),
                    principal: policy.principal,
                    scope_digest: policy.scope_digest,
                    unit: id("unit:request"),
                    period_id: id("period:maintenance"),
                    limit: 3,
                },
                time.clone(),
            )
            .await
            .expect("quota");
        let mut reservations = Vec::new();
        for index in 0..3 {
            let current = self
                .owner
                .read()
                .quota_snapshot(&quota.quota_key)
                .await
                .expect("quota revision");
            let mut reservation = self
                .owner
                .effects()
                .reserve(
                    &decision,
                    ReservationRequest {
                        quota_key: quota.quota_key.clone(),
                        operation_id: id(format!("operation:maintenance:{index}")),
                        amount: 1,
                        effect_digest: Digest32::of_bytes(format!("effect:{index}").as_bytes()),
                        expected_quota_revision: current.revision,
                        expires_at_ms: if index == 2 { 10_000 } else { 2_000 },
                    },
                    time.clone(),
                )
                .await
                .expect("held reservation");
            if index == 2 {
                reservation = self
                    .owner
                    .effects()
                    .mark_dispatch_attempted(
                        &reservation.reservation_id,
                        reservation.revision,
                        reservation.effect_digest,
                        time.clone(),
                    )
                    .await
                    .expect("live dispatch attempt");
            }
            reservations.push(reservation);
        }
        reservations
    }
}

#[tokio::test]
async fn signed_maintenance_rejects_bad_signature_and_revocation_without_mutation() {
    let fixture = Fixture::new().await;
    let reservations = fixture.reservations().await;
    let config = maintenance();
    let before = fixture
        .owner
        .read()
        .operational_snapshot(/*expiry_cutoff_ms*/ 3_000)
        .await
        .expect("initial snapshot");
    let quota = fixture
        .owner
        .read()
        .quota_snapshot(&id("quota:maintenance"))
        .await
        .expect("initial quota");
    let time = fixture
        .owner
        .host
        .store
        .last_trusted_time()
        .await
        .expect("initial time");
    let mut tampered = fixture.signed(/*wall_time_ms*/ 3_000, /*source_revision*/ 2);
    tampered.claims.wall_time_ms += 1;
    assert!(matches!(
        fixture
            .owner
            .admin()
            .run_signed_maintenance(&config, &tampered)
            .await,
        Err(AuthBusAuthorityError::InvalidTrustedTimeSignature)
    ));
    assert_eq!(
        fixture
            .owner
            .read()
            .operational_snapshot(/*expiry_cutoff_ms*/ 3_000)
            .await
            .unwrap(),
        before
    );
    assert_eq!(
        fixture.owner.host.store.last_trusted_time().await.unwrap(),
        time
    );
    fixture
        .owner
        .admin()
        .revoke_issuer(
            IssuerPurpose::TrustedTime,
            &id("issuer:maintenance-time"),
            Generation::new(/*value*/ 1).unwrap(),
            /*expected_revision*/ 1,
        )
        .await
        .expect("explicit issuer revocation");
    let after_revocation = fixture
        .owner
        .read()
        .operational_snapshot(/*expiry_cutoff_ms*/ 3_000)
        .await
        .unwrap();
    assert!(matches!(
        fixture
            .owner
            .admin()
            .run_signed_maintenance(
                &config,
                &fixture.signed(/*wall_time_ms*/ 3_000, /*source_revision*/ 2)
            )
            .await,
        Err(AuthBusAuthorityError::TrustedTimeIssuerMismatch)
    ));
    assert_eq!(
        fixture
            .owner
            .read()
            .operational_snapshot(/*expiry_cutoff_ms*/ 3_000)
            .await
            .unwrap(),
        after_revocation
    );
    assert_eq!(
        fixture.owner.host.store.last_trusted_time().await.unwrap(),
        time
    );
    assert_eq!(
        fixture
            .owner
            .read()
            .quota_snapshot(&quota.quota_key)
            .await
            .unwrap(),
        quota
    );
    for reservation in reservations {
        assert_eq!(
            fixture
                .owner
                .read()
                .reservation(&reservation.reservation_id)
                .await
                .unwrap(),
            reservation
        );
    }
}

#[tokio::test]
async fn signed_periodic_sweep_preserves_live_dispatch_and_drains_only_its_bound() {
    let fixture = Fixture::new().await;
    let reservations = fixture.reservations().await;
    let live = &reservations[2];
    let first = fixture
        .owner
        .admin()
        .run_signed_maintenance(
            &maintenance(),
            &fixture.signed(/*wall_time_ms*/ 3_000, /*source_revision*/ 2),
        )
        .await
        .expect("first signed bounded pass");
    assert_eq!(
        (
            first.sweep.examined,
            first.sweep.expired_held,
            first.sweep.marked_indeterminate,
            first.sweep.remaining
        ),
        (1, 1, 0, true)
    );
    assert_eq!(
        (
            first.snapshot.active_reservations,
            first.snapshot.expired_active_reservations
        ),
        (2, 1)
    );
    assert_eq!(first.compacted_terminal_reservations, 0);
    assert_eq!(
        fixture
            .owner
            .read()
            .reservation(&live.reservation_id)
            .await
            .unwrap(),
        *live
    );
    let second = fixture
        .owner
        .admin()
        .run_signed_maintenance(
            &maintenance(),
            &fixture.signed(/*wall_time_ms*/ 4_000, /*source_revision*/ 3),
        )
        .await
        .expect("second signed bounded pass");
    assert_eq!(
        (
            second.sweep.examined,
            second.sweep.expired_held,
            second.sweep.marked_indeterminate,
            second.sweep.remaining
        ),
        (1, 1, 0, false)
    );
    assert_eq!(
        (
            second.snapshot.active_reservations,
            second.snapshot.expired_active_reservations,
            second.snapshot.indeterminate_reservations
        ),
        (1, 0, 0)
    );
    assert!(!second.snapshot.checkpoint_dirty);
    assert!(!second.snapshot.recovery_required);
    assert_eq!(
        second.snapshot.checkpoint.digest,
        second.snapshot.frontier_digest
    );
    assert_eq!(
        second.snapshot.checkpoint,
        fixture.owner.host.checkpoint.read().unwrap()
    );
    assert_eq!(
        fixture
            .owner
            .read()
            .reservation(&live.reservation_id)
            .await
            .unwrap(),
        *live
    );
    for old in &reservations[..2] {
        let expired = fixture
            .owner
            .read()
            .reservation(&old.reservation_id)
            .await
            .unwrap();
        assert_eq!(expired.state, ReservationState::Expired);
        assert_eq!(expired.amount, old.amount);
    }
    let quota = fixture
        .owner
        .read()
        .quota_snapshot(&live.quota_key)
        .await
        .unwrap();
    assert_eq!(
        (quota.limit, quota.available, quota.reserved, quota.consumed),
        (3, 2, 1, 0)
    );
}

#[tokio::test]
async fn signed_maintenance_serializes_issuer_revocation_through_the_owner_queue() {
    let fixture = Fixture::new().await;
    let config = maintenance();
    let signed = fixture.signed(/*wall_time_ms*/ 3_000, /*source_revision*/ 1);
    let issuer = id("issuer:maintenance-time");
    let writer = crate::authority_store::begin(&fixture.owner.host.store.pool)
        .await
        .expect("hold the actual SQLite writer");
    let admin = fixture.owner.admin();
    let mut work = Box::pin(admin.run_signed_maintenance(&config, &signed));
    let mut context = Context::from_waker(Waker::noop());
    assert!(matches!(work.as_mut().poll(&mut context), Poll::Pending));
    assert_eq!(
        fixture.owner.host.store.last_trusted_time().await.unwrap(),
        None
    );
    let mut revocation = Box::pin(admin.revoke_issuer(
        IssuerPurpose::TrustedTime,
        &issuer,
        Generation::new(/*value*/ 1).unwrap(),
        /*expected_revision*/ 1,
    ));
    assert!(matches!(
        revocation.as_mut().poll(&mut context),
        Poll::Pending
    ));
    writer.commit().await.expect("release the SQLite writer");
    let report = work
        .await
        .expect("accepted maintenance finishes before queued revocation");
    assert_eq!(
        report.snapshot.checkpoint.digest,
        report.snapshot.frontier_digest
    );
    revocation
        .await
        .expect("revocation follows completed publication");
    let after = fixture
        .owner
        .read()
        .operational_snapshot(/*expiry_cutoff_ms*/ 3_000)
        .await
        .unwrap();
    assert!(matches!(
        fixture
            .owner
            .admin()
            .run_signed_maintenance(
                &config,
                &fixture.signed(/*wall_time_ms*/ 4_000, /*source_revision*/ 2)
            )
            .await,
        Err(AuthBusAuthorityError::TrustedTimeIssuerMismatch)
    ));
    assert_eq!(
        fixture
            .owner
            .read()
            .operational_snapshot(/*expiry_cutoff_ms*/ 3_000)
            .await
            .unwrap(),
        after
    );
}

#[tokio::test]
async fn reopened_owner_rejects_stale_maintenance_time_but_keeps_generic_idempotence() {
    let fixture = Fixture::new().await;
    let first = fixture.signed(/*wall_time_ms*/ 1_000, /*source_revision*/ 1);
    let fresh = fixture.signed(/*wall_time_ms*/ 1_000, /*source_revision*/ 2);
    let rollback = fixture.signed(/*wall_time_ms*/ 999, /*source_revision*/ 3);
    fixture
        .owner
        .admin()
        .run_signed_maintenance(&maintenance(), &first)
        .await
        .expect("initial signed observation has no earlier durable time");
    let time = fixture
        .owner
        .effects()
        .observe_trusted_time_attestation(&first)
        .await
        .expect("general signed observation remains exactly idempotent");
    fixture
        .owner
        .admin()
        .run_maintenance(&maintenance(), time.clone())
        .await
        .expect("general bounded reconciliation may reuse its trusted sample");
    assert_eq!(
        fixture.owner.host.store.last_trusted_time().await.unwrap(),
        Some(time.clone())
    );
    let Fixture {
        owner,
        key: _,
        _root: root,
    } = fixture;
    owner.host.store.pool.close().await;
    drop(owner);
    let reopened = AuthBusAuthorityOwner::open(
        &root.path().join("database/authority.sqlite"),
        root.path().join("witness/checkpoint.json"),
        "signed-maintenance-test",
    )
    .await
    .expect("actual durable owner reopen");
    let before = reopened
        .read()
        .operational_snapshot(/*expiry_cutoff_ms*/ 1_000)
        .await
        .unwrap();
    assert_eq!(
        reopened.host.store.last_trusted_time().await.unwrap(),
        Some(time.clone())
    );
    assert!(matches!(
        reopened
            .admin()
            .run_signed_maintenance(&maintenance(), &first)
            .await,
        Err(AuthBusAuthorityError::InvalidInput(
            "signed maintenance requires a fresh monotone durable time attestation"
        ))
    ));
    assert_eq!(
        reopened
            .read()
            .operational_snapshot(/*expiry_cutoff_ms*/ 1_000)
            .await
            .unwrap(),
        before
    );
    assert_eq!(
        reopened.host.store.last_trusted_time().await.unwrap(),
        Some(time)
    );
    let report = reopened
        .admin()
        .run_signed_maintenance(&maintenance(), &fresh)
        .await
        .expect("same wall time with a strictly newer signed revision is fresh");
    let advanced = reopened
        .host
        .store
        .last_trusted_time()
        .await
        .unwrap()
        .unwrap();
    assert_eq!(
        (advanced.wall_time_ms(), advanced.source_revision()),
        (1_000, 2)
    );
    assert_eq!(
        report.snapshot.checkpoint.digest,
        report.snapshot.frontier_digest
    );
    assert!(!report.snapshot.checkpoint_dirty && !report.snapshot.recovery_required);
    let after_fresh = reopened
        .read()
        .operational_snapshot(/*expiry_cutoff_ms*/ 1_000)
        .await
        .unwrap();
    assert!(matches!(
        reopened
            .admin()
            .run_signed_maintenance(&maintenance(), &rollback)
            .await,
        Err(AuthBusAuthorityError::InvalidInput(
            "signed maintenance requires a fresh monotone durable time attestation"
        ))
    ));
    assert_eq!(
        reopened
            .read()
            .operational_snapshot(/*expiry_cutoff_ms*/ 1_000)
            .await
            .unwrap(),
        after_fresh
    );
    assert_eq!(
        reopened.host.store.last_trusted_time().await.unwrap(),
        Some(advanced)
    );
    reopened.host.store.pool.close().await;
}

#[tokio::test]
async fn bounded_bulk_expiry_preserves_indeterminate_quota_and_snapshot_time() {
    let fixture = Fixture::new().await;
    let reservations = fixture.reservations().await;
    let before_time = fixture.owner.host.store.last_trusted_time().await.unwrap();
    let diagnostic = fixture
        .owner
        .read()
        .maintenance_snapshot(/*expiry_cutoff_ms*/ 15_000)
        .await
        .expect("committed diagnostic snapshot");
    assert_eq!(
        (
            diagnostic.active_reservations,
            diagnostic.expired_active_reservations
        ),
        (3, 3)
    );
    assert_eq!(
        fixture.owner.host.store.last_trusted_time().await.unwrap(),
        before_time
    );
    let time = fixture
        .owner
        .effects()
        .observe_trusted_time_attestation(
            &fixture.signed(/*wall_time_ms*/ 15_000, /*source_revision*/ 2),
        )
        .await
        .expect("actual later trusted sample");
    let mut counts = Vec::new();
    for _ in 0..3 {
        let report = fixture
            .owner
            .admin()
            .maintenance_tick(
                time.clone(),
                /*limit*/ 1,
                crate::AuthBusSloPolicy::default(),
            )
            .await
            .expect("one bounded maintenance tick");
        counts.push((
            report.expired_reservation_sweep.examined,
            report.expired_reservation_sweep.expired_held,
            report.expired_reservation_sweep.marked_indeterminate,
            report.expired_reservation_sweep.remaining,
        ));
        assert!(report.recovery_complete);
        assert!(!report.snapshot.checkpoint_dirty);
    }
    assert_eq!(counts, [(1, 1, 0, true), (1, 1, 0, true), (1, 0, 1, false)]);
    for old in &reservations[..2] {
        assert_eq!(
            fixture
                .owner
                .read()
                .reservation(&old.reservation_id)
                .await
                .unwrap()
                .state,
            ReservationState::Expired
        );
    }
    assert_eq!(
        fixture
            .owner
            .read()
            .reservation(&reservations[2].reservation_id)
            .await
            .unwrap()
            .state,
        ReservationState::Indeterminate
    );
    let quota = fixture
        .owner
        .read()
        .quota_snapshot(&reservations[2].quota_key)
        .await
        .unwrap();
    assert_eq!(
        (quota.limit, quota.available, quota.reserved, quota.consumed),
        (3, 2, 1, 0)
    );
    let report = fixture
        .owner
        .admin()
        .maintenance_tick(
            time.clone(),
            /*limit*/ 1,
            crate::AuthBusSloPolicy::default(),
        )
        .await
        .expect("completed scan is idempotent");
    assert_eq!(
        (
            report.expired_reservation_sweep.examined,
            report.expired_reservation_sweep.remaining
        ),
        (0, false)
    );
    assert_eq!(
        (
            report.snapshot.active_reservations,
            report.snapshot.expired_active_reservations,
            report.snapshot.indeterminate_reservations,
            report.snapshot.quota_utilization_basis_points,
        ),
        (1, 0, 1, 3_333)
    );
    assert!(report.alerts.iter().any(|alert| {
        alert.kind == crate::AuthBusAlertKind::IndeterminateReservation
            && alert.observed == 1
            && alert.threshold == 0
    }));
    let metrics = report.snapshot.prometheus_text().expect("snapshot metrics");
    assert!(metrics.contains("hepta_authbus_observed_at_ms 15000\n"));
    assert!(metrics.contains("hepta_authbus_indeterminate_reservations 1\n"));
    let before = fixture
        .owner
        .read()
        .operational_snapshot(/*expiry_cutoff_ms*/ 15_000)
        .await
        .unwrap();
    for limit in [0, 1025] {
        assert!(matches!(
            fixture
                .owner
                .admin()
                .sweep_expired_reservations(time.clone(), limit)
                .await,
            Err(AuthBusAuthorityError::InvalidInput(
                "expired reservation sweep batch must be in 1..=1024"
            ))
        ));
    }
    assert_eq!(
        fixture
            .owner
            .read()
            .operational_snapshot(/*expiry_cutoff_ms*/ 15_000)
            .await
            .unwrap(),
        before
    );
}

#[tokio::test]
async fn dropping_an_accepted_maintenance_waiter_still_publishes_its_checkpoint() {
    let fixture = Fixture::new().await;
    let reservations = fixture.reservations().await;
    let writer = crate::authority_store::begin(&fixture.owner.host.store.pool)
        .await
        .expect("hold the real SQLite writer");
    let config = maintenance();
    let signed = fixture.signed(/*wall_time_ms*/ 3_000, /*source_revision*/ 2);
    let admin = fixture.owner.admin();
    let mut work = Box::pin(admin.run_signed_maintenance(&config, &signed));
    let mut context = Context::from_waker(Waker::noop());
    assert!(matches!(work.as_mut().poll(&mut context), Poll::Pending));
    drop(work);
    writer.commit().await.expect("release actual writer");
    admin
        .sync_checkpoint()
        .await
        .expect("FIFO publication barrier");
    let snapshot = fixture
        .owner
        .read()
        .operational_snapshot(/*expiry_cutoff_ms*/ 3_000)
        .await
        .unwrap();
    assert_eq!(
        (
            snapshot.active_reservations,
            snapshot.expired_active_reservations
        ),
        (2, 1)
    );
    assert!(!snapshot.checkpoint_dirty && !snapshot.recovery_required);
    assert_eq!(snapshot.checkpoint.digest, snapshot.frontier_digest);
    let accepted_time = fixture
        .owner
        .host
        .store
        .last_trusted_time()
        .await
        .unwrap()
        .unwrap();
    assert_eq!(
        (
            accepted_time.wall_time_ms(),
            accepted_time.source_revision()
        ),
        (3_000, 2)
    );
    assert_eq!(
        fixture
            .owner
            .read()
            .reservation(&reservations[2].reservation_id)
            .await
            .unwrap(),
        reservations[2]
    );
}

#[tokio::test]
async fn maintenance_checkpoint_failure_retains_committed_expiry_and_recovers_on_reopen() {
    let fixture = Fixture::new().await;
    let reservations = fixture.reservations().await;
    let time = fixture
        .owner
        .effects()
        .observe_trusted_time_attestation(
            &fixture.signed(/*wall_time_ms*/ 3_000, /*source_revision*/ 2),
        )
        .await
        .expect("actual later trusted sample");
    fixture.owner.host.fail_after_external_replace_once();
    assert!(matches!(
        fixture.owner.admin().run_maintenance(&maintenance(), time).await,
        Err(AuthBusAuthorityError::Storage(message))
            if message == "injected crash after external checkpoint publication"
    ));
    let dirty = fixture
        .owner
        .read()
        .operational_snapshot(/*expiry_cutoff_ms*/ 3_000)
        .await
        .unwrap();
    assert!(dirty.checkpoint_dirty);
    assert_eq!(
        (dirty.active_reservations, dirty.expired_active_reservations),
        (2, 1)
    );
    fixture
        .owner
        .admin()
        .sync_checkpoint()
        .await
        .expect("finish interrupted publication");
    let clean = fixture
        .owner
        .read()
        .operational_snapshot(/*expiry_cutoff_ms*/ 3_000)
        .await
        .unwrap();
    assert!(!clean.checkpoint_dirty);
    assert_eq!(clean.checkpoint.digest, clean.frontier_digest);
    let mut before_reopen = Vec::new();
    for reservation in &reservations {
        before_reopen.push(
            fixture
                .owner
                .read()
                .reservation(&reservation.reservation_id)
                .await
                .unwrap(),
        );
    }
    assert_eq!(
        before_reopen
            .iter()
            .filter(|value| value.state == ReservationState::Expired)
            .count(),
        1
    );
    assert_eq!(
        before_reopen
            .iter()
            .filter(|value| value.state == ReservationState::Held)
            .count(),
        1
    );
    let quota_before_reopen = fixture
        .owner
        .read()
        .quota_snapshot(&reservations[2].quota_key)
        .await
        .unwrap();
    assert_eq!(
        (
            quota_before_reopen.available,
            quota_before_reopen.reserved,
            quota_before_reopen.consumed,
        ),
        (1, 2, 0)
    );
    let Fixture {
        owner,
        key: _,
        _root: root,
    } = fixture;
    owner.host.store.pool.close().await;
    drop(owner);
    let reopened = AuthBusAuthorityOwner::open(
        &root.path().join("database/authority.sqlite"),
        root.path().join("witness/checkpoint.json"),
        "signed-maintenance-test",
    )
    .await
    .expect("actual owner recovery");
    for old in &before_reopen[..2] {
        let mut expected = old.clone();
        if expected.state == ReservationState::Held {
            // Restart drains the remaining expired hold at the persisted time.
            // The expiry already published by maintenance remains unchanged.
            assert!(expected.expires_at_ms <= 3_000);
            expected.state = ReservationState::Expired;
            expected.revision += 1;
            expected.updated_at_ms = 3_000;
        }
        assert_eq!(
            reopened
                .read()
                .reservation(&old.reservation_id)
                .await
                .unwrap(),
            expected
        );
    }
    assert_eq!(
        reopened
            .read()
            .reservation(&reservations[2].reservation_id)
            .await
            .unwrap()
            .state,
        ReservationState::Indeterminate
    );
    let quota_after_reopen = reopened
        .read()
        .quota_snapshot(&reservations[2].quota_key)
        .await
        .unwrap();
    assert_eq!(
        (
            quota_after_reopen.available,
            quota_after_reopen.reserved,
            quota_after_reopen.consumed,
        ),
        (2, 1, 0)
    );
    let recovered = reopened
        .read()
        .operational_snapshot(/*expiry_cutoff_ms*/ 3_000)
        .await
        .unwrap();
    assert!(!recovered.checkpoint_dirty);
    assert_eq!(recovered.checkpoint.digest, recovered.frontier_digest);
    assert_eq!(
        (
            recovered.active_reservations,
            recovered.expired_active_reservations,
        ),
        (1, 0)
    );
    reopened.host.store.pool.close().await;
}
