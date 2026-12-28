use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use tempfile::TempDir;

use super::*;
use crate::PolicyEffect;
use crate::PolicySpec;
use crate::QuotaSpec;
use crate::ReservationRequest;
use crate::TrustedTimeSample;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("valid id")
}

fn sample(revision: u64, wall_time_ms: u64) -> TrustedTimeSample {
    TrustedTimeSample::new(
        wall_time_ms,
        revision,
        Digest32::of_bytes(format!("recovery-time:{revision}:{wall_time_ms}").as_bytes()),
    )
    .expect("valid time")
}

fn policy(scope: Digest32) -> PolicySpec {
    PolicySpec {
        policy_id: id("policy:recovery"),
        principal: id("principal:recovery"),
        action: id("action:recovery"),
        scope_digest: scope,
        effect: PolicyEffect::Allow,
        not_before_ms: 1_000,
        expires_at_ms: 20_000,
    }
}

#[tokio::test]
async fn advanced_external_checkpoint_rejects_real_old_database_restore() {
    let root = TempDir::new().unwrap();
    let path = root.path().join("authbus.sqlite");
    let backup = root.path().join("authbus-old.sqlite");

    let store = AuthBusAuthorityStore::open(&path).await.unwrap();
    let first = AuthorityCheckpoint {
        generation: 1,
        digest: store.authority_frontier_digest().await.unwrap(),
    };
    store.initialize_authority_checkpoint(first).await.unwrap();
    sqlx::query("PRAGMA wal_checkpoint(TRUNCATE)")
        .execute(&store.pool)
        .await
        .unwrap();
    store.pool.close().await;
    std::fs::copy(&path, &backup).unwrap();

    let store = AuthBusAuthorityStore::open(&path).await.unwrap();
    store
        .create_policy(
            policy(Digest32::of_bytes(b"restore-scope")),
            sample(/*revision*/ 1, /*wall_time_ms*/ 2_000),
        )
        .await
        .unwrap();
    let next = store
        .reconcile_authority_checkpoint(first)
        .await
        .unwrap()
        .expect("mutation must require successor checkpoint");
    assert_eq!(next.generation, 2);
    store
        .advance_authority_checkpoint(first.generation, next)
        .await
        .unwrap();
    sqlx::query("PRAGMA wal_checkpoint(TRUNCATE)")
        .execute(&store.pool)
        .await
        .unwrap();
    store.pool.close().await;

    let _ = std::fs::remove_file(root.path().join("authbus.sqlite-wal"));
    let _ = std::fs::remove_file(root.path().join("authbus.sqlite-shm"));
    std::fs::copy(&backup, &path).unwrap();

    let restored = AuthBusAuthorityStore::open(&path).await.unwrap();
    assert!(matches!(
        restored.reconcile_authority_checkpoint(next).await,
        Err(AuthBusAuthorityError::RollbackDetected)
    ));
}

