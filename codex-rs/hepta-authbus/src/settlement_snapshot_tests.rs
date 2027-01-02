use super::*;
use crate::OperationSettlementSnapshot;
use crate::settlement_snapshot::read_snapshot;
use codex_hepta_types::AuthorityPosture;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn operation_snapshot_derives_each_unit_and_preserves_missing_without_writes() {
    let (_root, store, decision, first) = configured().await;
    let second_quota = store
        .create_quota(
            QuotaSpec {
                quota_key: id("quota:compute"),
                principal: first.principal.clone(),
                scope_digest: decision.scope_digest(),
                unit: id("unit:compute-tick"),
                period_id: id("period:compute"),
                limit: 11,
            },
            sample(/*revision*/ 5, /*wall_time_ms*/ 1_500),
        )
        .await
        .expect("create independently typed quota");
    let second = store
        .reserve(
            &decision,
            ReservationRequest {
                quota_key: second_quota.quota_key,
                operation_id: id("operation:compute"),
                amount: 2,
                effect_digest: Digest32::of_bytes(b"compute"),
                expected_quota_revision: 1,
                expires_at_ms: 5_000,
            },
            sample(/*revision*/ 6, /*wall_time_ms*/ 1_600),
        )
        .await
        .expect("reserve second operation");
    let expected = [
        OperationSettlementSnapshot {
            quota: store
                .quota_snapshot(&first.quota_key)
                .await
                .expect("first quota"),
            reservation: first,
            authority: AuthorityPosture::DENY_ALL,
        },
        OperationSettlementSnapshot {
            quota: store
                .quota_snapshot(&second.quota_key)
                .await
                .expect("second quota"),
            reservation: second,
            authority: AuthorityPosture::DENY_ALL,
        },
    ];
    let frontier = store
        .authority_frontier_digest()
        .await
        .expect("frontier before");
    let time = store.last_trusted_time().await.expect("time before");
    for snapshot in expected {
        assert_eq!(
            store
                .operation_settlement_snapshot(&snapshot.reservation.operation_id)
                .await
                .expect("read exact operation"),
            Some(snapshot)
        );
    }
    assert_eq!(
        store
            .operation_settlement_snapshot(&id("operation:missing"))
            .await
            .expect("missing"),
        None
    );
    assert_eq!(
        store
            .authority_frontier_digest()
            .await
            .expect("frontier after"),
        frontier
    );
    assert_eq!(store.last_trusted_time().await.expect("time after"), time);
}

#[tokio::test]
async fn operation_snapshot_keeps_signed_cost_after_archive_and_period_rollover() {
    let (_root, store, _, original) = configured().await;
    let dispatched = store
        .mark_dispatch_attempted(
            &original.reservation_id,
            original.revision,
            original.effect_digest,
            sample(/*revision*/ 5, /*wall_time_ms*/ 1_500),
        )
        .await
        .expect("dispatch");
    let key = SigningKey::from_bytes(&[41; 32]);
    let signed = evidence(
        &key,
        &dispatched,
        SettlementStatus::Completed,
        /*observed_cost*/ 5,
        /*observed_at_ms*/ 1_600,
    );
    store
        .settle(
            &issuer(&key),
            &signed,
            sample(/*revision*/ 6, /*wall_time_ms*/ 1_600),
        )
        .await
        .expect("signed settlement");
    let reservation = store
        .reservation(&original.reservation_id)
        .await
        .expect("settled reservation");
    let quota = store
        .quota_snapshot(&original.quota_key)
        .await
        .expect("settled quota");
    assert_eq!(
        store
            .operation_settlement_snapshot(&original.operation_id)
            .await
            .expect("live snapshot"),
        Some(OperationSettlementSnapshot {
            reservation: reservation.clone(),
            quota: quota.clone(),
            authority: AuthorityPosture::DENY_ALL,
        })
    );
    assert_eq!(
        store
            .compact_terminal_reservations(/*older_than_ms*/ 2_000, /*limit*/ 1)
            .await
            .expect("archive original"),
        1
    );
    let next_quota = store
        .replace_quota(
            QuotaSpec {
                quota_key: quota.quota_key,
                principal: quota.principal,
                scope_digest: quota.scope_digest,
                unit: quota.unit,
                period_id: id("period:two"),
                limit: quota.limit,
            },
            quota.revision,
            sample(/*revision*/ 7, /*wall_time_ms*/ 1_700),
        )
        .await
        .expect("roll quota period");
    assert_eq!(reservation.period_id, id("period:one"));
    assert_eq!(reservation.observed_cost, Some(5));
    assert_eq!(next_quota.consumed, 0);
    assert_eq!(
        store
            .operation_settlement_snapshot(&original.operation_id)
            .await
            .expect("archived snapshot"),
        Some(OperationSettlementSnapshot {
            reservation,
            quota: next_quota,
            authority: AuthorityPosture::DENY_ALL,
        })
    );
}

