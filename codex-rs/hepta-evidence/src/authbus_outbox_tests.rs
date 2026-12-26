use std::time::Duration;

use codex_hepta_authbus::Error;
use codex_hepta_authbus::IssuerRegistration;
use codex_hepta_authbus::SignedMessage;
use codex_hepta_authbus::SignedMessageClaims;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use codex_state::SqliteConfig;
use codex_utils_absolute_path::AbsolutePathBuf;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use tempfile::TempDir;

use crate::authbus_outbox::maintain;
use crate::store::now_millis;
use crate::*;

fn fixture(sequence: u64, expiry: u64) -> (IssuerRegistration, SignedMessage) {
    let key = SigningKey::from_bytes(&[37; 32]);
    let issuer = IssuerRegistration {
        issuer_id: StableId::new("issuer:queue").unwrap(),
        key_epoch: Generation::new(/*value*/ 1).unwrap(),
        verifying_key: key.verifying_key().into(),
        revoked: false,
    };
    let claims = SignedMessageClaims {
        issuer_id: issuer.issuer_id.clone(),
        key_epoch: issuer.key_epoch,
        message_id: StableId::new(format!("message:{sequence}")).unwrap(),
        subject_id: StableId::new("subject:queue").unwrap(),
        scope_digest: Digest32::of_bytes(b"route"),
        payload_digest: Digest32::of_bytes(b"payload"),
        sequence,
        expires_at_ms: expiry,
    };
    let signature = key.sign(&claims.signing_bytes()).to_bytes();
    (
        issuer,
        SignedMessage {
            claims,
            signature: signature.into(),
        },
    )
}

fn config(path: &std::path::Path) -> SqliteConfig {
    SqliteConfig::new_for_testing(AbsolutePathBuf::try_from(path.to_path_buf()).unwrap())
}

async fn enqueue(store: &HeptaEvidenceStore, sequence: u64) -> AuthBusDeliveryStatus {
    let (issuer, message) = fixture(sequence, u64::MAX);
    store
        .enqueue_authbus_message(
            &issuer,
            &message,
            &message.claims.subject_id,
            message.claims.scope_digest,
            b"payload",
        )
        .await
        .unwrap()
}

async fn claim(
    store: &HeptaEvidenceStore,
    id: Digest32,
    lease_ms: i64,
) -> Result<AuthBusDelivery, AuthBusOutboxError> {
    let (issuer, message) = fixture(/*sequence*/ 1, u64::MAX);
    let worker = StableId::new("worker:queue").unwrap();
    store
        .claim_authbus_delivery(
            &issuer,
            AuthBusClaimRequest {
                delivery_id: id,
                subject_id: &message.claims.subject_id,
                scope_digest: message.claims.scope_digest,
                worker_id: &worker,
                lease_ms,
            },
        )
        .await
}

#[tokio::test]
async fn enqueue_commit_response_loss_is_idempotent_across_reopen() {
    let temp = TempDir::new().unwrap();
    let sqlite = config(temp.path());
    let first = HeptaEvidenceStore::open(&sqlite).await.unwrap();
    let status = enqueue(&first, u64::MAX).await;
    first.pool.close().await;
    let second = HeptaEvidenceStore::open(&sqlite).await.unwrap();
    assert_eq!(enqueue(&second, u64::MAX).await, status);
    let (issuer, message) = fixture(u64::MAX, u64::MAX);
    assert_eq!(
        second
            .pending_authbus_deliveries(
                &message.claims.subject_id,
                message.claims.scope_digest,
                /*limit*/ 10
            )
            .await
            .unwrap(),
        vec![status.clone()]
    );
    let delivery = claim(&second, status.delivery_id, /*lease_ms*/ 60_000)
        .await
        .unwrap();
    assert_eq!(delivery.message.claims, message.claims);
    assert_eq!(delivery.payload, b"payload");
    let ack = Digest32::of_bytes(b"consumer receipt");
    second
        .ack_authbus_delivery(&issuer, &delivery.lease, ack)
        .await
        .unwrap();
    let before = second
        .authbus_delivery_status(status.delivery_id)
        .await
        .unwrap();
    let observed = second
        .retained_authbus_delivery(status.delivery_id)
        .await
        .unwrap();
    assert_eq!(observed.message.claims, message.claims);
    assert_eq!(observed.message.signature, message.signature);
    assert_eq!(observed.payload, b"payload");
    assert_eq!(observed.status, before);
    assert_eq!(
        second
            .authbus_delivery_status(status.delivery_id)
            .await
            .unwrap(),
        before,
        "retained observation must not claim, renew, acknowledge or requeue delivery"
    );
    assert!(matches!(
        second
            .ack_authbus_delivery(&issuer, &delivery.lease, ack)
            .await,
        Err(AuthBusOutboxError::Unavailable)
    ));
    second.pool.close().await;
    let reopened = HeptaEvidenceStore::open(&sqlite).await.unwrap();
    let status = reopened
        .authbus_delivery_status(status.delivery_id)
        .await
        .unwrap();
    assert_eq!(
        (status.state, status.acknowledgement),
        (AuthBusDeliveryState::Acked, Some(ack))
    );
    assert!(matches!(
        claim(&reopened, status.delivery_id, /*lease_ms*/ 60_000).await,
        Err(AuthBusOutboxError::Unavailable)
    ));
}