#[tokio::test]
async fn restart_fences_new_reservations_until_dispatch_attempts_become_indeterminate() {
    let root = TempDir::new().unwrap();
    let path = root.path().join("authbus.sqlite");
    let scope = Digest32::of_bytes(b"recovery-scope");

    let store = AuthBusAuthorityStore::open(&path).await.unwrap();
    let initial_checkpoint = AuthorityCheckpoint {
        generation: 1,
        digest: store.authority_frontier_digest().await.unwrap(),
    };
    store
        .initialize_authority_checkpoint(initial_checkpoint)
        .await
        .unwrap();
    let created = store
        .create_policy(
            policy(scope),
            sample(/*revision*/ 1, /*wall_time_ms*/ 2_000),
        )
        .await
        .unwrap();
    let decision = store
        .authorize(
            &created.principal,
            &created.action,
            scope,
            created.revision,
            sample(/*revision*/ 2, /*wall_time_ms*/ 2_100),
        )
        .await
        .unwrap();
    let quota = store
        .create_quota(
            QuotaSpec {
                quota_key: id("quota:recovery"),
                principal: created.principal.clone(),
                scope_digest: scope,
                unit: id("unit:request"),
                period_id: id("period:recovery"),
                limit: 2,
            },
            sample(/*revision*/ 3, /*wall_time_ms*/ 2_200),
        )
        .await
        .unwrap();
    let first = store
        .reserve(
            &decision,
            ReservationRequest {
                quota_key: quota.quota_key.clone(),
                operation_id: id("operation:first"),
                amount: 1,
                effect_digest: Digest32::of_bytes(b"effect:first"),
                expected_quota_revision: quota.revision,
                expires_at_ms: 10_000,
            },
            sample(/*revision*/ 4, /*wall_time_ms*/ 2_300),
        )
        .await
        .unwrap();
    let dispatched = store
        .mark_dispatch_attempted(
            &first.reservation_id,
            first.revision,
            first.effect_digest,
            sample(/*revision*/ 5, /*wall_time_ms*/ 2_400),
        )
        .await
        .unwrap();
    let before_expiry = store
        .operational_snapshot(/*expiry_cutoff_ms*/ 9_999)
        .await
        .unwrap();
    assert_eq!(before_expiry.checkpoint, initial_checkpoint);
    assert!(before_expiry.checkpoint_dirty);
    assert_ne!(before_expiry.frontier_digest, initial_checkpoint.digest);
    assert_eq!(before_expiry.active_reservations, 1);
    assert_eq!(before_expiry.expired_active_reservations, 0);
    assert_eq!(before_expiry.oldest_expired_at_ms, None);
    let at_expiry = store
        .operational_snapshot(/*expiry_cutoff_ms*/ 10_000)
        .await
        .unwrap();
    assert_eq!(at_expiry.expired_active_reservations, 1);
    assert_eq!(at_expiry.oldest_expired_at_ms, Some(10_000));
    drop(store);

    let reopened = AuthBusAuthorityStore::open(&path).await.unwrap();
    assert!(reopened.recovery_required().await.unwrap());
    assert!(
        reopened
            .operational_snapshot(/*expiry_cutoff_ms*/ 10_000)
            .await
            .unwrap()
            .recovery_required
    );
    assert!(matches!(
        reopened
            .reserve(
                &decision,
                ReservationRequest {
                    quota_key: quota.quota_key.clone(),
                    operation_id: id("operation:blocked"),
                    amount: 1,
                    effect_digest: Digest32::of_bytes(b"effect:blocked"),
                    expected_quota_revision: 2,
                    expires_at_ms: 10_000,
                },
                sample(/*revision*/ 6, /*wall_time_ms*/ 2_500),
            )
            .await,
        Err(AuthBusAuthorityError::RecoveryRequired)
    ));
    assert!(
        reopened
            .reconcile_after_restart(/*limit*/ 256)
            .await
            .unwrap()
    );
    assert!(!reopened.recovery_required().await.unwrap());
    let recovered_snapshot = reopened
        .operational_snapshot(/*expiry_cutoff_ms*/ 10_000)
        .await
        .unwrap();
    assert_eq!(recovered_snapshot.checkpoint, initial_checkpoint);
    assert_eq!(recovered_snapshot.active_reservations, 1);
    assert_eq!(recovered_snapshot.indeterminate_reservations, 1);
    assert_eq!(recovered_snapshot.expired_active_reservations, 0);
    assert_eq!(recovered_snapshot.oldest_expired_at_ms, None);
    let recovered = reopened
        .reservation(&dispatched.reservation_id)
        .await
        .unwrap();
    assert_eq!(recovered.state, ReservationState::Indeterminate);
    let held = reopened.quota_snapshot(&quota.quota_key).await.unwrap();
    assert_eq!((held.available, held.reserved, held.consumed), (1, 1, 0));
}

#[tokio::test]
async fn unchanged_checkpoint_cannot_hide_a_drifted_clean_authority_frontier() {
    let root = TempDir::new().unwrap();
    let store = AuthBusAuthorityStore::open(&root.path().join("authority.sqlite"))
        .await
        .unwrap();
    store
        .create_policy(policy(Digest32::of_bytes(b"scope")), sample(1, 2_000))
        .await
        .unwrap();
    let checkpoint = AuthorityCheckpoint {
        generation: 1,
        digest: store.authority_frontier_digest().await.unwrap(),
    };
    store
        .initialize_authority_checkpoint(checkpoint)
        .await
        .unwrap();
    sqlx::query("UPDATE authbus_policy SET effect = 'deny'")
        .execute(&store.pool)
        .await
        .unwrap();
    sqlx::query("UPDATE authbus_authority_checkpoint_dirty SET dirty = 0")
        .execute(&store.pool)
        .await
        .unwrap();
    assert!(matches!(
        store.reconcile_authority_checkpoint(checkpoint).await,
        Err(AuthBusAuthorityError::RollbackDetected)
    ));
}
