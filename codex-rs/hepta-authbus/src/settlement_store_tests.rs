use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use tempfile::TempDir;

use super::*;
use crate::PolicyDecision;
use crate::PolicySpec;
use crate::QuotaSpec;
use crate::ReservationRequest;
use crate::SettlementEvidenceClaims;
use crate::SignedSettlementEvidence;
use codex_hepta_types::Generation;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("valid test identifier")
}

fn sample(revision: u64, wall_time_ms: u64) -> TrustedTimeSample {
    TrustedTimeSample::new(
        wall_time_ms,
        revision,
        Digest32::of_bytes(format!("trusted-time:{revision}:{wall_time_ms}").as_bytes()),
    )
    .expect("valid trusted time")
}

async fn configured() -> (
    TempDir,
    AuthBusAuthorityStore,
    PolicyDecision,
    QuotaReservation,
) {
    let root = TempDir::new().expect("temp dir");
    let store = AuthBusAuthorityStore::open(&root.path().join("authbus.sqlite"))
        .await
        .expect("open authority store");
    let scope = Digest32::of_bytes(b"provider-scope");
    let policy = store
        .create_policy(
            PolicySpec {
                policy_id: id("policy:provider"),
                principal: id("principal:agent"),
                action: id("action:provider.call"),
                scope_digest: scope,
                effect: PolicyEffect::Allow,
                not_before_ms: 1_000,
                expires_at_ms: 10_000,
            },
            sample(/*revision*/ 1, /*wall_time_ms*/ 1_100),
        )
        .await
        .expect("create policy");
    let decision = store
        .authorize(
            &policy.principal,
            &policy.action,
            scope,
            /*policy_revision*/ 1,
            sample(/*revision*/ 2, /*wall_time_ms*/ 1_200),
        )
        .await
        .expect("authorize");
    let quota = store
        .create_quota(
            QuotaSpec {
                quota_key: id("quota:provider"),
                principal: policy.principal,
                scope_digest: scope,
                unit: id("unit:request"),
                period_id: id("period:one"),
                limit: 10,
            },
            sample(/*revision*/ 3, /*wall_time_ms*/ 1_300),
        )
        .await
        .expect("create quota");
    let reservation = store
        .reserve(
            &decision,
            ReservationRequest {
                quota_key: quota.quota_key,
                operation_id: id("operation:one"),
                amount: 7,
                effect_digest: Digest32::of_bytes(b"dispatch"),
                expected_quota_revision: 1,
                expires_at_ms: 5_000,
            },
            sample(/*revision*/ 4, /*wall_time_ms*/ 1_400),
        )
        .await
        .expect("reserve");
    (root, store, decision, reservation)
}

async fn issuer(store: &AuthBusAuthorityStore, key: &SigningKey) -> SettlementIssuerRegistration {
    let issuer_id = id("issuer:settlement");
    let key_epoch = Generation::new(/*value*/ 1).expect("generation");
    store
        .enroll_issuer(
            IssuerPurpose::Settlement,
            crate::IssuerSpec {
                issuer_id: issuer_id.clone(),
                key_epoch,
                verifying_key: key.verifying_key(),
            },
        )
        .await
        .expect("enroll the durable settlement issuer");
    store
        .settlement_issuer(&issuer_id, key_epoch)
        .await
        .expect("read the registered settlement issuer")
}

fn evidence(
    key: &SigningKey,
    reservation: &QuotaReservation,
    status: SettlementStatus,
    observed_cost: u64,
    observed_at_ms: u64,
) -> SignedSettlementEvidence {
    let claims = SettlementEvidenceClaims {
        issuer_id: id("issuer:settlement"),
        key_epoch: Generation::new(/*value*/ 1).expect("generation"),
        reservation_id: reservation.reservation_id.clone(),
        operation_id: reservation.operation_id.clone(),
        status,
        observed_cost,
        terminal_evidence_digest: Digest32::of_bytes(b"provider-terminal-evidence"),
        observed_at_ms,
        expires_at_ms: observed_at_ms + 2_000,
    };
    let signature = key.sign(&claims.signing_bytes()).to_bytes();
    SignedSettlementEvidence { claims, signature }
}

