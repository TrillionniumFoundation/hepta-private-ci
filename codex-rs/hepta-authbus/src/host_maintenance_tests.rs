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
    host: AuthBusAuthorityHost,
    key: SigningKey,
    _root: tempfile::TempDir,
}

impl Fixture {
    async fn new() -> Self {
        let root = tempfile::tempdir().expect("private authority root");
        std::fs::set_permissions(root.path(), std::fs::Permissions::from_mode(0o700))
            .expect("private root permissions");
        let host = AuthBusAuthorityHost::open_or_bootstrap(
            &root.path().join("database/authority.sqlite"),
            root.path().join("witness/checkpoint.json"),
            "signed-maintenance-test",
        )
        .await
        .expect("actual owner bootstrap");
        let key = SigningKey::from_bytes(&[81; 32]);
        host.enroll_issuer(
            IssuerPurpose::TrustedTime,
            IssuerSpec {
                issuer_id: id("issuer:maintenance-time"),
                key_epoch: Generation::new(/*value*/ 1).expect("epoch"),
                verifying_key: key.verifying_key(),
            },
        )
        .await
        .expect("explicit time issuer enrollment");
        Self {
            host,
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
        };
        SignedTrustedTimeAttestation {
            signature: self.key.sign(&claims.signing_bytes()).to_bytes(),
            claims,
        }
    }