#[tokio::test]
async fn failed_insert_rolls_back_replay_and_direct_admission_cannot_be_upgraded() {
    let temp = TempDir::new().unwrap();
    let store = HeptaEvidenceStore::open(&config(temp.path()))
        .await
        .unwrap();
    sqlx::query(
        "CREATE TRIGGER fixture_insert_failure BEFORE INSERT ON authbus_outbox
        BEGIN SELECT RAISE(ABORT, 'fixture disk failure'); END",
    )
    .execute(&store.pool)
    .await
    .unwrap();
    let (issuer, message) = fixture(/*sequence*/ 1, u64::MAX);
    assert!(
        store
            .enqueue_authbus_message(
                &issuer,
                &message,
                &message.claims.subject_id,
                message.claims.scope_digest,
                b"payload"
            )
            .await
            .is_err()
    );
    sqlx::query("DROP TRIGGER fixture_insert_failure")
        .execute(&store.pool)
        .await
        .unwrap();
    enqueue(&store, /*sequence*/ 1).await;
    let (issuer, message) = fixture(/*sequence*/ 2, u64::MAX);
    store
        .admit_authbus_message(
            &issuer,
            &message,
            &message.claims.subject_id,
            message.claims.scope_digest,
            message.claims.payload_digest,
        )
        .await
        .unwrap();
    assert!(matches!(
        store
            .enqueue_authbus_message(
                &issuer,
                &message,
                &message.claims.subject_id,
                message.claims.scope_digest,
                b"payload"
            )
            .await,
        Err(AuthBusOutboxError::Admission(
            AuthBusAdmissionError::Authentication(Error::Replay)
        ))
    ));
}

#[tokio::test]
async fn payload_route_and_retained_message_identity_cannot_be_substituted() {
    let temp = TempDir::new().unwrap();
    let store = HeptaEvidenceStore::open(&config(temp.path()))
        .await
        .unwrap();
    let (issuer, message) = fixture(/*sequence*/ 1, u64::MAX);
    for payload in [b"different".as_slice(), &[0; 16_385]] {
        assert!(
            store
                .enqueue_authbus_message(
                    &issuer,
                    &message,
                    &message.claims.subject_id,
                    message.claims.scope_digest,
                    payload
                )
                .await
                .is_err()
        );
    }
    let other_subject = StableId::new("subject:other").unwrap();
    assert!(
        store
            .enqueue_authbus_message(
                &issuer,
                &message,
                &other_subject,
                message.claims.scope_digest,
                b"payload"
            )
            .await
            .is_err()
    );
    enqueue(&store, /*sequence*/ 1).await;
    let (_, mut replacement) = fixture(/*sequence*/ 2, u64::MAX);
    replacement.claims.message_id = message.claims.message_id;
    replacement.signature = SigningKey::from_bytes(&[37; 32])
        .sign(&replacement.claims.signing_bytes())
        .to_bytes()
        .into();
    assert!(matches!(
        store
            .enqueue_authbus_message(
                &issuer,
                &replacement,
                &replacement.claims.subject_id,
                replacement.claims.scope_digest,
                b"payload"
            )
            .await,
        Err(AuthBusOutboxError::Storage(
            EvidenceError::IdempotencyConflict { .. }
        ))
    ));
    enqueue(&store, /*sequence*/ 2).await;
}