#[tokio::test]
async fn operation_snapshot_does_not_reclassify_revocation_pending_or_release() {
    let (_root, store, decision, original) = configured().await;
    store
        .revoke_policy(
            decision.policy_id(),
            /*expected_revision*/ 1,
            sample(/*revision*/ 5, /*wall_time_ms*/ 1_500),
        )
        .await
        .expect("revoke policy");
    assert_eq!(
        store
            .operation_settlement_snapshot(&original.operation_id)
            .await
            .expect("revoked observation"),
        Some(OperationSettlementSnapshot {
            reservation: original.clone(),
            quota: store
                .quota_snapshot(&original.quota_key)
                .await
                .expect("held quota"),
            authority: AuthorityPosture::DENY_ALL,
        })
    );
    let cancelled = store
        .cancel_reservation(
            &original.reservation_id,
            original.revision,
            sample(/*revision*/ 6, /*wall_time_ms*/ 1_600),
        )
        .await
        .expect("cancel held");
    assert_eq!(cancelled.observed_cost, None);
    assert_eq!(
        store
            .operation_settlement_snapshot(&original.operation_id)
            .await
            .expect("cancelled observation"),
        Some(OperationSettlementSnapshot {
            reservation: cancelled,
            quota: store
                .quota_snapshot(&original.quota_key)
                .await
                .expect("cancelled quota"),
            authority: AuthorityPosture::DENY_ALL,
        })
    );

    let (_pending_root, pending, _, original) = configured().await;
    let dispatched = pending
        .mark_dispatch_attempted(
            &original.reservation_id,
            original.revision,
            original.effect_digest,
            sample(/*revision*/ 5, /*wall_time_ms*/ 1_500),
        )
        .await
        .expect("dispatch");
    let unknown = pending
        .reconcile_expired_reservation(
            &original.reservation_id,
            dispatched.revision,
            sample(/*revision*/ 6, /*wall_time_ms*/ 5_100),
        )
        .await
        .expect("retain unknown expired effect");
    assert_eq!(unknown.observed_cost, None);
    assert_eq!(
        pending
            .operation_settlement_snapshot(&original.operation_id)
            .await
            .expect("unknown observation"),
        Some(OperationSettlementSnapshot {
            reservation: unknown,
            quota: pending
                .quota_snapshot(&original.quota_key)
                .await
                .expect("unknown quota"),
            authority: AuthorityPosture::DENY_ALL,
        })
    );
    let key = SigningKey::from_bytes(&[42; 32]);
    let signed = evidence(
        &key,
        &dispatched,
        SettlementStatus::Rejected,
        /*observed_cost*/ 0,
        /*observed_at_ms*/ 5_200,
    );
    pending
        .settle(
            &issuer(&key),
            &signed,
            sample(/*revision*/ 7, /*wall_time_ms*/ 5_200),
        )
        .await
        .expect("signed rejection");
    let released = pending
        .reservation(&original.reservation_id)
        .await
        .expect("released");
    assert_eq!(released.state, ReservationState::Released);
    assert_eq!(released.observed_cost, Some(0));
    assert_eq!(
        pending
            .operation_settlement_snapshot(&original.operation_id)
            .await
            .expect("released observation"),
        Some(OperationSettlementSnapshot {
            reservation: released,
            quota: pending
                .quota_snapshot(&original.quota_key)
                .await
                .expect("released quota"),
            authority: AuthorityPosture::DENY_ALL,
        })
    );
}