    async fn reservations(&self) -> Vec<QuotaReservation> {
        let time = self
            .host
            .observe_trusted_time_attestation(
                &self.signed(/*wall_time_ms*/ 1_000, /*source_revision*/ 1),
            )
            .await
            .expect("independently signed setup time");
        let policy = self
            .host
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
            .host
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
            .host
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
                .host
                .quota_snapshot(&quota.quota_key)
                .await
                .expect("quota revision");
            let mut reservation = self
                .host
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
                    .host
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
        .host
        .operational_snapshot(/*now_ms*/ 3_000)
        .await
        .expect("initial snapshot");
    let quota = fixture
        .host
        .quota_snapshot(&id("quota:maintenance"))
        .await
        .expect("initial quota");
    let time = fixture
        .host
        .store
        .last_trusted_time()
        .await
        .expect("initial time");
    let mut tampered = fixture.signed(/*wall_time_ms*/ 3_000, /*source_revision*/ 2);
    tampered.claims.wall_time_ms += 1;
    assert!(matches!(
        fixture
            .host
            .run_signed_maintenance(&config, &tampered)
            .await,
        Err(AuthBusAuthorityError::InvalidTrustedTimeSignature)
    ));
    assert_eq!(
        fixture
            .host
            .operational_snapshot(/*now_ms*/ 3_000)
            .await
            .unwrap(),
        before
    );
    assert_eq!(fixture.host.store.last_trusted_time().await.unwrap(), time);
    fixture
        .host
        .revoke_issuer(
            IssuerPurpose::TrustedTime,
            &id("issuer:maintenance-time"),
            Generation::new(/*value*/ 1).unwrap(),
            /*expected_revision*/ 1,
        )
        .await
        .expect("explicit issuer revocation");
    let after_revocation = fixture
        .host
        .operational_snapshot(/*now_ms*/ 3_000)
        .await
        .unwrap();
    assert!(matches!(
        fixture
            .host
            .run_signed_maintenance(
                &config,
                &fixture.signed(/*wall_time_ms*/ 3_000, /*source_revision*/ 2)
            )
            .await,
        Err(AuthBusAuthorityError::TrustedTimeIssuerMismatch)
    ));
    assert_eq!(
        fixture
            .host
            .operational_snapshot(/*now_ms*/ 3_000)
            .await
            .unwrap(),
        after_revocation
    );
    assert_eq!(fixture.host.store.last_trusted_time().await.unwrap(), time);
    assert_eq!(
        fixture.host.quota_snapshot(&quota.quota_key).await.unwrap(),
        quota
    );
    for reservation in reservations {
        assert_eq!(
            fixture
                .host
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
        .host
        .run_signed_maintenance(
            &maintenance(),
            &fixture.signed(/*wall_time_ms*/ 3_000, /*source_revision*/ 2),
        )
        .await
        .expect("first signed bounded pass");
    assert_eq!(
        (
            first.sweep.scanned,
            first.sweep.expired,
            first.sweep.indeterminate,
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
            .host
            .reservation(&live.reservation_id)
            .await
            .unwrap(),
        *live
    );
    let second = fixture
        .host
        .run_signed_maintenance(
            &maintenance(),
            &fixture.signed(/*wall_time_ms*/ 4_000, /*source_revision*/ 3),
        )
        .await
        .expect("second signed bounded pass");
    assert_eq!(
        (
            second.sweep.scanned,
            second.sweep.expired,
            second.sweep.indeterminate,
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
        fixture.host.checkpoint.read().unwrap()
    );
    assert_eq!(
        fixture
            .host
            .reservation(&live.reservation_id)
            .await
            .unwrap(),
        *live
    );
    for old in &reservations[..2] {
        let expired = fixture.host.reservation(&old.reservation_id).await.unwrap();
        assert_eq!(expired.state, ReservationState::Expired);
        assert_eq!(expired.amount, old.amount);
    }
    let quota = fixture.host.quota_snapshot(&live.quota_key).await.unwrap();
    assert_eq!(
        (quota.limit, quota.available, quota.reserved, quota.consumed),
        (3, 2, 1, 0)
    );
}

#[tokio::test]
async fn signed_maintenance_holds_issuer_gate_before_waiting_for_the_writer() {
    let fixture = Fixture::new().await;
    let config = maintenance();
    let signed = fixture.signed(/*wall_time_ms*/ 3_000, /*source_revision*/ 1);
    let issuer = id("issuer:maintenance-time");
    let writer = fixture.host.writer_fence.lock().await;
    let work = fixture.host.run_signed_maintenance(&config, &signed);
    tokio::pin!(work);
    let mut context = Context::from_waker(Waker::noop());
    assert!(matches!(work.as_mut().poll(&mut context), Poll::Pending));
    assert!(fixture.host.issuer_gate.try_write().is_err());
    let revocation = fixture.host.revoke_issuer(
        IssuerPurpose::TrustedTime,
        &issuer,
        Generation::new(/*value*/ 1).unwrap(),
        /*expected_revision*/ 1,
    );
    tokio::pin!(revocation);
    assert!(matches!(
        revocation.as_mut().poll(&mut context),
        Poll::Pending
    ));
    drop(writer);
    let report = work
        .await
        .expect("maintenance finishes under the original issuer read guard");
    assert_eq!(
        report.snapshot.checkpoint.digest,
        report.snapshot.frontier_digest
    );
    revocation
        .await
        .expect("revocation follows completed publication");
    let after = fixture
        .host
        .operational_snapshot(/*now_ms*/ 3_000)
        .await
        .unwrap();
    assert!(matches!(
        fixture
            .host
            .run_signed_maintenance(
                &config,
                &fixture.signed(/*wall_time_ms*/ 4_000, /*source_revision*/ 2)
            )
            .await,
        Err(AuthBusAuthorityError::TrustedTimeIssuerMismatch)
    ));
    assert_eq!(
        fixture
            .host
            .operational_snapshot(/*now_ms*/ 3_000)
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
        .host
        .run_signed_maintenance(&maintenance(), &first)
        .await
        .expect("initial signed observation has no earlier durable time");
    let time = fixture
        .host
        .observe_trusted_time_attestation(&first)
        .await
        .expect("general signed observation remains exactly idempotent");
    fixture
        .host
        .run_maintenance(&maintenance(), time.clone())
        .await
        .expect("general bounded reconciliation may reuse its trusted sample");
    assert_eq!(
        fixture.host.store.last_trusted_time().await.unwrap(),
        Some(time.clone())
    );
    let Fixture {
        host,
        key: _,
        _root: root,
    } = fixture;
    host.store.pool.close().await;
    drop(host);
    let reopened = AuthBusAuthorityHost::open(
        &root.path().join("database/authority.sqlite"),
        root.path().join("witness/checkpoint.json"),
        "signed-maintenance-test",
    )
    .await
    .expect("actual durable owner reopen");
    let before = reopened
        .operational_snapshot(/*now_ms*/ 1_000)
        .await
        .unwrap();
    assert_eq!(
        reopened.store.last_trusted_time().await.unwrap(),
        Some(time.clone())
    );
    assert!(matches!(
        reopened
            .run_signed_maintenance(&maintenance(), &first)
            .await,
        Err(AuthBusAuthorityError::InvalidInput(
            "signed maintenance requires a fresh monotone durable time attestation"
        ))
    ));
    assert_eq!(
        reopened
            .operational_snapshot(/*now_ms*/ 1_000)
            .await
            .unwrap(),
        before
    );
    assert_eq!(
        reopened.store.last_trusted_time().await.unwrap(),
        Some(time)
    );
    let report = reopened
        .run_signed_maintenance(&maintenance(), &fresh)
        .await
        .expect("same wall time with a strictly newer signed revision is fresh");
    let advanced = reopened.store.last_trusted_time().await.unwrap().unwrap();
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
        .operational_snapshot(/*now_ms*/ 1_000)
        .await
        .unwrap();
    assert!(matches!(
        reopened
            .run_signed_maintenance(&maintenance(), &rollback)
            .await,
        Err(AuthBusAuthorityError::InvalidInput(
            "signed maintenance requires a fresh monotone durable time attestation"
        ))
    ));
    assert_eq!(
        reopened
            .operational_snapshot(/*now_ms*/ 1_000)
            .await
            .unwrap(),
        after_fresh
    );
    assert_eq!(
        reopened.store.last_trusted_time().await.unwrap(),
        Some(advanced)
    );
    reopened.store.pool.close().await;
}