#[tokio::test]
async fn two_handles_serialize_claim_and_every_new_fence_rejects_old_worker() {
    let temp = TempDir::new().unwrap();
    let sqlite = config(temp.path());
    let first = HeptaEvidenceStore::open(&sqlite).await.unwrap();
    let second = HeptaEvidenceStore::open(&sqlite).await.unwrap();
    let id = enqueue(&first, /*sequence*/ 1).await.delivery_id;
    let (left, right) = tokio::join!(
        claim(&first, id, /*lease_ms*/ 60_000),
        claim(&second, id, /*lease_ms*/ 60_000)
    );
    assert_eq!(usize::from(left.is_ok()) + usize::from(right.is_ok()), 1);
    let original = left.ok().or_else(|| right.ok()).unwrap().lease;
    let (issuer, _) = fixture(/*sequence*/ 1, u64::MAX);
    let renewed = second
        .renew_authbus_delivery(&issuer, &original, /*lease_ms*/ 60_000)
        .await
        .unwrap();
    for stale in [&original, &renewed] {
        if stale.fence == renewed.fence {
            second
                .retry_authbus_delivery(&issuer, &renewed, /*delay_ms*/ 0)
                .await
                .unwrap();
        }
        assert!(matches!(
            first
                .renew_authbus_delivery(&issuer, stale, /*lease_ms*/ 60_000)
                .await,
            Err(AuthBusOutboxError::StaleLease)
        ));
        assert!(matches!(
            first
                .retry_authbus_delivery(&issuer, stale, /*delay_ms*/ 0)
                .await,
            Err(AuthBusOutboxError::StaleLease)
        ));
        assert!(matches!(
            first
                .ack_authbus_delivery(&issuer, stale, Digest32::of_bytes(b"ack"))
                .await,
            Err(AuthBusOutboxError::StaleLease)
        ));
    }
    let recovered = claim(&first, id, /*lease_ms*/ 60_000).await.unwrap();
    assert!(recovered.lease.fence > renewed.fence);
    second
        .ack_authbus_delivery(&issuer, &recovered.lease, Digest32::of_bytes(b"ack"))
        .await
        .unwrap();
}

#[tokio::test]
async fn expiry_and_current_revocation_are_terminal_and_never_acknowledged() {
    let temp = TempDir::new().unwrap();
    let store = HeptaEvidenceStore::open(&config(temp.path()))
        .await
        .unwrap();
    let (mut issuer, message) = fixture(/*sequence*/ 1, u64::MAX);
    let id = enqueue(&store, /*sequence*/ 1).await.delivery_id;
    let delivery = claim(&store, id, /*lease_ms*/ 60_000).await.unwrap();
    issuer.revoked = true;
    assert!(
        store
            .ack_authbus_delivery(&issuer, &delivery.lease, Digest32::of_bytes(b"ack"))
            .await
            .is_err()
    );
    assert_eq!(
        store.authbus_delivery_status(id).await.unwrap().state,
        AuthBusDeliveryState::Quarantined
    );
    let next = enqueue(&store, /*sequence*/ 2).await.delivery_id;
    assert_eq!(store.quarantine_authbus_issuer(&issuer).await.unwrap(), 1);
    assert_eq!(
        store.authbus_delivery_status(next).await.unwrap().state,
        AuthBusDeliveryState::Quarantined
    );
    let (issuer, expiring) = fixture(/*sequence*/ 3, (now_millis().unwrap() + 1000) as u64);
    let id = store
        .enqueue_authbus_message(
            &issuer,
            &expiring,
            &message.claims.subject_id,
            message.claims.scope_digest,
            b"payload",
        )
        .await
        .unwrap()
        .delivery_id;
    let mut tx = store.pool.begin_with("BEGIN IMMEDIATE").await.unwrap();
    maintain(&mut tx, expiring.claims.expires_at_ms as i64)
        .await
        .unwrap();
    tx.commit().await.unwrap();
    assert_eq!(
        store.authbus_delivery_status(id).await.unwrap().state,
        AuthBusDeliveryState::Expired
    );
    assert!(claim(&store, id, /*lease_ms*/ 60_000).await.is_err());
}