#[tokio::test]
async fn operation_snapshot_join_uses_one_read_cut_during_signed_settlement() {
    let (root, reader, _, original) = configured().await;
    // Two real pools avoid relying on an implementation-specific pool size.
    let writer = AuthBusAuthorityStore::open(&root.path().join("authbus.sqlite"))
        .await
        .expect("second real connection pool");
    let dispatched = writer
        .mark_dispatch_attempted(
            &original.reservation_id,
            original.revision,
            original.effect_digest,
            sample(/*revision*/ 5, /*wall_time_ms*/ 1_500),
        )
        .await
        .expect("dispatch");
    let before = reader
        .operation_settlement_snapshot(&original.operation_id)
        .await
        .expect("before observation");
    let mut tx = reader.pool.begin().await.expect("read transaction");
    assert_eq!(
        read_snapshot(&mut tx, &original.operation_id)
            .await
            .expect("establish read cut"),
        before
    );
    let key = SigningKey::from_bytes(&[43; 32]);
    let signed = evidence(
        &key,
        &dispatched,
        SettlementStatus::Completed,
        /*observed_cost*/ 5,
        /*observed_at_ms*/ 1_600,
    );
    writer
        .settle(
            &issuer(&key),
            &signed,
            sample(/*revision*/ 6, /*wall_time_ms*/ 1_600),
        )
        .await
        .expect("commit while reader remains open");
    assert_eq!(
        read_snapshot(&mut tx, &original.operation_id)
            .await
            .expect("same cut after commit"),
        before
    );
    tx.commit().await.expect("finish old read transaction");
    let after = OperationSettlementSnapshot {
        reservation: writer
            .reservation(&original.reservation_id)
            .await
            .expect("new reservation"),
        quota: writer
            .quota_snapshot(&original.quota_key)
            .await
            .expect("new quota"),
        authority: AuthorityPosture::DENY_ALL,
    };
    assert_eq!(after.reservation.state, ReservationState::Settled);
    assert_eq!(after.quota.consumed, 5);
    assert_eq!(
        reader
            .operation_settlement_snapshot(&original.operation_id)
            .await
            .expect("fresh cut"),
        Some(after)
    );
}

#[cfg(unix)]
#[tokio::test]
async fn host_operation_snapshot_does_not_sync_or_rewrite_authority_checkpoint() {
    use std::io::Write;
    use std::os::unix::fs::OpenOptionsExt;
    use std::os::unix::fs::PermissionsExt;

    let (database_root, store, decision, reservation) = configured().await;
    let checkpoint_root = TempDir::new().expect("separate checkpoint root");
    std::fs::set_permissions(
        database_root.path(),
        std::fs::Permissions::from_mode(/*mode*/ 0o700),
    )
    .expect("private database parent");
    std::fs::set_permissions(
        checkpoint_root.path(),
        std::fs::Permissions::from_mode(/*mode*/ 0o700),
    )
    .expect("private checkpoint parent");
    let checkpoint = checkpoint_root.path().join("checkpoint.json");
    let document = serde_json::json!({
        "schema_version": 1,
        "owner_id": "snapshot-test-owner",
        "generation": 1,
        "digest": store.authority_frontier_digest().await.expect("initial frontier").to_string(),
    });
    let mut file = std::fs::OpenOptions::new()
        .create_new(true)
        .write(true)
        .mode(0o600)
        .open(&checkpoint)
        .expect("create real checkpoint");
    serde_json::to_writer(&mut file, &document).expect("write checkpoint");
    file.flush().expect("flush checkpoint");
    file.sync_all().expect("sync checkpoint");
    drop(file);
    let host = crate::AuthBusAuthorityHost::open(
        &database_root.path().join("authbus.sqlite"),
        checkpoint.clone(),
        "snapshot-test-owner",
    )
    .await
    .expect("open real authority host");
    let bytes = std::fs::read(&checkpoint).expect("checkpoint before");
    let prior_frontier = store
        .authority_frontier_digest()
        .await
        .expect("pre-revocation frontier");
    // Mutate through the real store after host open. A hidden finish/sync call
    // would now update the independent checkpoint, which this read must not do.
    store
        .revoke_policy(
            decision.policy_id(),
            /*expected_revision*/ 1,
            sample(/*revision*/ 5, /*wall_time_ms*/ 1_500),
        )
        .await
        .expect("revoke after host open");
    let expected = store
        .operation_settlement_snapshot(&reservation.operation_id)
        .await
        .expect("expected");
    let frontier = store
        .authority_frontier_digest()
        .await
        .expect("frontier before read");
    assert_ne!(frontier, prior_frontier);
    assert_eq!(
        host.operation_settlement_snapshot(&reservation.operation_id)
            .await
            .expect("host read"),
        expected
    );
    assert_eq!(
        host.operation_settlement_snapshot(&id("operation:missing"))
            .await
            .expect("host missing"),
        None
    );
    assert_eq!(std::fs::read(&checkpoint).expect("checkpoint after"), bytes);
    assert_eq!(
        store
            .authority_frontier_digest()
            .await
            .expect("frontier after"),
        frontier
    );
}