#[tokio::test]
async fn dispatch_rejects_effect_digest_drift_before_crossing_the_boundary() {
    let (_root, store, _decision, reservation) = configured().await;
    assert!(matches!(
        store
            .mark_dispatch_attempted(
                &reservation.reservation_id,
                /*expected_revision*/ 1,
                Digest32::of_bytes(b"other-effect"),
                sample(/*revision*/ 5, /*wall_time_ms*/ 1_500),
            )
            .await,
        Err(AuthBusAuthorityError::InvalidTransition)
    ));
    let current = store
        .reservation(&reservation.reservation_id)
        .await
        .expect("reservation remains readable");
    assert_eq!(current.state, ReservationState::Held);
    assert_eq!(current.effect_digest, reservation.effect_digest);
}

#[tokio::test]
async fn completed_settlement_is_conservative_and_idempotent() {
    let (_root, store, _decision, reservation) = configured().await;
    let dispatched = store
        .mark_dispatch_attempted(
            &reservation.reservation_id,
            /*expected_revision*/ 1,
            Digest32::of_bytes(b"dispatch"),
            sample(/*revision*/ 5, /*wall_time_ms*/ 1_500),
        )
        .await
        .expect("mark dispatch");
    let key = SigningKey::from_bytes(&[9; 32]);
    let issuer = issuer(&store, &key).await;
    let signed = evidence(
        &key,
        &dispatched,
        SettlementStatus::Completed,
        /*observed_cost*/ 5,
        /*observed_at_ms*/ 1_600,
    );
    let settled = store
        .settle(
            &issuer,
            &signed,
            sample(/*revision*/ 6, /*wall_time_ms*/ 1_600),
        )
        .await
        .expect("settle");
    assert_eq!(settled.state, ReservationState::Settled);
    assert_eq!(settled.observed_cost, 5);
    assert!(!settled.authority.grants_any());
    assert_eq!(
        store
            .quota_snapshot(&reservation.quota_key)
            .await
            .expect("quota snapshot"),
        QuotaSnapshot {
            quota_key: reservation.quota_key.clone(),
            principal: reservation.principal.clone(),
            scope_digest: Digest32::of_bytes(b"provider-scope"),
            unit: id("unit:request"),
            period_id: id("period:one"),
            limit: 10,
            available: 5,
            reserved: 0,
            consumed: 5,
            revision: 3,
        }
    );
    assert_eq!(
        store
            .settle(
                &issuer,
                &signed,
                sample(/*revision*/ 7, /*wall_time_ms*/ 1_700)
            )
            .await
            .expect("exact settlement retry"),
        settled
    );
    let changed = evidence(
        &key,
        &dispatched,
        SettlementStatus::Completed,
        /*observed_cost*/ 4,
        /*observed_at_ms*/ 1_600,
    );
    assert!(matches!(
        store
            .settle(
                &issuer,
                &changed,
                sample(/*revision*/ 8, /*wall_time_ms*/ 1_800)
            )
            .await,
        Err(AuthBusAuthorityError::IdempotencyConflict)
    ));
}

#[tokio::test]
async fn unknown_expired_effect_keeps_reserve_until_signed_terminal_evidence() {
    let (_root, store, _decision, reservation) = configured().await;
    let dispatched = store
        .mark_dispatch_attempted(
            &reservation.reservation_id,
            /*expected_revision*/ 1,
            Digest32::of_bytes(b"dispatch"),
            sample(/*revision*/ 5, /*wall_time_ms*/ 1_500),
        )
        .await
        .expect("mark dispatch");
    let indeterminate = store
        .reconcile_expired_reservation(
            &reservation.reservation_id,
            /*expected_revision*/ 2,
            sample(/*revision*/ 6, /*wall_time_ms*/ 5_100),
        )
        .await
        .expect("expire after dispatch");
    assert_eq!(indeterminate.state, ReservationState::Indeterminate);
    let held = store
        .quota_snapshot(&reservation.quota_key)
        .await
        .expect("quota snapshot");
    assert_eq!((held.available, held.reserved, held.consumed), (3, 7, 0));

    let key = SigningKey::from_bytes(&[10; 32]);
    let issuer = issuer(&store, &key).await;
    let signed = evidence(
        &key,
        &dispatched,
        SettlementStatus::Completed,
        /*observed_cost*/ 5,
        /*observed_at_ms*/ 5_200,
    );
    store
        .settle(
            &issuer,
            &signed,
            sample(/*revision*/ 7, /*wall_time_ms*/ 5_200),
        )
        .await
        .expect("late terminal settlement");
    let closed = store
        .quota_snapshot(&reservation.quota_key)
        .await
        .expect("quota snapshot");
    assert_eq!(
        (closed.available, closed.reserved, closed.consumed),
        (5, 0, 5)
    );
}

