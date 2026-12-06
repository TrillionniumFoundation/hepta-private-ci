//! Inventory is observational evidence, not permission to retry or proof that
//! a homeserver accepted a send. These fixtures exercise the durable store only.
use std::error::Error;
use std::fs;

use codex_hepta_contracts::AgentId;
use codex_hepta_matrix_protocol::MatrixEventId;
use codex_hepta_matrix_protocol::MatrixRoomId;
use codex_hepta_matrix_protocol::MatrixSyncBatchV2;
use codex_hepta_matrix_protocol::MatrixSyncDecisionV2;
use codex_hepta_matrix_protocol::MatrixSyncMutationBodyV2;
use codex_hepta_matrix_protocol::MatrixSyncMutationV2;
use codex_hepta_matrix_protocol::MatrixUserId;
use codex_hepta_matrix_protocol::transaction_id;
use codex_hepta_matrix_store::MatrixDispatchState;
use codex_hepta_matrix_store::MatrixDurableConfig;
use codex_hepta_matrix_store::MatrixDurableError;
use codex_hepta_matrix_store::MatrixDurableStore;
use codex_hepta_matrix_store::OutboxDisposition;
use codex_hepta_matrix_store::OutboxDraft;
use codex_hepta_matrix_store::OutboxKind;
use codex_hepta_matrix_store::RoomBindingDraft;
use codex_hepta_paths::HeptaAgentLayout;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;
use tempfile::TempDir;

type TestResult<T = ()> = Result<T, Box<dyn Error>>;

async fn fixture() -> TestResult<(TempDir, HeptaAgentLayout, MatrixDurableStore)> {
    let temp = TempDir::new()?;
    let root = temp.path().join("fleet");
    fs::create_dir_all(&root)?;
    let agent = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?;
    let layout = HeptaFleetRoot::parse(root.canonicalize()?)?
        .layout()
        .agent(&agent);
    let store = MatrixDurableStore::open(&layout, MatrixDurableConfig::default()).await?;
    store
        .bind_room(&RoomBindingDraft {
            room_id: room()?,
            agent_user_id: user()?,
            expected_revision: None,
            generation: 1,
            changed_at_ms: 1,
        })
        .await?;
    Ok((temp, layout, store))
}

fn room() -> TestResult<MatrixRoomId> {
    Ok(MatrixRoomId::parse("!inventory:example.test")?)
}

fn user() -> TestResult<MatrixUserId> {
    Ok(MatrixUserId::parse("@agent:example.test")?)
}

async fn enqueue(store: &MatrixDurableStore, logical_id: &str) -> TestResult {
    assert!(matches!(
        store
            .enqueue_outbox(&OutboxDraft {
                logical_outbox_id: logical_id.to_string(),
                revision: 1,
                txn_id: transaction_id(logical_id, /*revision*/ 1)?,
                room_id: room()?,
                kind: OutboxKind::Final,
                payload: logical_id.as_bytes().to_vec(),
                binding_revision: 1,
                generation: 1,
                created_at_ms: 2,
            })
            .await?,
        OutboxDisposition::Enqueued(_)
    ));
    Ok(())
}

#[tokio::test]
async fn unresolved_inventory_is_bounded_ordered_and_read_only() -> TestResult {
    let (_temp, _layout, store) = fixture().await?;
    for logical_id in ["late", "accepted", "indeterminate", "failed"] {
        enqueue(&store, logical_id).await?;
    }
    let claims = store
        .claim_outbox(/*now_ms*/ 10, /*lease_ms*/ 100, /*limit*/ 4)
        .await?;
    assert_eq!(claims.len(), 4);
    let mut expected = Vec::new();
    for claim in claims {
        let is_late = claim.stable_txn_id == transaction_id("late", /*revision*/ 1)?;
        let prepared = store
            .prepare_outbox_dispatch(&claim, if is_late { 30 } else { 20 })
            .await?;
        let observed = match prepared.logical_outbox_id.as_str() {
            "accepted" => {
                store
                    .record_outbox_transport_accepted(
                        &claim.stable_txn_id,
                        claim.attempts,
                        &MatrixEventId::parse("$accepted")?,
                        /*now_ms*/ 31,
                    )
                    .await?
            }
            "indeterminate" => {
                store
                    .record_outbox_transport_indeterminate(
                        &claim.stable_txn_id,
                        claim.attempts,
                        /*now_ms*/ 31,
                    )
                    .await?
            }
            "failed" => {
                let failed = store
                    .record_outbox_transport_rejected(
                        &claim.stable_txn_id,
                        claim.attempts,
                        /*now_ms*/ 31,
                    )
                    .await?;
                assert_eq!(failed.state, MatrixDispatchState::Failed);
                continue;
            }
            _ => prepared,
        };
        expected.push(observed);
    }
    expected.sort_by(|left, right| {
        left.prepared_at_ms
            .cmp(&right.prepared_at_ms)
            .then_with(|| {
                left.stable_txn_id
                    .as_str()
                    .cmp(right.stable_txn_id.as_str())
            })
    });
    let snapshot = store.snapshot(/*now_ms*/ 40, /*queue_limit*/ 10).await?;
    let changes = store
        .read_changes(/*after_cursor*/ 0, /*limit*/ 100)
        .await?;
    assert_eq!(store.unresolved_dispatch_count().await?, 3);
    assert_eq!(store.unresolved_dispatches(1).await?, expected[..1]);
    assert_eq!(store.unresolved_dispatches(2).await?, expected[..2]);
    assert_eq!(store.unresolved_dispatches(4_096).await?, expected);
    assert_eq!(
        store.snapshot(/*now_ms*/ 40, /*queue_limit*/ 10).await?,
        snapshot
    );
    assert_eq!(
        store
            .read_changes(/*after_cursor*/ 0, /*limit*/ 100)
            .await?,
        changes
    );
    store.close().await;
    Ok(())
}

