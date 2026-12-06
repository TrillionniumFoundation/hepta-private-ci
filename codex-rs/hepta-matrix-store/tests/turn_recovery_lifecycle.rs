use std::error::Error;

use codex_hepta_contracts::AgentId;
use codex_hepta_matrix_protocol::MatrixEventId;
use codex_hepta_matrix_protocol::MatrixRoomId;
use codex_hepta_matrix_protocol::MatrixUserId;
use codex_hepta_matrix_protocol::room_project_idempotency_key;
use codex_hepta_matrix_store::InboxAdmissionDraft;
use codex_hepta_matrix_store::InboxDispatchState;
use codex_hepta_matrix_store::InboxDraft;
use codex_hepta_matrix_store::InboxState;
use codex_hepta_matrix_store::MatrixDurableConfig;
use codex_hepta_matrix_store::MatrixDurableError;
use codex_hepta_matrix_store::MatrixDurableStore;
use codex_hepta_matrix_store::RoomBindingDraft;
use codex_hepta_matrix_store::RoomThreadBindingDraft;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;
use sqlx::Connection;
use sqlx::SqliteConnection;
use sqlx::sqlite::SqliteConnectOptions;
use tempfile::TempDir;

type TestResult = Result<(), Box<dyn Error>>;

#[tokio::test]
async fn completion_cleans_observation_state_atomically_and_replays_after_reopen() -> TestResult {
    let temp = TempDir::new()?;
    let agent = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?;
    let layout = HeptaFleetRoot::parse(temp.path().canonicalize()?)?
        .layout()
        .agent(&agent);
    let store = MatrixDurableStore::open(&layout, MatrixDurableConfig::default()).await?;
    let room = MatrixRoomId::parse("!recovery:example.test")?;
    let id = MatrixEventId::parse("$recovery-lifecycle")?;
    store
        .bind_room(&RoomBindingDraft {
            room_id: room.clone(),
            agent_user_id: MatrixUserId::parse("@agent:example.test")?,
            expected_revision: None,
            generation: 1,
            changed_at_ms: 1,
        })
        .await?;
    let project = room_project_idempotency_key(&agent, &room);
    store
        .bind_room_thread(&RoomThreadBindingDraft {
            room_id: room.clone(),
            binding_revision: 1,
            generation: 1,
            project_id: project.clone(),
            thread_id: None,
            changed_at_ms: 2,
        })
        .await?;
    store
        .ingest_inbox(&InboxDraft {
            event_id: id.clone(),
            room_id: room,
            sender: MatrixUserId::parse("@owner:example.test")?,
            event_type: "m.room.message".to_string(),
            payload: b"retained input".to_vec(),
            binding_revision: 1,
            generation: 1,
            origin_server_ts_ms: 3,
            received_at_ms: 4,
        })
        .await?;
    let begun = store.begin_inbox_dispatch(&id, 5).await?;
    let admission = InboxAdmissionDraft {
        event_id: id.clone(),
        client_user_message_id: begun.client_user_message_id,
        project_id: project,
        thread_id: "thread".to_string(),
        queued_submission_id: None,
        turn_id: "turn".to_string(),
        admitted_at_ms: 6,
    };
    let admitted = store.record_inbox_admitted(&admission).await?;
    store
        .advance_turn_recovery_cursor(&admitted, None, Some("after-page-1"))
        .await?;
    let mut db = SqliteConnection::connect_with(
        &SqliteConnectOptions::new()
            .filename(store.path())
            .foreign_keys(true),
    )
    .await?;
    let mut wrong = admission.clone();
    wrong.turn_id = "foreign-turn".to_string();
    assert_eq!(
        store.complete_inbox_dispatch(&wrong, 7).await,
        Err(MatrixDurableError::Conflict)
    );
    assert_eq!(
        store.turn_recovery_cursor(&admitted).await?,
        Some("after-page-1".to_string())
    );

    // A failed cleanup must roll back BOTH completion records, preserving the
    // same admitted turn and its cursor for a later exact replay.
    sqlx::query(
        "CREATE TRIGGER fixture_reject_cursor_delete BEFORE DELETE ON matrix_turn_recovery
                 BEGIN SELECT RAISE(ABORT, 'fixture cleanup failure'); END",
    )
    .execute(&mut db)
    .await?;
    assert_eq!(
        store.complete_inbox_dispatch(&admission, 7).await,
        Err(MatrixDurableError::Unavailable)
    );
    assert_eq!(store.inbox_dispatch(&id).await?, Some(admitted.clone()));
    assert_eq!(
        store.inbox(&id).await?.ok_or("missing inbox")?.state,
        InboxState::Pending
    );
    assert_eq!(
        store.turn_recovery_cursor(&admitted).await?,
        Some("after-page-1".to_string())
    );
    sqlx::query("DROP TRIGGER fixture_reject_cursor_delete")
        .execute(&mut db)
        .await?;
    let completed = store.complete_inbox_dispatch(&admission, 8).await?;
    assert_eq!(completed.state, InboxDispatchState::Completed);
    let count: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM matrix_turn_recovery")
        .fetch_one(&mut db)
        .await?;
    assert_eq!(count, 0);
    db.close().await?;
    store.close().await;

    let reopened = MatrixDurableStore::open(&layout, MatrixDurableConfig::default()).await?;
    assert_eq!(reopened.inbox_dispatch(&id).await?, Some(completed.clone()));
    let mut db = SqliteConnection::connect_with(
        &SqliteConnectOptions::new()
            .filename(reopened.path())
            .foreign_keys(true),
    )
    .await?;
    assert_eq!(
        sqlx::query_scalar::<_, i64>("SELECT COUNT(*) FROM matrix_turn_recovery")
            .fetch_one(&mut db)
            .await?,
        0
    );
    // Compatibility with a completion committed by the old live path: an
    // idempotent exact completion also cleans its stranded observation row.
    sqlx::query("INSERT INTO matrix_turn_recovery
                 (event_id, thread_id, turn_id, cursor, cycle_anchor_sha256, cycle_power, cycle_distance)
                 VALUES (?, 'thread', 'turn', 'old-live-cursor', ?, 1, 1)")
        .bind(id.as_str()).bind("a".repeat(64)).execute(&mut db).await?;
    assert_eq!(
        reopened.complete_inbox_dispatch(&wrong, 9).await,
        Err(MatrixDurableError::Conflict)
    );
    assert_eq!(
        sqlx::query_scalar::<_, i64>("SELECT COUNT(*) FROM matrix_turn_recovery")
            .fetch_one(&mut db)
            .await?,
        1
    );
    assert_eq!(
        reopened.complete_inbox_dispatch(&admission, 9).await?,
        completed
    );
    assert_eq!(
        sqlx::query_scalar::<_, i64>("SELECT COUNT(*) FROM matrix_turn_recovery")
            .fetch_one(&mut db)
            .await?,
        0
    );
    db.close().await?;
    reopened.close().await;
    Ok(())
}