#[tokio::test]
async fn expired_lease_cannot_renew_retry_or_ack_before_or_after_reclaim() {
    let temp = TempDir::new().unwrap();
    let store = HeptaEvidenceStore::open(&config(temp.path()))
        .await
        .unwrap();
    let (issuer, _) = fixture(/*sequence*/ 1, u64::MAX);
    let id = enqueue(&store, /*sequence*/ 1).await.delivery_id;
    let original = claim(&store, id, /*lease_ms*/ 1).await.unwrap();
    tokio::time::sleep(Duration::from_millis(3)).await;
    assert!(matches!(
        store
            .renew_authbus_delivery(&issuer, &original.lease, /*lease_ms*/ 60_000)
            .await,
        Err(AuthBusOutboxError::StaleLease)
    ));
    assert!(matches!(
        store
            .retry_authbus_delivery(&issuer, &original.lease, /*delay_ms*/ 0)
            .await,
        Err(AuthBusOutboxError::StaleLease)
    ));
    assert!(matches!(
        store
            .ack_authbus_delivery(&issuer, &original.lease, Digest32::of_bytes(b"ack"))
            .await,
        Err(AuthBusOutboxError::StaleLease)
    ));
    let recovered = claim(&store, id, /*lease_ms*/ 60_000).await.unwrap();
    assert_eq!(recovered.lease.fence, original.lease.fence + 1);
    assert!(matches!(
        store
            .ack_authbus_delivery(&issuer, &original.lease, Digest32::of_bytes(b"ack"))
            .await,
        Err(AuthBusOutboxError::StaleLease)
    ));
    store
        .ack_authbus_delivery(&issuer, &recovered.lease, Digest32::of_bytes(b"ack"))
        .await
        .unwrap();
}

#[tokio::test]
async fn delivery_attempt_budget_quarantines_without_resending_forever() {
    let temp = TempDir::new().unwrap();
    let store = HeptaEvidenceStore::open(&config(temp.path()))
        .await
        .unwrap();
    let (issuer, _) = fixture(/*sequence*/ 1, u64::MAX);
    let id = enqueue(&store, /*sequence*/ 1).await.delivery_id;
    for _ in 0..AUTHBUS_OUTBOX_MAX_ATTEMPTS {
        let delivery = claim(&store, id, /*lease_ms*/ 60_000).await.unwrap();
        store
            .retry_authbus_delivery(&issuer, &delivery.lease, /*delay_ms*/ 0)
            .await
            .unwrap();
    }
    let status = store.authbus_delivery_status(id).await.unwrap();
    assert_eq!(
        (status.state, status.attempts),
        (AuthBusDeliveryState::Quarantined, 16)
    );
    assert!(claim(&store, id, /*lease_ms*/ 60_000).await.is_err());
}