#[tokio::test]
async fn revoked_policy_blocks_dispatch_and_held_expiry_refunds() {
    let (_root, store, decision, reservation) = configured().await;
    store
        .revoke_policy(
            decision.policy_id(),
            /*expected_revision*/ 1,
            sample(/*revision*/ 5, /*wall_time_ms*/ 1_500),
        )
        .await
        .expect("revoke policy");
    assert!(matches!(
        store
            .mark_dispatch_attempted(
                &reservation.reservation_id,
                /*expected_revision*/ 1,
                Digest32::of_bytes(b"dispatch"),
                sample(/*revision*/ 6, /*wall_time_ms*/ 1_600),
            )
            .await,
        Err(AuthBusAuthorityError::PolicyUnavailable)
    ));
    let expired = store
        .reconcile_expired_reservation(
            &reservation.reservation_id,
            /*expected_revision*/ 1,
            sample(/*revision*/ 7, /*wall_time_ms*/ 5_100),
        )
        .await
        .expect("refund undispatched expiry");
    assert_eq!(expired.state, ReservationState::Expired);
    let quota = store
        .quota_snapshot(&reservation.quota_key)
        .await
        .expect("quota snapshot");
    assert_eq!(
        (quota.available, quota.reserved, quota.consumed),
        (10, 0, 0)
    );
}

#[tokio::test]
async fn explicit_cancel_refunds_only_undispatched_reservation() {
    let (_root, store, _decision, reservation) = configured().await;
    let cancelled = store
        .cancel_reservation(
            &reservation.reservation_id,
            reservation.revision,
            sample(/*revision*/ 5, /*wall_time_ms*/ 1_500),
        )
        .await
        .expect("cancel held reservation");
    assert_eq!(cancelled.state, ReservationState::Cancelled);
    let quota = store
        .quota_snapshot(&reservation.quota_key)
        .await
        .expect("quota snapshot");
    assert_eq!(
        (quota.available, quota.reserved, quota.consumed),
        (10, 0, 0)
    );
    assert_eq!(
        store
            .cancel_reservation(
                &reservation.reservation_id,
                reservation.revision,
                sample(/*revision*/ 6, /*wall_time_ms*/ 1_600),
            )
            .await
            .expect("cancel retry"),
        cancelled
    );
}

#[tokio::test]
async fn sqlite_rejects_illegal_state_jump_and_live_row_deletion() {
    let (_root, store, _decision, reservation) = configured().await;
    let illegal = sqlx::query(
        "UPDATE authbus_quota_reservation SET state = 'settled'
         WHERE reservation_id = ?",
    )
    .bind(reservation.reservation_id.as_str())
    .execute(&store.pool)
    .await;
    assert!(illegal.is_err(), "direct illegal state jump was accepted");

    let deleted = sqlx::query("DELETE FROM authbus_quota_reservation WHERE reservation_id = ?")
        .bind(reservation.reservation_id.as_str())
        .execute(&store.pool)
        .await;
    assert!(deleted.is_err(), "live reservation deletion was accepted");
}

#[tokio::test]
async fn terminal_compaction_preserves_operation_idempotency_without_lifetime_capacity_use() {
    let (_root, store, decision, reservation) = configured().await;
    let dispatched = store
        .mark_dispatch_attempted(
            &reservation.reservation_id,
            reservation.revision,
            reservation.effect_digest,
            sample(/*revision*/ 5, /*wall_time_ms*/ 1_500),
        )
        .await
        .expect("mark dispatch");
    let key = SigningKey::from_bytes(&[33; 32]);
    let issuer = issuer(&store, &key).await;
    let signed = evidence(
        &key,
        &dispatched,
        SettlementStatus::Completed,
        /*observed_cost*/ 5,
        /*observed_at_ms*/ 1_600,
    );
    store
        .settle(
            &issuer,
            &signed,
            sample(/*revision*/ 6, /*wall_time_ms*/ 1_600),
        )
        .await
        .expect("settle");
    assert_eq!(
        store
            .compact_terminal_reservations(/*older_than_ms*/ 2_000, /*limit*/ 16)
            .await
            .expect("compact"),
        1
    );
    let retry = store
        .reserve(
            &decision,
            ReservationRequest {
                quota_key: reservation.quota_key.clone(),
                operation_id: reservation.operation_id.clone(),
                amount: reservation.amount,
                effect_digest: reservation.effect_digest,
                expected_quota_revision: 1,
                expires_at_ms: reservation.expires_at_ms,
            },
            sample(/*revision*/ 7, /*wall_time_ms*/ 1_700),
        )
        .await
        .expect("archived exact retry");
    assert_eq!(retry.state, ReservationState::Settled);
    let quota = store
        .quota_snapshot(&reservation.quota_key)
        .await
        .expect("quota snapshot");
    assert_eq!((quota.available, quota.reserved, quota.consumed), (5, 0, 5));
}

