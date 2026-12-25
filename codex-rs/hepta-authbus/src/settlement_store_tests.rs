use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use tempfile::TempDir;

use super::*;
use crate::IssuerPurpose;
use crate::IssuerRecord;
use crate::IssuerSpec;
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

async fn enroll_settlement(store: &AuthBusAuthorityStore, key: &SigningKey) -> IssuerRecord {
    store
        .enroll_issuer(
            IssuerPurpose::Settlement,
            IssuerSpec {
                issuer_id: id("issuer:settlement"),
                key_epoch: Generation::new(/*value*/ 1).expect("generation"),
                verifying_key: key.verifying_key().into(),
            },
        )
        .await
        .expect("enroll settlement issuer")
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
    SignedSettlementEvidence {
        claims,
        signature: signature.into(),
    }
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
    enroll_settlement(&store, &key).await;
    let signed = evidence(
        &key,
        &dispatched,
        SettlementStatus::Completed,
        /*observed_cost*/ 5,
        /*observed_at_ms*/ 1_600,
    );
    let settled = store
        .settle(&signed, sample(/*revision*/ 6, /*wall_time_ms*/ 1_600))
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
            .settle(&signed, sample(/*revision*/ 7, /*wall_time_ms*/ 1_700))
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
            .settle(&changed, sample(/*revision*/ 8, /*wall_time_ms*/ 1_800))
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
    enroll_settlement(&store, &key).await;
    let signed = evidence(
        &key,
        &dispatched,
        SettlementStatus::Completed,
        /*observed_cost*/ 5,
        /*observed_at_ms*/ 5_200,
    );
    store
        .settle(&signed, sample(/*revision*/ 7, /*wall_time_ms*/ 5_200))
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
async fn dispatch_claim_is_exclusive_but_recording_an_existing_attempt_remains_idempotent() {
    let (_root, store, _, reservation) = configured().await;
    let time = sample(/*revision*/ 5, /*wall_time_ms*/ 1_500);
    let (first, second) = tokio::join!(
        store.claim_dispatch_attempt(
            &reservation.reservation_id,
            reservation.revision,
            reservation.effect_digest,
            time.clone(),
        ),
        store.claim_dispatch_attempt(
            &reservation.reservation_id,
            reservation.revision,
            reservation.effect_digest,
            time.clone(),
        ),
    );
    let (winner, other) = match (first, second) {
        (Ok(winner), Err(other)) | (Err(other), Ok(winner)) => (winner, other),
        result => panic!("expected one dispatch claim and one rejection, got {result:?}"),
    };
    assert!(matches!(other, AuthBusAuthorityError::RevisionConflict));
    assert_eq!(winner.state, ReservationState::DispatchAttempted);
    assert_eq!(
        store
            .mark_dispatch_attempted(
                &reservation.reservation_id,
                reservation.revision,
                reservation.effect_digest,
                time,
            )
            .await
            .expect("existing attempt remains readable via legacy record"),
        winner
    );
}

#[tokio::test]
async fn terminal_compaction_preserves_operation_idempotency_without_lifetime_capacity_use() {
    let (_root, store, decision, reservation) = configured().await;
    assert_eq!(
        store
            .reservation_by_operation(&reservation.operation_id)
            .await
            .expect("read live reservation"),
        Some(reservation.clone())
    );
    assert_eq!(
        store
            .reservation_by_operation(&id("operation:missing"))
            .await
            .expect("look up missing reservation"),
        None
    );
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
    enroll_settlement(&store, &key).await;
    let signed = evidence(
        &key,
        &dispatched,
        SettlementStatus::Completed,
        /*observed_cost*/ 5,
        /*observed_at_ms*/ 1_600,
    );
    store
        .settle(&signed, sample(/*revision*/ 6, /*wall_time_ms*/ 1_600))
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
    assert_eq!(
        store
            .reservation_by_operation(&retry.operation_id)
            .await
            .expect("read archived reservation"),
        Some(retry)
    );
    let quota = store
        .quota_snapshot(&reservation.quota_key)
        .await
        .expect("quota snapshot");
    assert_eq!((quota.available, quota.reserved, quota.consumed), (5, 0, 5));
}

#[tokio::test]
async fn settlement_rejects_a_signature_not_registered_in_the_owner_transaction() {
    let (_root, store, _decision, reservation) = configured().await;
    let dispatched = store
        .mark_dispatch_attempted(
            &reservation.reservation_id,
            reservation.revision,
            reservation.effect_digest,
            sample(/*revision*/ 5, /*wall_time_ms*/ 1_500),
        )
        .await
        .expect("mark dispatch");
    let registered = SigningKey::from_bytes(&[44; 32]);
    enroll_settlement(&store, &registered).await;
    let forged = SigningKey::from_bytes(&[45; 32]);
    let signed = evidence(
        &forged,
        &dispatched,
        SettlementStatus::Completed,
        /*observed_cost*/ 5,
        /*observed_at_ms*/ 1_600,
    );
    assert!(matches!(
        store
            .settle(&signed, sample(/*revision*/ 6, /*wall_time_ms*/ 1_600))
            .await,
        Err(AuthBusAuthorityError::InvalidSettlementSignature)
    ));
}

#[tokio::test]
async fn settlement_reloads_and_enforces_current_issuer_revocation() {
    let (_root, store, _decision, reservation) = configured().await;
    let dispatched = store
        .mark_dispatch_attempted(
            &reservation.reservation_id,
            reservation.revision,
            reservation.effect_digest,
            sample(/*revision*/ 5, /*wall_time_ms*/ 1_500),
        )
        .await
        .expect("mark dispatch");
    let key = SigningKey::from_bytes(&[46; 32]);
    let record = enroll_settlement(&store, &key).await;
    store
        .revoke_issuer(
            IssuerPurpose::Settlement,
            &record.issuer_id,
            record.key_epoch,
            record.revision,
        )
        .await
        .expect("revoke issuer");
    let signed = evidence(
        &key,
        &dispatched,
        SettlementStatus::Completed,
        /*observed_cost*/ 5,
        /*observed_at_ms*/ 1_600,
    );
    assert!(matches!(
        store
            .settle(&signed, sample(/*revision*/ 6, /*wall_time_ms*/ 1_600))
            .await,
        Err(AuthBusAuthorityError::SettlementIssuerRevoked)
    ));
}

async fn registered(
    key: &SigningKey,
) -> (
    TempDir,
    AuthBusAuthorityStore,
    PolicyDecision,
    QuotaReservation,
) {
    let fixture = configured().await;
    enroll_settlement(&fixture.1, key).await;
    fixture
}

#[tokio::test]
async fn settlement_rereads_registration_and_revocation_inside_the_commit_transaction() {
    let (_root, store, _decision, reservation) = configured().await;
    let dispatched = store
        .mark_dispatch_attempted(
            &reservation.reservation_id,
            1,
            reservation.effect_digest,
            sample(/*revision*/ 5, /*wall_time_ms*/ 1_500),
        )
        .await
        .unwrap();
    let key = SigningKey::from_bytes(&[42; 32]);
    let signed = evidence(
        &key,
        &dispatched,
        SettlementStatus::Completed,
        /*observed_cost*/ 5,
        /*observed_at_ms*/ 1_600,
    );
    let quota = store.quota_snapshot(&dispatched.quota_key).await.unwrap();
    assert!(matches!(
        store
            .settle(&signed, sample(/*revision*/ 6, /*wall_time_ms*/ 1_600))
            .await,
        Err(AuthBusAuthorityError::IssuerMissing)
    ));
    enroll_settlement(&store, &key).await;
    let snapshot = store
        .issuer_record(
            IssuerPurpose::Settlement,
            &signed.claims.issuer_id,
            signed.claims.key_epoch,
        )
        .await
        .unwrap();
    store
        .revoke_issuer(
            IssuerPurpose::Settlement,
            &snapshot.issuer_id,
            snapshot.key_epoch,
            1,
        )
        .await
        .unwrap();
    assert_eq!(snapshot.state, crate::IssuerLifecycleState::Active);
    assert!(matches!(
        store.settle(&signed, sample(7, 1_700)).await,
        Err(AuthBusAuthorityError::SettlementIssuerRevoked)
    ));
    assert_eq!(
        store.quota_snapshot(&dispatched.quota_key).await.unwrap(),
        quota
    );
    assert_eq!(
        store.reservation(&dispatched.reservation_id).await.unwrap(),
        dispatched
    );
}

#[path = "settlement_issuer_tests.rs"]
mod issuer_boundary;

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
async fn terminal_replay_rechecks_signature_route_identity_and_expiry() {
    let (_root, store, _decision, reservation) = configured().await;
    let reservation = dispatched(&store, &reservation).await;
    let key = SigningKey::from_bytes(&[92; 32]);
    enroll_settlement(&store, &key).await;
    let signed = evidence(
        &key,
        &reservation,
        SettlementStatus::Completed,
        /*observed_cost*/ 5,
        /*observed_at_ms*/ 1_600,
    );
    let settled = store
        .settle(&signed, sample(/*revision*/ 6, /*wall_time_ms*/ 1_600))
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
        signature: signed.signature.clone(),
    };
    bad_signature.signature[0] ^= 1;
    assert!(matches!(
        store
            .settle(&bad_signature, sample(/*revision*/ 7, /*wall_time_ms*/ 1_700))
            .await,
        Err(AuthBusAuthorityError::InvalidSettlementSignature)
    ));
    assert_accounting_unchanged(&store, &terminal, &quota).await;

    let mut wrong_route = signed.claims.clone();
    wrong_route.operation_id = id("operation:other");
    let wrong_route = SignedSettlementEvidence {
        signature: key.sign(&wrong_route.signing_bytes()).to_bytes().into(),
        claims: wrong_route,
    };
    assert!(matches!(
        store
            .settle(&wrong_route, sample(/*revision*/ 8, /*wall_time_ms*/ 1_800))
            .await,
        Err(AuthBusAuthorityError::SettlementEvidenceMismatch)
    ));
    assert_accounting_unchanged(&store, &terminal, &quota).await;

    let mut wrong_epoch = signed.claims.clone();
    wrong_epoch.key_epoch = Generation::new(/*value*/ 2).expect("generation");
    let wrong_epoch = SignedSettlementEvidence {
        signature: key.sign(&wrong_epoch.signing_bytes()).to_bytes().into(),
        claims: wrong_epoch,
    };
    assert!(matches!(
        store
            .settle(&wrong_epoch, sample(/*revision*/ 9, /*wall_time_ms*/ 1_900))
            .await,
        Err(AuthBusAuthorityError::IssuerMissing)
    ));
    let mut wrong_issuer = signed.claims.clone();
    wrong_issuer.issuer_id = id("issuer:other");
    let wrong_issuer = SignedSettlementEvidence {
        signature: key.sign(&wrong_issuer.signing_bytes()).to_bytes().into(),
        claims: wrong_issuer,
    };
    assert!(matches!(
        store
            .settle(&wrong_issuer, sample(/*revision*/ 10, /*wall_time_ms*/ 2_000))
            .await,
        Err(AuthBusAuthorityError::IssuerMissing)
    ));
    assert_accounting_unchanged(&store, &terminal, &quota).await;
    assert_eq!(
        store
            .settle(&signed, sample(/*revision*/ 11, /*wall_time_ms*/ 2_100))
            .await
            .expect("unchanged authenticated terminal replay"),
        settled
    );
    assert!(matches!(
        store
            .settle(&signed, sample(/*revision*/ 12, /*wall_time_ms*/ 3_600))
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
    let cached = enroll_settlement(&store, &key).await;
    let signed = evidence(
        &key,
        &reservation,
        SettlementStatus::Completed,
        /*observed_cost*/ 5,
        /*observed_at_ms*/ 1_600,
    );
    store
        .settle(&signed, sample(/*revision*/ 6, /*wall_time_ms*/ 1_600))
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
    assert_eq!(cached.state, crate::IssuerLifecycleState::Active);
    assert!(matches!(
        store
            .settle(&signed, sample(/*revision*/ 7, /*wall_time_ms*/ 1_700))
            .await,
        Err(AuthBusAuthorityError::SettlementIssuerRevoked)
    ));
    assert_accounting_unchanged(&store, &terminal, &quota).await;
}