#[tokio::test]
async fn bounded_capacity_prunes_only_terminal_history_and_keeps_replay_consumed() {
    let temp = TempDir::new().unwrap();
    let store = HeptaEvidenceStore::open(&config(temp.path()))
        .await
        .unwrap();
    let id = enqueue(&store, /*sequence*/ 1).await.delivery_id;
    // Fill global capacity while respecting the independent per-issuer limit.
    // These SQL-only fixture rows cannot be delivered; actual signatures and
    // replay handling are covered by the signed enqueue/claim paths below.
    let synthetic_issuer_count =
        (AUTHBUS_OUTBOX_MAX_ROWS - 2) / AUTHBUS_OUTBOX_MAX_ACTIVE_PER_ISSUER + 1;
    assert_eq!(synthetic_issuer_count, 8);
    sqlx::query(
        "WITH RECURSIVE n(x) AS (
            SELECT 1 UNION ALL SELECT x + 1 FROM n WHERE x < ?
         )
         INSERT INTO authbus_outbox
         SELECT randomblob(32), 'issuer:synthetic:' || ((x - 1) / ?),
                key_epoch, 'fixture:' || x, subject_id, scope_digest,
                payload_digest, sequence, expires_at_ms, auth_version, signature, payload,
                state, fence, attempts, worker_id, lease_until_ms, available_at_ms,
                created_at_ms, updated_at_ms, terminal_at_ms, acknowledgement
         FROM authbus_outbox, n WHERE delivery_id = ?",
    )
    .bind(AUTHBUS_OUTBOX_MAX_ROWS - 1)
    .bind(AUTHBUS_OUTBOX_MAX_ACTIVE_PER_ISSUER)
    .bind(id.as_array().as_slice())
    .execute(&store.pool)
    .await
    .unwrap();
    let global_active: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM authbus_outbox WHERE state IN ('queued', 'leased')",
    )
    .fetch_one(&store.pool)
    .await
    .unwrap();
    assert_eq!(global_active, AUTHBUS_OUTBOX_MAX_ROWS);
    let per_issuer_peak: i64 = sqlx::query_scalar(
        "SELECT MAX(active) FROM (
            SELECT COUNT(*) AS active FROM authbus_outbox
            WHERE state IN ('queued', 'leased') GROUP BY issuer_id
        )",
    )
    .fetch_one(&store.pool)
    .await
    .unwrap();
    assert_eq!(per_issuer_peak, AUTHBUS_OUTBOX_MAX_ACTIVE_PER_ISSUER);
    let (issuer, message) = fixture(/*sequence*/ 2, u64::MAX);
    let issuer_active: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM authbus_outbox
         WHERE issuer_id = ? AND state IN ('queued', 'leased')",
    )
    .bind(issuer.issuer_id.as_str())
    .fetch_one(&store.pool)
    .await
    .unwrap();
    assert_eq!(issuer_active, 1);
    assert!(matches!(
        store
            .enqueue_authbus_message(
                &issuer,
                &message,
                &message.claims.subject_id,
                message.claims.scope_digest,
                b"payload"
            )
            .await,
        Err(AuthBusOutboxError::Capacity)
    ));
    assert!(
        sqlx::query("DELETE FROM authbus_outbox WHERE delivery_id = ?")
            .bind(id.as_array().as_slice())
            .execute(&store.pool)
            .await
            .is_err()
    );
    let delivery = claim(&store, id, /*lease_ms*/ 60_000).await.unwrap();
    store
        .ack_authbus_delivery(&issuer, &delivery.lease, Digest32::of_bytes(b"ack"))
        .await
        .unwrap();
    enqueue(&store, /*sequence*/ 2).await;
    assert!(matches!(
        store.authbus_delivery_status(id).await,
        Err(AuthBusOutboxError::NotFound)
    ));
    let (issuer, old) = fixture(/*sequence*/ 1, u64::MAX);
    assert!(matches!(
        store
            .enqueue_authbus_message(
                &issuer,
                &old,
                &old.claims.subject_id,
                old.claims.scope_digest,
                b"payload"
            )
            .await,
        Err(AuthBusOutboxError::Admission(
            AuthBusAdmissionError::Authentication(Error::Replay)
        ))
    ));
    // Retire the fixture epoch, release only terminal capacity, and still reject
    // the consumed old sequence after all terminal rows are old enough to prune.
    let revoked = IssuerRegistration {
        revoked: true,
        ..issuer
    };
    store.quarantine_authbus_issuer(&revoked).await.unwrap();
    let maintenance_time = now_millis().unwrap() + 86_400_001;
    let mut tx = store.pool.begin_with("BEGIN IMMEDIATE").await.unwrap();
    maintain(&mut tx, maintenance_time).await.unwrap();
    tx.commit().await.unwrap();
    let (total, active): (i64, i64) = sqlx::query_as(
        "SELECT COUNT(*), COUNT(CASE WHEN state IN ('queued', 'leased') THEN 1 END)
         FROM authbus_outbox",
    )
    .fetch_one(&store.pool)
    .await
    .unwrap();
    assert_eq!(total, AUTHBUS_OUTBOX_MAX_ROWS - 1);
    assert_eq!(active, total);

    // Retire synthetic issuers through the same original owner API, rather
    // than deleting active rows or weakening the per-issuer capacity guard.
    for index in 0..synthetic_issuer_count {
        let (registered, _) = fixture(/*sequence*/ 1, u64::MAX);
        let synthetic = IssuerRegistration {
            issuer_id: StableId::new(format!("issuer:synthetic:{index}")).unwrap(),
            revoked: true,
            ..registered
        };
        assert!(store.quarantine_authbus_issuer(&synthetic).await.unwrap() > 0);
    }
    let mut tx = store.pool.begin_with("BEGIN IMMEDIATE").await.unwrap();
    maintain(&mut tx, now_millis().unwrap() + 86_400_001)
        .await
        .unwrap();
    tx.commit().await.unwrap();
    let (issuer, old) = fixture(/*sequence*/ 1, u64::MAX);
    assert!(matches!(
        store
            .enqueue_authbus_message(
                &issuer,
                &old,
                &old.claims.subject_id,
                old.claims.scope_digest,
                b"payload"
            )
            .await,
        Err(AuthBusOutboxError::Admission(
            AuthBusAdmissionError::Authentication(Error::Replay)
        ))
    ));
    enqueue(&store, /*sequence*/ 3).await;
}