async fn dispatched(
    store: &AuthBusAuthorityStore,
    reservation: &QuotaReservation,
) -> QuotaReservation {
    store
        .mark_dispatch_attempted(
            &reservation.reservation_id,
            reservation.revision,
            reservation.effect_digest,
            sample(/*revision*/ 5, /*wall_time_ms*/ 1_500),
        )
        .await
        .expect("mark dispatch")
}

async fn assert_accounting_unchanged(
    store: &AuthBusAuthorityStore,
    reservation: &QuotaReservation,
    quota: &QuotaSnapshot,
) {
    assert_eq!(
        store
            .reservation(&reservation.reservation_id)
            .await
            .expect("read unchanged reservation"),
        *reservation
    );
    assert_eq!(
        store
            .quota_snapshot(&reservation.quota_key)
            .await
            .expect("read unchanged quota"),
        *quota
    );
}

#[tokio::test]
async fn settlement_reloads_revocation_before_first_terminal_write() {
    let (root, store, _decision, reservation) = configured().await;
    let reservation = dispatched(&store, &reservation).await;
    let key = SigningKey::from_bytes(&[91; 32]);
    let cached = issuer(&store, &key).await;
    let signed = evidence(
        &key,
        &reservation,
        SettlementStatus::Completed,
        /*observed_cost*/ 5,
        /*observed_at_ms*/ 1_600,
    );
    let quota = store
        .quota_snapshot(&reservation.quota_key)
        .await
        .expect("quota before rejected settlement");
    // A second handle changes persistent authority after the caller cached it.
    let other = AuthBusAuthorityStore::open(&root.path().join("authbus.sqlite"))
        .await
        .expect("open independent authority handle");
    other
        .revoke_issuer(
            IssuerPurpose::Settlement,
            &cached.issuer_id,
            cached.key_epoch,
            /*expected_revision*/ 1,
        )
        .await
        .expect("revoke after the cached registration was read");
    assert!(!cached.revoked);
    assert!(matches!(
        store
            .settle(
                &cached,
                &signed,
                sample(/*revision*/ 6, /*wall_time_ms*/ 1_600),
            )
            .await,
        Err(AuthBusAuthorityError::SettlementIssuerRevoked)
    ));
    assert_accounting_unchanged(&store, &reservation, &quota).await;
    // Trusted-time observations are an existing independent durable effect.
    assert_eq!(
        store.last_trusted_time().await.expect("trusted-time floor"),
        Some(sample(/*revision*/ 6, /*wall_time_ms*/ 1_600))
    );
}

