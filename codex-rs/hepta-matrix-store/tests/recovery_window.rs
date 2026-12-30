use std::error::Error;
use std::fs;

use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_matrix_protocol::MatrixRoomId;
use codex_hepta_matrix_protocol::MatrixUserId;
use codex_hepta_matrix_store::InboxRecord;
use codex_hepta_matrix_store::MatrixDurableConfig;
use codex_hepta_matrix_store::MatrixDurableStore;
use codex_hepta_matrix_store::MatrixRecoveryDisposition;
use codex_hepta_matrix_store::MatrixRecoveryPurpose;
use codex_hepta_matrix_store::RoomBindingDraft;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;
use tempfile::TempDir;

#[tokio::test]
async fn recovery_frontier_reaches_rows_beyond_a_full_window_and_wraps_without_duplicates()
-> Result<(), Box<dyn Error>> {
    let temp = TempDir::new()?;
    let fleet = temp.path().join("fleet");
    fs::create_dir_all(&fleet)?;
    let agent = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?;
    let layout = HeptaFleetRoot::parse(fleet.canonicalize()?)?
        .layout()
        .agent(&agent);
    let store = MatrixDurableStore::open(&layout, MatrixDurableConfig::default()).await?;
    let room = MatrixRoomId::parse("!recovery-window:example.test")?;
    store
        .bind_room(&RoomBindingDraft {
            room_id: room.clone(),
            agent_user_id: MatrixUserId::parse("@agent:example.test")?,
            expected_revision: None,
            generation: 1,
            changed_at_ms: 1,
        })
        .await?;
    let fixture_pool = codex_state::SqliteConfig::new_for_testing(
        codex_utils_absolute_path::AbsolutePathBuf::try_from(temp.path())?,
    )
    .open_read_write_pool(store.path())
    .await?;
    let mut fixture = fixture_pool.begin().await?;
    let payload = b"pending recovery fixture";
    let digest = Sha256Digest::for_bytes(payload);
    // Bulk fixture construction keeps the regression about recovery windows,
    // rather than timing 1041 individually durable ingress commits.
    for index in 1..=1_041_i64 {
        sqlx::query(
            "INSERT INTO inbox_events (
                event_id, room_id, sender_user_id, event_type, payload, payload_sha256,
                binding_revision, generation, origin_server_ts_ms, received_at_ms,
                state, processed_at_ms
             ) VALUES (?, ?, '@owner:example.test', 'm.room.message', ?, ?, 1, 1, ?, ?,
                       'pending', NULL)",
        )
        .bind(format!("$pending-{index}"))
        .bind(room.as_str())
        .bind(payload.as_slice())
        .bind(digest.as_str())
        .bind(index)
        .bind(index)
        .execute(&mut *fixture)
        .await?;
    }
    fixture.commit().await?;
    fixture_pool.close().await;

    let first = recovery_window(&store, /*limit*/ 1_024, /*now_ms*/ 2_000).await?;
    assert_eq!(
        first.iter().map(|record| record.cursor).collect::<Vec<_>>(),
        (1..=1_024).collect::<Vec<_>>()
    );
    complete_recovery_window(&store, &first, /*now_ms*/ 2_000).await?;
    let next = recovery_window(&store, /*limit*/ 1_024, /*now_ms*/ 2_001).await?;
    assert_eq!(
        next.iter().map(|record| record.cursor).collect::<Vec<_>>(),
        (1_025..=1_041).chain(1..=1_007).collect::<Vec<_>>()
    );
    next.last().ok_or("recovery window empty")?;
    complete_recovery_window(&store, &next, /*now_ms*/ 2_001).await?;
    store.close().await;
    let reopened = MatrixDurableStore::open(&layout, MatrixDurableConfig::default()).await?;
    let resumed = recovery_window(&reopened, /*limit*/ 1_024, /*now_ms*/ 2_002).await?;
    assert_eq!(
        resumed
            .iter()
            .map(|record| record.cursor)
            .collect::<Vec<_>>(),
        (1_008..=1_041).chain(1..=990).collect::<Vec<_>>()
    );
    reopened.close().await;
    Ok(())
}

async fn recovery_window(
    store: &MatrixDurableStore,
    limit: usize,
    now_ms: u64,
) -> Result<Vec<InboxRecord>, Box<dyn Error>> {
    let ids = store.due_inbox_recovery(limit, now_ms).await?;
    let mut records = Vec::with_capacity(ids.len());
    for id in ids {
        records.push(
            store
                .inbox(&id)
                .await?
                .ok_or("scheduled recovery inbox missing")?,
        );
    }
    Ok(records)
}

async fn complete_recovery_window(
    store: &MatrixDurableStore,
    records: &[InboxRecord],
    now_ms: u64,
) -> Result<(), Box<dyn Error>> {
    // The current scheduler persists attempts before work and completes the same
    // attempt. No test-local cursor is carried over the database reopen.
    for record in records {
        let attempt = store
            .begin_inbox_recovery(&record.event_id, MatrixRecoveryPurpose::Scheduled, now_ms)
            .await?
            .ok_or("scheduled recovery attempt unavailable")?;
        store
            .finish_inbox_recovery(
                &record.event_id,
                attempt,
                MatrixRecoveryDisposition::Ready,
                now_ms,
            )
            .await?;
    }
    Ok(())
}