#[tokio::test]
#[ignore = "subprocess crash fixture"]
async fn crash_delivery_child() {
    let home = std::path::PathBuf::from(std::env::var_os("HEPTA_AUTHBUS_CRASH_HOME").unwrap());
    let store = HeptaEvidenceStore::open(&config(&home)).await.unwrap();
    let id = enqueue(&store, /*sequence*/ 1).await.delivery_id;
    let delivery = claim(&store, id, /*lease_ms*/ 1).await.unwrap();
    std::fs::write(
        home.join("delivered-id"),
        delivery.lease.delivery_id().to_string(),
    )
    .unwrap();
    std::process::exit(73); // No pool close or transaction/session destructor.
}

#[tokio::test]
async fn actual_process_crash_after_send_before_ack_redelivers_same_id() {
    let temp = TempDir::new().unwrap();
    let status = std::process::Command::new(std::env::current_exe().unwrap())
        .args([
            "--exact",
            "authbus_outbox_tests::crash_delivery_child",
            "--ignored",
            "--nocapture",
        ])
        .env("HEPTA_AUTHBUS_CRASH_HOME", temp.path())
        .status()
        .unwrap();
    assert_eq!(status.code(), Some(73));
    tokio::time::sleep(Duration::from_millis(3)).await;
    let id: Digest32 = std::fs::read_to_string(temp.path().join("delivered-id"))
        .unwrap()
        .parse()
        .unwrap();
    let store = HeptaEvidenceStore::open(&config(temp.path()))
        .await
        .unwrap();
    let delivery = claim(&store, id, /*lease_ms*/ 60_000).await.unwrap();
    assert_eq!(delivery.lease.delivery_id(), id);
    assert_eq!(delivery.lease.fence, 2);
    assert_eq!(store.authbus_delivery_status(id).await.unwrap().attempts, 2);
    let (issuer, _) = fixture(/*sequence*/ 1, u64::MAX);
    store
        .ack_authbus_delivery(
            &issuer,
            &delivery.lease,
            Digest32::of_bytes(b"deduplicated receipt"),
        )
        .await
        .unwrap();
}

#[tokio::test]
async fn missing_outbox_guard_is_rejected_on_reopen() {
    let temp = TempDir::new().unwrap();
    let sqlite = config(temp.path());
    let store = HeptaEvidenceStore::open(&sqlite).await.unwrap();
    sqlx::query("DROP TRIGGER authbus_outbox_active_no_delete")
        .execute(&store.pool)
        .await
        .unwrap();
    store.pool.close().await;
    assert!(matches!(
        HeptaEvidenceStore::open(&sqlite).await,
        Err(EvidenceError::Corrupt(_))
    ));
}