#[tokio::test]
async fn terminal_replay_rechecks_signature_route_identity_and_expiry() {
    let (_root, store, _decision, reservation) = configured().await;
    let reservation = dispatched(&store, &reservation).await;
    let key = SigningKey::from_bytes(&[92; 32]);
    let mut cached = issuer(&store, &key).await;
    let signed = evidence(
        &key,
        &reservation,
        SettlementStatus::Completed,
        /*observed_cost*/ 5,
        /*observed_at_ms*/ 1_600,
    );
    let settled = store
        .settle(
            &cached,
            &signed,
            sample(/*revision*/ 6, /*wall_time_ms*/ 1_600),
        )
        .await
        .expect("first terminal commit");
    let terminal = store
        .reservation(&reservation.reservation_id)
        .await
        .expect("terminal reservation");
    let quota = store
        .quota_snapshot(&reservation.quota_key)
        .await
        .expect("terminal quota");

    let mut bad_signature = SignedSettlementEvidence {
        claims: signed.claims.clone(),
        signature: signed.signature,
    };
    bad_signature.signature[0] ^= 1;
    assert!(matches!(
        store
            .settle(
                &cached,
                &bad_signature,
                sample(/*revision*/ 7, /*wall_time_ms*/ 1_700),
            )
            .await,
        Err(AuthBusAuthorityError::InvalidSettlementSignature)
    ));
    assert_accounting_unchanged(&store, &terminal, &quota).await;

    let mut wrong_route = signed.claims.clone();
    wrong_route.operation_id = id("operation:other");
    let wrong_route = SignedSettlementEvidence {
        signature: key.sign(&wrong_route.signing_bytes()).to_bytes(),
        claims: wrong_route,
    };
    assert!(matches!(
        store
            .settle(
                &cached,
                &wrong_route,
                sample(/*revision*/ 8, /*wall_time_ms*/ 1_800),
            )
            .await,
        Err(AuthBusAuthorityError::SettlementEvidenceMismatch)
    ));
    assert_accounting_unchanged(&store, &terminal, &quota).await;

    cached.key_epoch = Generation::new(/*value*/ 2).expect("generation");
    assert!(matches!(
        store
            .settle(
                &cached,
                &signed,
                sample(/*revision*/ 9, /*wall_time_ms*/ 1_900),
            )
            .await,
        Err(AuthBusAuthorityError::SettlementIssuerMismatch)
    ));
    cached.key_epoch = signed.claims.key_epoch;
    cached.issuer_id = id("issuer:other");
    assert!(matches!(
        store
            .settle(
                &cached,
                &signed,
                sample(/*revision*/ 10, /*wall_time_ms*/ 2_000),
            )
            .await,
        Err(AuthBusAuthorityError::SettlementIssuerMismatch)
    ));
    cached.issuer_id = signed.claims.issuer_id.clone();
    assert_accounting_unchanged(&store, &terminal, &quota).await;
    assert_eq!(
        store
            .settle(
                &cached,
                &signed,
                sample(/*revision*/ 11, /*wall_time_ms*/ 2_100),
            )
            .await
            .expect("unchanged authenticated terminal replay"),
        settled
    );
    assert!(matches!(
        store
            .settle(
                &cached,
                &signed,
                sample(/*revision*/ 12, /*wall_time_ms*/ 3_600),
            )
            .await,
        Err(AuthBusAuthorityError::InvalidSettlementEvidence)
    ));
    assert_accounting_unchanged(&store, &terminal, &quota).await;
}

#[tokio::test]
async fn terminal_replay_rejects_a_revoked_cached_issuer() {
    let (root, store, _decision, reservation) = configured().await;
    let reservation = dispatched(&store, &reservation).await;
    let key = SigningKey::from_bytes(&[93; 32]);
    let cached = issuer(&store, &key).await;
    let signed = evidence(
        &key,
        &reservation,
        SettlementStatus::Completed,
        /*observed_cost*/ 5,
        /*observed_at_ms*/ 1_600,
    );
    store
        .settle(
            &cached,
            &signed,
            sample(/*revision*/ 6, /*wall_time_ms*/ 1_600),
        )
        .await
        .expect("first terminal commit");
    let terminal = store
        .reservation(&reservation.reservation_id)
        .await
        .expect("terminal reservation");
    let quota = store
        .quota_snapshot(&reservation.quota_key)
        .await
        .expect("terminal quota");
    let other = AuthBusAuthorityStore::open(&root.path().join("authbus.sqlite"))
        .await
        .expect("open independent authority handle");
    other
        .revoke_issuer(
            IssuerPurpose::Settlement,
            &cached.issuer_id,
            cached.key_epoch,
            /*expected_revision*/ 1,
        )
        .await
        .expect("revoke terminal signer");
    assert!(!cached.revoked);
    assert!(matches!(
        store
            .settle(
                &cached,
                &signed,
                sample(/*revision*/ 7, /*wall_time_ms*/ 1_700),
            )
            .await,
        Err(AuthBusAuthorityError::SettlementIssuerRevoked)
    ));
    assert_accounting_unchanged(&store, &terminal, &quota).await;
}

