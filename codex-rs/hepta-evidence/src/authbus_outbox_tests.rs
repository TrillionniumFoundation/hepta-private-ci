use std::time::Duration;

use codex_hepta_authbus::Error;
use codex_hepta_authbus::SignedMessage;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use codex_state::SqliteConfig;
use codex_utils_absolute_path::AbsolutePathBuf;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;

use crate::authbus_outbox::maintain;
use crate::authbus_test_support::TestAuthority;
use crate::store::now_millis;
use crate::*;

fn fixture(authority: &TestAuthority, sequence: u64, expiry: u64) -> SignedMessage {
    authority.message(
        format!("message:{sequence}"),
        StableId::new("subject:queue").unwrap(),
        Digest32::of_bytes(b"route"),
        Digest32::of_bytes(b"payload"),
        sequence,
        expiry,
    )
}

fn config(path: &std::path::Path) -> SqliteConfig {
    SqliteConfig::new_for_testing(AbsolutePathBuf::try_from(path.to_path_buf()).unwrap())
}

async fn enqueue(
    store: &HeptaEvidenceStore,
    authority: &TestAuthority,
    sequence: u64,
) -> AuthBusDeliveryStatus {
    let message = fixture(authority, sequence, u64::MAX);
    store
        .enqueue_authbus_message(
            &authority.host,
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
    authority: &TestAuthority,
    id: Digest32,
    lease_ms: i64,
) -> Result<AuthBusDelivery, AuthBusOutboxError> {
    let message = fixture(authority, 1, u64::MAX);
    let worker = StableId::new("worker:queue").unwrap();
    store
        .claim_authbus_delivery(
            &authority.host,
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
    let temp = crate::authbus_test_support::private_tempdir().unwrap();
    let authority = TestAuthority::open(temp.path(), "issuer:queue", 1, 37).await;
    let sqlite = config(temp.path());
    let first = HeptaEvidenceStore::open(&sqlite).await.unwrap();
    let status = enqueue(&first, &authority, u64::MAX).await;
    first.pool.close().await;
    let second = HeptaEvidenceStore::open(&sqlite).await.unwrap();
    assert_eq!(enqueue(&second, &authority, u64::MAX).await, status);
    let message = fixture(&authority, u64::MAX, u64::MAX);
    assert_eq!(
        second
            .pending_authbus_deliveries(&message.claims.subject_id, message.claims.scope_digest, 10)
            .await
            .unwrap(),
        vec![status.clone()]
    );
    let delivery = claim(&second, &authority, status.delivery_id, 60_000)
        .await
        .unwrap();
    assert_eq!(delivery.message.claims, message.claims);
    assert_eq!(delivery.payload, b"payload");
    let ack = Digest32::of_bytes(b"consumer receipt");
    second
        .ack_authbus_delivery(&authority.host, &delivery.lease, ack)
        .await
        .unwrap();
    assert!(matches!(
        second
            .ack_authbus_delivery(&authority.host, &delivery.lease, ack)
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
        claim(&reopened, &authority, status.delivery_id, 60_000).await,
        Err(AuthBusOutboxError::Unavailable)
    ));
}

#[tokio::test]
async fn failed_insert_rolls_back_replay_and_direct_admission_cannot_be_upgraded() {
    let temp = crate::authbus_test_support::private_tempdir().unwrap();
    let authority = TestAuthority::open(temp.path(), "issuer:queue", 1, 37).await;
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
    let message = fixture(&authority, 1, u64::MAX);
    assert!(
        store
            .enqueue_authbus_message(
                &authority.host,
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
    enqueue(&store, &authority, 1).await;
    let message = fixture(&authority, 2, u64::MAX);
    store
        .admit_authbus_message(
            &authority.host,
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
                &authority.host,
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
    let temp = crate::authbus_test_support::private_tempdir().unwrap();
    let authority = TestAuthority::open(temp.path(), "issuer:queue", 1, 37).await;
    let store = HeptaEvidenceStore::open(&config(temp.path()))
        .await
        .unwrap();
    let message = fixture(&authority, 1, u64::MAX);
    for payload in [b"different".as_slice(), &[0; 16_385]] {
        assert!(
            store
                .enqueue_authbus_message(
                    &authority.host,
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
                &authority.host,
                &message,
                &other_subject,
                message.claims.scope_digest,
                b"payload"
            )
            .await
            .is_err()
    );
    enqueue(&store, &authority, 1).await;
    let mut replacement = fixture(&authority, 2, u64::MAX);
    replacement.claims.message_id = message.claims.message_id;
    replacement.signature = SigningKey::from_bytes(&[37; 32])
        .sign(&replacement.claims.signing_bytes())
        .to_bytes();
    assert!(matches!(
        store
            .enqueue_authbus_message(
                &authority.host,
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
    enqueue(&store, &authority, 2).await;
}

#[tokio::test]
async fn two_handles_serialize_claim_and_every_new_fence_rejects_old_worker() {
    let temp = crate::authbus_test_support::private_tempdir().unwrap();
    let authority = TestAuthority::open(temp.path(), "issuer:queue", 1, 37).await;
    let sqlite = config(temp.path());
    let first = HeptaEvidenceStore::open(&sqlite).await.unwrap();
    let second = HeptaEvidenceStore::open(&sqlite).await.unwrap();
    let id = enqueue(&first, &authority, 1).await.delivery_id;
    let (left, right) = tokio::join!(
        claim(&first, &authority, id, 60_000),
        claim(&second, &authority, id, 60_000)
    );
    assert_eq!(usize::from(left.is_ok()) + usize::from(right.is_ok()), 1);
    let original = left.ok().or_else(|| right.ok()).unwrap().lease;
    let renewed = second
        .renew_authbus_delivery(&authority.host, &original, 60_000)
        .await
        .unwrap();
    for stale in [&original, &renewed] {
        if stale.fence == renewed.fence {
            second
                .retry_authbus_delivery(&authority.host, &renewed, 0)
                .await
                .unwrap();
        }
        assert!(matches!(
            first
                .renew_authbus_delivery(&authority.host, stale, 60_000)
                .await,
            Err(AuthBusOutboxError::StaleLease)
        ));
        assert!(matches!(
            first
                .retry_authbus_delivery(&authority.host, stale, 0)
                .await,
            Err(AuthBusOutboxError::StaleLease)
        ));
        assert!(matches!(
            first
                .ack_authbus_delivery(&authority.host, stale, Digest32::of_bytes(b"ack"))
                .await,
            Err(AuthBusOutboxError::StaleLease)
        ));
    }
    let recovered = claim(&first, &authority, id, 60_000).await.unwrap();
    assert!(recovered.lease.fence > renewed.fence);
    second
        .ack_authbus_delivery(
            &authority.host,
            &recovered.lease,
            Digest32::of_bytes(b"ack"),
        )
        .await
        .unwrap();
}

#[tokio::test]
async fn expiry_and_current_revocation_are_terminal_and_never_acknowledged() {
    let temp = crate::authbus_test_support::private_tempdir().unwrap();
    let authority = TestAuthority::open(temp.path(), "issuer:queue", 1, 37).await;
    let store = HeptaEvidenceStore::open(&config(temp.path()))
        .await
        .unwrap();
    let message = fixture(&authority, 1, u64::MAX);
    let id = enqueue(&store, &authority, 1).await.delivery_id;
    let next = enqueue(&store, &authority, 2).await.delivery_id;
    let delivery = claim(&store, &authority, id, 60_000).await.unwrap();
    authority.revoke().await;
    assert!(
        store
            .ack_authbus_delivery(&authority.host, &delivery.lease, Digest32::of_bytes(b"ack"))
            .await
            .is_err()
    );
    assert_eq!(
        store.authbus_delivery_status(id).await.unwrap().state,
        AuthBusDeliveryState::Quarantined
    );
    assert_eq!(
        store
            .quarantine_authbus_issuer(&authority.handle().await)
            .await
            .unwrap(),
        1
    );
    assert_eq!(
        store.authbus_delivery_status(next).await.unwrap().state,
        AuthBusDeliveryState::Quarantined
    );
    // Expiry uses another legitimately enrolled issuer; revocation is permanent.
    let expiring_authority = authority.enroll("issuer:queue-expiring", 1, 37).await;
    let expiring = fixture(
        &expiring_authority,
        3,
        (now_millis().unwrap() + 1000) as u64,
    );
    let id = store
        .enqueue_authbus_message(
            &authority.host,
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
    assert!(claim(&store, &authority, id, 60_000).await.is_err());
}

#[tokio::test]
async fn expired_lease_cannot_renew_retry_or_ack_before_or_after_reclaim() {
    let temp = crate::authbus_test_support::private_tempdir().unwrap();
    let authority = TestAuthority::open(temp.path(), "issuer:queue", 1, 37).await;
    let store = HeptaEvidenceStore::open(&config(temp.path()))
        .await
        .unwrap();
    let id = enqueue(&store, &authority, 1).await.delivery_id;
    let original = claim(&store, &authority, id, 1).await.unwrap();
    tokio::time::sleep(Duration::from_millis(3)).await;
    assert!(matches!(
        store
            .renew_authbus_delivery(&authority.host, &original.lease, 60_000)
            .await,
        Err(AuthBusOutboxError::StaleLease)
    ));
    assert!(matches!(
        store
            .retry_authbus_delivery(&authority.host, &original.lease, 0)
            .await,
        Err(AuthBusOutboxError::StaleLease)
    ));
    assert!(matches!(
        store
            .ack_authbus_delivery(&authority.host, &original.lease, Digest32::of_bytes(b"ack"))
            .await,
        Err(AuthBusOutboxError::StaleLease)
    ));
    let recovered = claim(&store, &authority, id, 60_000).await.unwrap();
    assert_eq!(recovered.lease.fence, original.lease.fence + 1);
    assert!(matches!(
        store
            .ack_authbus_delivery(&authority.host, &original.lease, Digest32::of_bytes(b"ack"))
            .await,
        Err(AuthBusOutboxError::StaleLease)
    ));
    store
        .ack_authbus_delivery(
            &authority.host,
            &recovered.lease,
            Digest32::of_bytes(b"ack"),
        )
        .await
        .unwrap();
}

#[tokio::test]
async fn delivery_attempt_budget_quarantines_without_resending_forever() {
    let temp = crate::authbus_test_support::private_tempdir().unwrap();
    let authority = TestAuthority::open(temp.path(), "issuer:queue", 1, 37).await;
    let store = HeptaEvidenceStore::open(&config(temp.path()))
        .await
        .unwrap();
    let id = enqueue(&store, &authority, 1).await.delivery_id;
    for _ in 0..AUTHBUS_OUTBOX_MAX_ATTEMPTS {
        let delivery = claim(&store, &authority, id, 60_000).await.unwrap();
        store
            .retry_authbus_delivery(&authority.host, &delivery.lease, 0)
            .await
            .unwrap();
    }
    let status = store.authbus_delivery_status(id).await.unwrap();
    assert_eq!(
        (status.state, status.attempts),
        (AuthBusDeliveryState::Quarantined, 16)
    );
    assert!(claim(&store, &authority, id, 60_000).await.is_err());
}

#[tokio::test]
async fn bounded_capacity_prunes_only_terminal_history_and_keeps_replay_consumed() {
    let temp = crate::authbus_test_support::private_tempdir().unwrap();
    let authority = TestAuthority::open(temp.path(), "issuer:queue", 1, 37).await;
    let store = HeptaEvidenceStore::open(&config(temp.path()))
        .await
        .unwrap();
    let id = enqueue(&store, &authority, 1).await.delivery_id;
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
                payload_digest, sequence, expires_at_ms, signature, payload,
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
    let message = fixture(&authority, 2, u64::MAX);
    let issuer_active: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM authbus_outbox
         WHERE issuer_id = ? AND state IN ('queued', 'leased')",
    )
    .bind(authority.issuer_id.as_str())
    .fetch_one(&store.pool)
    .await
    .unwrap();
    assert_eq!(issuer_active, 1);
    assert!(matches!(
        store
            .enqueue_authbus_message(
                &authority.host,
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
    let delivery = claim(&store, &authority, id, 60_000).await.unwrap();
    store
        .ack_authbus_delivery(&authority.host, &delivery.lease, Digest32::of_bytes(b"ack"))
        .await
        .unwrap();
    enqueue(&store, &authority, 2).await;
    assert!(matches!(
        store.authbus_delivery_status(id).await,
        Err(AuthBusOutboxError::NotFound)
    ));
    let old = fixture(&authority, 1, u64::MAX);
    assert!(matches!(
        store
            .enqueue_authbus_message(
                &authority.host,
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
    authority.revoke().await;
    store
        .quarantine_authbus_issuer(&authority.handle().await)
        .await
        .unwrap();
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
        let synthetic = authority
            .enroll(&format!("issuer:synthetic:{index}"), 1, 37)
            .await;
        synthetic.revoke().await;
        assert!(
            store
                .quarantine_authbus_issuer(&synthetic.handle().await)
                .await
                .unwrap()
                > 0
        );
    }
    let mut tx = store.pool.begin_with("BEGIN IMMEDIATE").await.unwrap();
    maintain(&mut tx, now_millis().unwrap() + 86_400_001)
        .await
        .unwrap();
    tx.commit().await.unwrap();
    // Even a separate registry that still trusts the original key cannot
    // resurrect an already-consumed sequence after terminal history is pruned.
    let stale_root = crate::authbus_test_support::private_tempdir().unwrap();
    let authority = TestAuthority::open(stale_root.path(), "issuer:queue", 1, 37).await;
    let old = fixture(&authority, 1, u64::MAX);
    assert!(matches!(
        store
            .enqueue_authbus_message(
                &authority.host,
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
    enqueue(&store, &authority, 3).await;
}

#[tokio::test]
#[ignore = "subprocess crash fixture"]
async fn crash_delivery_child() {
    let home = std::path::PathBuf::from(std::env::var_os("HEPTA_AUTHBUS_CRASH_HOME").unwrap());
    let authority = TestAuthority::open(&home, "issuer:queue", 1, 37).await;
    let store = HeptaEvidenceStore::open(&config(&home)).await.unwrap();
    let id = enqueue(&store, &authority, 1).await.delivery_id;
    let delivery = claim(&store, &authority, id, 1).await.unwrap();
    std::fs::write(
        home.join("delivered-id"),
        delivery.lease.delivery_id().to_string(),
    )
    .unwrap();
    std::process::exit(73); // No pool close or transaction/session destructor.
}

#[tokio::test]
async fn actual_process_crash_after_send_before_ack_redelivers_same_id() {
    let temp = crate::authbus_test_support::private_tempdir().unwrap();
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
    let authority = TestAuthority::open(temp.path(), "issuer:queue", 1, 37).await;
    tokio::time::sleep(Duration::from_millis(3)).await;
    let id: Digest32 = std::fs::read_to_string(temp.path().join("delivered-id"))
        .unwrap()
        .parse()
        .unwrap();
    let store = HeptaEvidenceStore::open(&config(temp.path()))
        .await
        .unwrap();
    let delivery = claim(&store, &authority, id, 60_000).await.unwrap();
    assert_eq!(delivery.lease.delivery_id(), id);
    assert_eq!(delivery.lease.fence, 2);
    assert_eq!(store.authbus_delivery_status(id).await.unwrap().attempts, 2);
    store
        .ack_authbus_delivery(
            &authority.host,
            &delivery.lease,
            Digest32::of_bytes(b"deduplicated receipt"),
        )
        .await
        .unwrap();
}

#[tokio::test]
async fn missing_outbox_guard_is_rejected_on_reopen() {
    let temp = crate::authbus_test_support::private_tempdir().unwrap();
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
    let temp = crate::authbus_test_support::private_tempdir().unwrap();
    let authority = TestAuthority::open(temp.path(), "issuer:queue", 1, 37).await;
    let store = HeptaEvidenceStore::open(&config(temp.path()))
        .await
        .unwrap();
    let first = enqueue(&store, &authority, 1).await;
    sqlx::query(
        "WITH RECURSIVE n(x) AS (
            SELECT 1 UNION ALL SELECT x + 1 FROM n WHERE x < ?
         )
         INSERT INTO authbus_outbox
         SELECT randomblob(32), issuer_id,
                randomblob(8),
                'issuer-cap:' || x, subject_id, scope_digest, payload_digest,
                sequence, expires_at_ms, signature, payload, state, fence, attempts,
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

    let message = fixture(&authority, 2, u64::MAX);
    assert!(matches!(
        store
            .enqueue_authbus_message(
                &authority.host,
                &message,
                &message.claims.subject_id,
                message.claims.scope_digest,
                b"payload",
            )
            .await,
        Err(AuthBusOutboxError::Capacity)
    ));
}