#[tokio::test]
async fn one_issuer_cannot_exhaust_the_global_active_outbox_across_epochs() {
    let temp = TempDir::new().unwrap();
    let store = HeptaEvidenceStore::open(&config(temp.path()))
        .await
        .unwrap();
    let first = enqueue(&store, /*sequence*/ 1).await;
    sqlx::query(
        "WITH RECURSIVE n(x) AS (
            SELECT 1 UNION ALL SELECT x + 1 FROM n WHERE x < ?
         )
         INSERT INTO authbus_outbox
         SELECT randomblob(32), issuer_id,
                randomblob(8),
                'issuer-cap:' || x, subject_id, scope_digest, payload_digest,
                sequence, expires_at_ms, auth_version, signature, payload, state, fence, attempts,
                worker_id, lease_until_ms, available_at_ms, created_at_ms,
                updated_at_ms, terminal_at_ms, acknowledgement
         FROM authbus_outbox, n
         WHERE delivery_id = ?",
    )
    .bind(AUTHBUS_OUTBOX_MAX_ACTIVE_PER_ISSUER - 1)
    .bind(first.delivery_id.as_array().as_slice())
    .execute(&store.pool)
    .await
    .unwrap();

    let active: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM authbus_outbox
         WHERE issuer_id = 'issuer:queue' AND state IN ('queued', 'leased')",
    )
    .fetch_one(&store.pool)
    .await
    .unwrap();
    assert_eq!(active, AUTHBUS_OUTBOX_MAX_ACTIVE_PER_ISSUER);

    let (issuer, message) = fixture(/*sequence*/ 2, u64::MAX);
    assert!(matches!(
        store
            .enqueue_authbus_message(
                &issuer,
                &message,
                &message.claims.subject_id,
                message.claims.scope_digest,
                b"payload",
            )
            .await,
        Err(AuthBusOutboxError::Capacity)
    ));
}

#[tokio::test]
async fn retained_lookup_preserves_queued_and_leased_rows_without_owner_mutations() {
    let temp = TempDir::new().unwrap();
    let store = HeptaEvidenceStore::open(&config(temp.path()))
        .await
        .unwrap();
    let queued = enqueue(&store, 1).await;
    let observed = store
        .retained_authbus_delivery(queued.delivery_id)
        .await
        .unwrap();
    assert_eq!(observed.status, queued);
    assert_eq!(observed.status.attempts, 0);
    let delivery = claim(&store, queued.delivery_id, 60_000).await.unwrap();
    let leased = store
        .authbus_delivery_status(queued.delivery_id)
        .await
        .unwrap();
    assert_eq!(leased.state, AuthBusDeliveryState::Leased);
    assert_eq!(leased.attempts, 1);
    let row_before: (i64, i64, Option<i64>, Option<String>) = sqlx::query_as(
        "SELECT created_at_ms, updated_at_ms, terminal_at_ms, worker_id FROM authbus_outbox WHERE delivery_id = ?"
    ).bind(queued.delivery_id.as_array().as_slice()).fetch_one(&store.pool).await.unwrap();
    for _ in 0..2 {
        let retained = store
            .retained_authbus_delivery(queued.delivery_id)
            .await
            .unwrap();
        assert_eq!(retained.status, leased);
        assert_eq!(retained.message.claims, delivery.message.claims);
        assert_eq!(retained.message.signature, delivery.message.signature);
        assert_eq!(retained.payload, delivery.payload);
        assert_eq!(
            store
                .authbus_delivery_status(queued.delivery_id)
                .await
                .unwrap(),
            leased
        );
    }
    let row_after: (i64, i64, Option<i64>, Option<String>) = sqlx::query_as(
        "SELECT created_at_ms, updated_at_ms, terminal_at_ms, worker_id FROM authbus_outbox WHERE delivery_id = ?"
    ).bind(queued.delivery_id.as_array().as_slice()).fetch_one(&store.pool).await.unwrap();
    assert_eq!(row_after, row_before);
    let (issuer, _) = fixture(1, u64::MAX);
    let acknowledgement = Digest32::of_bytes(b"same original worker receipt");
    store
        .ack_authbus_delivery(&issuer, &delivery.lease, acknowledgement)
        .await
        .unwrap();
    let terminal = store
        .retained_authbus_delivery(queued.delivery_id)
        .await
        .unwrap();
    assert_eq!(terminal.status.state, AuthBusDeliveryState::Acked);
    assert_eq!(terminal.status.acknowledgement, Some(acknowledgement));
}