#[tokio::test]
async fn settlement_reloads_rotation_and_rejects_caller_key_substitution() {
    let (_root, store, _decision, reservation) = configured().await;
    let reservation = dispatched(&store, &reservation).await;
    let old_key = SigningKey::from_bytes(&[94; 32]);
    let old = issuer(&store, &old_key).await;
    let old_evidence = evidence(
        &old_key,
        &reservation,
        SettlementStatus::Completed,
        /*observed_cost*/ 5,
        /*observed_at_ms*/ 1_600,
    );
    let quota = store
        .quota_snapshot(&reservation.quota_key)
        .await
        .expect("quota before rotation");
    let new_key = SigningKey::from_bytes(&[95; 32]);
    let epoch = Generation::new(/*value*/ 2).expect("generation");
    store
        .rotate_issuer(
            IssuerPurpose::Settlement,
            crate::IssuerSpec {
                issuer_id: old.issuer_id.clone(),
                key_epoch: epoch,
                verifying_key: new_key.verifying_key(),
            },
            old.key_epoch,
            /*expected_revision*/ 1,
        )
        .await
        .expect("rotate durable issuer");
    assert!(matches!(
        store
            .settle(
                &old,
                &old_evidence,
                sample(/*revision*/ 6, /*wall_time_ms*/ 1_600),
            )
            .await,
        Err(AuthBusAuthorityError::SettlementIssuerRevoked)
    ));
    assert_accounting_unchanged(&store, &reservation, &quota).await;
    let mut current = store
        .settlement_issuer(&old.issuer_id, epoch)
        .await
        .expect("current issuer");
    let mut new_claims = old_evidence.claims.clone();
    new_claims.key_epoch = epoch;
    // The public fields remain an explicitly open API gap in this finite repair.
    // Even a matching caller-selected key must not replace the durable key.
    current.verifying_key = old_key.verifying_key();
    let forged = SignedSettlementEvidence {
        signature: old_key.sign(&new_claims.signing_bytes()).to_bytes(),
        claims: new_claims.clone(),
    };
    assert!(matches!(
        store
            .settle(
                &current,
                &forged,
                sample(/*revision*/ 7, /*wall_time_ms*/ 1_700),
            )
            .await,
        Err(AuthBusAuthorityError::InvalidSettlementSignature)
    ));
    assert_accounting_unchanged(&store, &reservation, &quota).await;

    current.verifying_key = new_key.verifying_key();
    let authentic = SignedSettlementEvidence {
        signature: new_key.sign(&new_claims.signing_bytes()).to_bytes(),
        claims: new_claims,
    };
    let result = store
        .settle(
            &current,
            &authentic,
            sample(/*revision*/ 8, /*wall_time_ms*/ 1_800),
        )
        .await
        .expect("current durable key settles once");
    assert_eq!(result.state, ReservationState::Settled);
    assert_eq!(result.observed_cost, 5);
    let final_quota = store
        .quota_snapshot(&reservation.quota_key)
        .await
        .expect("settled quota");
    assert_eq!(
        (
            final_quota.available,
            final_quota.reserved,
            final_quota.consumed
        ),
        (5, 0, 5)
    );
}

#[tokio::test]
async fn settlement_requires_the_persisted_settlement_purpose() {
    let (_root, store, _decision, reservation) = configured().await;
    let reservation = dispatched(&store, &reservation).await;
    let key = SigningKey::from_bytes(&[96; 32]);
    let other_root = TempDir::new().expect("independent issuer registry");
    let other = AuthBusAuthorityStore::open(&other_root.path().join("authority.sqlite"))
        .await
        .expect("open unrelated authority registry");
    let cached = issuer(&other, &key).await;
    let signed = evidence(
        &key,
        &reservation,
        SettlementStatus::Completed,
        /*observed_cost*/ 5,
        /*observed_at_ms*/ 1_600,
    );
    let quota = store
        .quota_snapshot(&reservation.quota_key)
        .await
        .expect("unsettled quota");
    assert!(matches!(
        store
            .settle(
                &cached,
                &signed,
                sample(/*revision*/ 6, /*wall_time_ms*/ 1_600),
            )
            .await,
        Err(AuthBusAuthorityError::IssuerMissing)
    ));
    store
        .enroll_issuer(
            IssuerPurpose::Message,
            crate::IssuerSpec {
                issuer_id: cached.issuer_id.clone(),
                key_epoch: cached.key_epoch,
                verifying_key: key.verifying_key(),
            },
        )
        .await
        .expect("register the same key for a different purpose");
    assert!(matches!(
        store
            .settle(
                &cached,
                &signed,
                sample(/*revision*/ 7, /*wall_time_ms*/ 1_700),
            )
            .await,
        Err(AuthBusAuthorityError::IssuerMissing)
    ));
    assert_accounting_unchanged(&store, &reservation, &quota).await;
}