#[tokio::test]
async fn unresolved_inventory_survives_room_leave_and_reopen_without_new_claims() -> TestResult {
    let (_temp, layout, store) = fixture().await?;
    enqueue(&store, "unknown").await?;
    let claim = store
        .claim_outbox(/*now_ms*/ 10, /*lease_ms*/ 100, /*limit*/ 1)
        .await?
        .pop()
        .ok_or("outbox claim missing")?;
    store.prepare_outbox_dispatch(&claim, /*now_ms*/ 11).await?;
    let unknown = store
        .record_outbox_transport_indeterminate(
            &claim.stable_txn_id,
            claim.attempts,
            /*now_ms*/ 12,
        )
        .await?;
    store
        .apply_sync_decision_v2(&MatrixSyncDecisionV2::Commit {
            batch: MatrixSyncBatchV2 {
                schema_version: 2,
                operation_id: "inventory-room-leave".to_string(),
                checkpoint_revision: 1,
                checkpoint_generation: 1,
                expected_next_batch: None,
                next_batch: "after-leave".to_string(),
                observed_at_ms: 21,
                mutations: vec![MatrixSyncMutationV2 {
                    source_event_id: MatrixEventId::parse("$leave")?,
                    room_id: room()?,
                    sender: user()?,
                    transaction_id: None,
                    binding_revision: 1,
                    generation: 1,
                    origin_server_ts_ms: 20,
                    received_at_ms: 21,
                    body: MatrixSyncMutationBodyV2::RoomLeave {
                        departed_user_id: user()?,
                    },
                }],
            },
        })
        .await?;
    assert!(store.pending_outbox(/*limit*/ 10).await?.is_empty());
    assert_eq!(store.unresolved_dispatches(10).await?, [unknown.clone()]);
    store.close().await;
    let store = MatrixDurableStore::open(&layout, MatrixDurableConfig::default()).await?;
    let snapshot = store.snapshot(/*now_ms*/ 200, /*queue_limit*/ 10).await?;
    assert_eq!(store.unresolved_dispatch_count().await?, 1);
    assert_eq!(store.unresolved_dispatches(10).await?, [unknown]);
    assert_eq!(
        store.snapshot(/*now_ms*/ 200, /*queue_limit*/ 10).await?,
        snapshot
    );
    assert!(store.pending_outbox(/*limit*/ 10).await?.is_empty());
    assert!(
        store
            .claim_outbox(
                /*now_ms*/ 200, /*lease_ms*/ 100, /*limit*/ 10
            )
            .await?
            .is_empty()
    );
    store.close().await;
    Ok(())
}

#[tokio::test]
async fn unresolved_inventory_rejects_invalid_limits() -> TestResult {
    let (_temp, _layout, store) = fixture().await?;
    for limit in [0, 4_097, usize::MAX] {
        assert_eq!(
            store.unresolved_dispatches(limit).await,
            Err(MatrixDurableError::Invalid)
        );
    }
    assert!(store.unresolved_dispatches(1).await?.is_empty());
    assert!(store.unresolved_dispatches(4_096).await?.is_empty());
    store.close().await;
    Ok(())
}