#[tokio::test]
async fn retained_lookup_rejects_missing_or_corrupt_original_data_without_repair() {
    for corrupt_payload in [false, true] {
        let temp = TempDir::new().unwrap();
        let store = HeptaEvidenceStore::open(&config(temp.path()))
            .await
            .unwrap();
        assert!(matches!(
            store
                .retained_authbus_delivery(Digest32::of_bytes(b"absent"))
                .await,
            Err(AuthBusOutboxError::NotFound)
        ));
        let queued = enqueue(&store, 1).await;
        let immutable = sqlx::query(
            "UPDATE authbus_outbox SET payload = ?, fence = fence + 1 WHERE delivery_id = ?",
        )
        .bind(b"changed".as_slice())
        .bind(queued.delivery_id.as_array().as_slice())
        .execute(&store.pool)
        .await
        .unwrap_err();
        assert!(
            immutable
                .to_string()
                .contains("AuthBus message content is immutable")
        );
        assert_eq!(
            store
                .retained_authbus_delivery(queued.delivery_id)
                .await
                .unwrap()
                .payload,
            b"payload"
        );
        // An isolated storage-corruption fixture, never an admitted message.
        // Keep all production triggers; malformed original rows must be refused.
        let corrupt_id = Digest32::of_bytes(b"isolated-corrupt-row");
        let payload = if corrupt_payload {
            b"changed".as_slice()
        } else {
            b"payload".as_slice()
        };
        sqlx::query(
            "INSERT INTO authbus_outbox
             (delivery_id, issuer_id, key_epoch, message_id, subject_id, scope_digest,
              payload_digest, sequence, expires_at_ms, auth_version, signature, payload, state, fence,
              attempts, available_at_ms, created_at_ms, updated_at_ms)
             SELECT ?, issuer_id, key_epoch, ?, subject_id, scope_digest,
                    payload_digest, sequence, expires_at_ms, auth_version, signature, ?, 'queued', 0,
                    0, available_at_ms, created_at_ms, updated_at_ms
             FROM authbus_outbox WHERE delivery_id = ?",
        )
        .bind(corrupt_id.as_array().as_slice())
        .bind("message:different")
        .bind(payload)
        .bind(queued.delivery_id.as_array().as_slice())
        .execute(&store.pool)
        .await
        .unwrap();
        let bytes_before: (String, Vec<u8>) =
            sqlx::query_as("SELECT message_id, payload FROM authbus_outbox WHERE delivery_id = ?")
                .bind(corrupt_id.as_array().as_slice())
                .fetch_one(&store.pool)
                .await
                .unwrap();
        assert!(matches!(
            store.retained_authbus_delivery(corrupt_id).await,
            Err(AuthBusOutboxError::Storage(EvidenceError::Corrupt(_)))
        ));
        let bytes_after: (String, Vec<u8>) =
            sqlx::query_as("SELECT message_id, payload FROM authbus_outbox WHERE delivery_id = ?")
                .bind(corrupt_id.as_array().as_slice())
                .fetch_one(&store.pool)
                .await
                .unwrap();
        assert_eq!(bytes_after, bytes_before);
    }
}

#[path = "authbus_profile_upgrade_tests.rs"]
mod profile_upgrade_tests;

#[path = "authbus_diagnostics_tests.rs"]
mod diagnostics_tests;

#[cfg(unix)]
#[path = "authbus_outbox_sealed_tests.rs"]
mod sealed_issuer_tests;
