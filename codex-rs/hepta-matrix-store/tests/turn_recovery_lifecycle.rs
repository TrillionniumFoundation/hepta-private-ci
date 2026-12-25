use std::error::Error;

use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_matrix_protocol::MatrixEventId;
use codex_hepta_matrix_protocol::MatrixRoomId;
use codex_hepta_matrix_protocol::MatrixUserId;
use codex_hepta_matrix_protocol::room_project_idempotency_key;
use codex_hepta_matrix_store::InboxAdmissionDraft;
use codex_hepta_matrix_store::InboxDispatchRecord;
use codex_hepta_matrix_store::InboxDispatchState;
use codex_hepta_matrix_store::InboxDraft;
use codex_hepta_matrix_store::InboxRecord;
use codex_hepta_matrix_store::InboxState;
use codex_hepta_matrix_store::MatrixDurableConfig;
use codex_hepta_matrix_store::MatrixDurableError;
use codex_hepta_matrix_store::MatrixDurableStore;
use codex_hepta_matrix_store::MatrixRecoveryDisposition;
use codex_hepta_matrix_store::MatrixRecoveryPurpose;
use codex_hepta_matrix_store::RoomBindingDraft;
use codex_hepta_matrix_store::RoomThreadBindingDraft;
use codex_hepta_paths::HeptaAgentLayout;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;
use sqlx::SqlitePool;
use sqlx::migrate::Migrate;
use tempfile::TempDir;

type TestResult<T = ()> = Result<T, Box<dyn Error>>;

async fn fixture_pool(path: &std::path::Path) -> TestResult<SqlitePool> {
    assert!(std::fs::symlink_metadata(path)?.file_type().is_file());
    let parent = path.parent().ok_or("missing fixture parent")?;
    Ok(codex_state::SqliteConfig::new_for_testing(
        codex_utils_absolute_path::AbsolutePathBuf::try_from(parent.to_path_buf())?,
    )
    .open_durable_evidence_pool(path)
    .await?)
}

async fn admitted_fixture() -> TestResult<(
    TempDir,
    HeptaAgentLayout,
    MatrixDurableStore,
    InboxAdmissionDraft,
    InboxRecord,
    InboxDispatchRecord,
    u64,
)> {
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
            thread_id: Some("thread".to_string()),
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
    let begun = store.begin_inbox_dispatch(&id, /*begun_at_ms*/ 5).await?;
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
    let inbox = store.inbox(&id).await?.ok_or("missing admitted inbox")?;
    let attempt = store
        .begin_inbox_recovery(&id, MatrixRecoveryPurpose::Scheduled, /*now_ms*/ 7)
        .await?
        .ok_or("missing recovery attempt")?;
    Ok((temp, layout, store, admission, inbox, admitted, attempt))
}

#[tokio::test]
async fn completion_cleans_observation_state_atomically_and_replays_after_reopen() -> TestResult {
    let (_temp, layout, store, admission, inbox, admitted, attempt) = admitted_fixture().await?;
    let id = admission.event_id.clone();
    store
        .advance_turn_recovery_cursor(
            &inbox,
            &admitted,
            attempt,
            /*expected*/ None,
            Some("after-page-1"),
        )
        .await?;
    let db = fixture_pool(store.path()).await?;
    let mut wrong = admission.clone();
    wrong.turn_id = "foreign-turn".to_string();
    assert_eq!(
        store
            .complete_inbox_dispatch(&wrong, /*completed_at_ms*/ 7)
            .await,
        Err(MatrixDurableError::Conflict)
    );
    assert_eq!(
        store
            .turn_recovery_cursor(&inbox, &admitted, attempt)
            .await?,
        Some("after-page-1".to_string())
    );

    // A failed cleanup must roll back BOTH completion records, preserving the
    // same admitted turn and its cursor for a later exact replay.
    sqlx::query(
        "CREATE TRIGGER fixture_reject_cursor_delete BEFORE DELETE ON matrix_turn_recovery
                 BEGIN SELECT RAISE(ABORT, 'fixture cleanup failure'); END",
    )
    .execute(&db)
    .await?;
    assert_eq!(
        store
            .complete_inbox_dispatch(&admission, /*completed_at_ms*/ 7)
            .await,
        Err(MatrixDurableError::Unavailable)
    );
    assert_eq!(store.inbox_dispatch(&id).await?, Some(admitted.clone()));
    assert_eq!(
        store.inbox(&id).await?.ok_or("missing inbox")?.state,
        InboxState::Pending
    );
    assert_eq!(
        store
            .turn_recovery_cursor(&inbox, &admitted, attempt)
            .await?,
        Some("after-page-1".to_string())
    );
    sqlx::query("DROP TRIGGER fixture_reject_cursor_delete")
        .execute(&db)
        .await?;
    let completed = store
        .complete_inbox_dispatch(&admission, /*completed_at_ms*/ 8)
        .await?;
    assert_eq!(completed.state, InboxDispatchState::Completed);
    let count: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM matrix_turn_recovery")
        .fetch_one(&db)
        .await?;
    assert_eq!(count, 0);
    db.close().await;
    store.close().await;

    let reopened = MatrixDurableStore::open(&layout, MatrixDurableConfig::default()).await?;
    assert_eq!(reopened.inbox_dispatch(&id).await?, Some(completed.clone()));
    let db = fixture_pool(reopened.path()).await?;
    assert_eq!(
        sqlx::query_scalar::<_, i64>("SELECT COUNT(*) FROM matrix_turn_recovery")
            .fetch_one(&db)
            .await?,
        0
    );
    // Compatibility with a completion committed by the old live path: an
    // idempotent exact completion also cleans its stranded observation row.
    sqlx::query("INSERT INTO matrix_turn_recovery
                 (event_id, thread_id, turn_id, cursor, cycle_anchor_sha256, cycle_power, cycle_distance)
                 VALUES (?, 'thread', 'turn', 'old-live-cursor', ?, 1, 1)")
        .bind(id.as_str()).bind("a".repeat(/*n*/ 64)).execute(&db).await?;
    assert_eq!(
        reopened
            .complete_inbox_dispatch(&wrong, /*completed_at_ms*/ 9)
            .await,
        Err(MatrixDurableError::Conflict)
    );
    assert_eq!(
        sqlx::query_scalar::<_, i64>("SELECT COUNT(*) FROM matrix_turn_recovery")
            .fetch_one(&db)
            .await?,
        1
    );
    assert_eq!(
        reopened
            .complete_inbox_dispatch(&admission, /*completed_at_ms*/ 9)
            .await?,
        completed
    );
    assert_eq!(
        sqlx::query_scalar::<_, i64>("SELECT COUNT(*) FROM matrix_turn_recovery")
            .fetch_one(&db)
            .await?,
        0
    );
    db.close().await;
    reopened.close().await;
    Ok(())
}

async fn stored_progress(path: &std::path::Path) -> TestResult<(String, String, i64, i64)> {
    let db = fixture_pool(path).await?;
    let progress = sqlx::query_as(
        "SELECT cursor, cycle_anchor_sha256, cycle_power, cycle_distance
         FROM matrix_turn_recovery",
    )
    .fetch_one(&db)
    .await?;
    db.close().await;
    Ok(progress)
}

#[tokio::test]
async fn bounded_cycle_checkpoint_survives_reopen_and_rejects_without_advancing() -> TestResult {
    let (_temp, layout, mut store, _admission, inbox, admitted, mut attempt) =
        admitted_fixture().await?;
    let mut expected: Option<String> = None;
    // A single nonconsecutive repeat is legal; the persisted cycle detector
    // eventually recognizes this finite cycle even when each page reopens.
    for (index, cursor) in ["page-a", "page-b", "page-c", "page-a", "page-b"]
        .into_iter()
        .enumerate()
    {
        store
            .advance_turn_recovery_cursor(
                &inbox,
                &admitted,
                attempt,
                expected.as_deref(),
                Some(cursor),
            )
            .await?;
        expected = Some(cursor.to_string());
        let before = stored_progress(store.path()).await?;
        assert_eq!(
            store
                .advance_turn_recovery_cursor(
                    &inbox,
                    &admitted,
                    attempt,
                    expected.as_deref(),
                    Some(cursor)
                )
                .await,
            Err(MatrixDurableError::Conflict)
        );
        assert_eq!(stored_progress(store.path()).await?, before);
        let next_attempt_at_ms = 8 + u64::try_from(index)?;
        store
            .finish_inbox_recovery(
                &inbox.event_id,
                attempt,
                MatrixRecoveryDisposition::Ready,
                next_attempt_at_ms,
            )
            .await?;
        store.close().await;
        store = MatrixDurableStore::open(&layout, MatrixDurableConfig::default()).await?;
        attempt = store
            .begin_inbox_recovery(
                &inbox.event_id,
                MatrixRecoveryPurpose::Scheduled,
                next_attempt_at_ms,
            )
            .await?
            .ok_or("missing resumed recovery attempt")?;
        assert_eq!(
            store
                .turn_recovery_cursor(&inbox, &admitted, attempt)
                .await?,
            expected
        );
    }
    let before = stored_progress(store.path()).await?;
    assert_eq!(
        store
            .advance_turn_recovery_cursor(
                &inbox,
                &admitted,
                attempt,
                expected.as_deref(),
                Some("page-c")
            )
            .await,
        Err(MatrixDurableError::Conflict)
    );
    assert_eq!(stored_progress(store.path()).await?, before);
    store
        .advance_turn_recovery_cursor(
            &inbox,
            &admitted,
            attempt,
            expected.as_deref(),
            /*next*/ None,
        )
        .await?;
    assert_eq!(
        store
            .turn_recovery_cursor(&inbox, &admitted, attempt)
            .await?,
        None
    );
    store.close().await;
    Ok(())
}

#[tokio::test]
async fn malformed_or_exhausted_cycle_state_cannot_advance() -> TestResult {
    for (change, readable) in [
        (
            "UPDATE matrix_turn_recovery SET cycle_anchor_sha256 = replace(hex(zeroblob(32)), '0', 'g')",
            false,
        ),
        ("UPDATE matrix_turn_recovery SET cycle_power = 3", false),
        (
            "UPDATE matrix_turn_recovery SET cycle_power = 4611686018427387904,
             cycle_distance = 4611686018427387904",
            true,
        ),
    ] {
        let (_temp, _layout, store, _admission, inbox, admitted, attempt) =
            admitted_fixture().await?;
        store
            .advance_turn_recovery_cursor(
                &inbox,
                &admitted,
                attempt,
                /*expected*/ None,
                Some("retained-page"),
            )
            .await?;
        let db = fixture_pool(store.path()).await?;
        sqlx::query(change).execute(&db).await?;
        db.close().await;
        let before = stored_progress(store.path()).await?;
        if readable {
            assert_eq!(
                store
                    .turn_recovery_cursor(&inbox, &admitted, attempt)
                    .await?,
                Some("retained-page".to_string())
            );
        } else {
            assert_eq!(
                store.turn_recovery_cursor(&inbox, &admitted, attempt).await,
                Err(MatrixDurableError::Corrupt)
            );
        }
        assert_eq!(
            store
                .advance_turn_recovery_cursor(
                    &inbox,
                    &admitted,
                    attempt,
                    Some("retained-page"),
                    Some("next-page")
                )
                .await,
            Err(MatrixDurableError::Corrupt)
        );
        assert_eq!(stored_progress(store.path()).await?, before);
        store.close().await;
    }
    Ok(())
}

#[tokio::test]
async fn current_0020_upgrade_preserves_cursor_and_original_migration_checksums() -> TestResult {
    let temp = TempDir::new()?;
    let agent = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?;
    let layout = HeptaFleetRoot::parse(temp.path().canonicalize()?)?
        .layout()
        .agent(&agent);
    let root = layout.matrix_root();
    std::fs::create_dir_all(root)?;
    let path = root.join("matrix_1.sqlite3");
    let pool = codex_state::SqliteConfig::new_for_testing(
        codex_utils_absolute_path::AbsolutePathBuf::try_from(root.to_path_buf())?,
    )
    .open_durable_evidence_pool(&path)
    .await?;
    let mut connection = pool.acquire().await?;
    connection
        .ensure_migrations_table("_sqlx_migrations")
        .await?;
    let migrator = sqlx::migrate!("./migrations");
    for migration in migrator.iter().filter(|migration| migration.version <= 20) {
        connection.apply("_sqlx_migrations", migration).await?;
    }
    drop(connection);
    let history: Vec<(i64, Vec<u8>)> =
        sqlx::query_as("SELECT version, checksum FROM _sqlx_migrations ORDER BY version")
            .fetch_all(&pool)
            .await?;
    assert_eq!(history.len(), 18);
    // The historical store initializes its durable owner before accepting rows.
    sqlx::query(
        "INSERT INTO matrix_meta (singleton, schema_version, owner_agent_id)
         VALUES (1, 1, ?)",
    )
    .bind(agent.as_str())
    .execute(&pool)
    .await?;
    let room = MatrixRoomId::parse("!legacy-progress:example.test")?;
    let event = MatrixEventId::parse("$legacy-progress")?;
    sqlx::query(
        "INSERT INTO room_bindings
         (room_id, owner_agent_id, agent_user_id, revision, generation, changed_at_ms)
         VALUES (?, ?, '@agent:example.test', 1, 1, 1)",
    )
    .bind(room.as_str())
    .bind(agent.as_str())
    .execute(&pool)
    .await?;
    sqlx::query(
        "INSERT INTO room_threads
         (room_id, binding_revision, generation, project_id, thread_id, changed_at_ms)
         VALUES (?, 1, 1, ?, 'thread', 2)",
    )
    .bind(room.as_str())
    .bind(room_project_idempotency_key(&agent, &room))
    .execute(&pool)
    .await?;
    sqlx::query(
        "INSERT INTO inbox_events
         (event_id, room_id, sender_user_id, event_type, payload, payload_sha256,
          binding_revision, generation, origin_server_ts_ms, received_at_ms, state)
         VALUES (?, ?, '@owner:example.test', 'm.room.message', ?, ?, 1, 1, 2, 3, 'pending')",
    )
    .bind(event.as_str())
    .bind(room.as_str())
    .bind(b"legacy input".as_slice())
    .bind(Sha256Digest::for_bytes(b"legacy input").as_str())
    .execute(&pool)
    .await?;
    sqlx::query(
        "INSERT INTO inbox_dispatches
         (event_id, client_user_message_id, room_id, binding_revision, generation,
          project_id, state, thread_id, turn_id, begun_at_ms, updated_at_ms)
         VALUES (?, ?, ?, 1, 1, ?, 'admitted', 'thread', 'turn', 4, 5)",
    )
    .bind(event.as_str())
    .bind(codex_hepta_matrix_protocol::client_user_message_id(
        &agent, &room, &event,
    ))
    .bind(room.as_str())
    .bind(room_project_idempotency_key(&agent, &room))
    .execute(&pool)
    .await?;
    sqlx::query(
        "INSERT INTO matrix_turn_recovery (event_id, thread_id, turn_id, cursor)
         VALUES (?, 'thread', 'turn', 'legacy-page')",
    )
    .bind(event.as_str())
    .execute(&pool)
    .await?;
    pool.close().await;

    let upgraded = MatrixDurableStore::open(&layout, MatrixDurableConfig::default()).await?;
    let admitted = upgraded
        .inbox_dispatch(&event)
        .await?
        .ok_or("missing dispatch")?;
    let inbox = upgraded
        .inbox(&event)
        .await?
        .ok_or("missing upgraded inbox")?;
    let attempt = upgraded
        .begin_inbox_recovery(&event, MatrixRecoveryPurpose::Scheduled, /*now_ms*/ 6)
        .await?
        .ok_or("missing upgraded recovery attempt")?;
    assert_eq!(
        upgraded
            .turn_recovery_cursor(&inbox, &admitted, attempt)
            .await?,
        Some("legacy-page".to_string())
    );
    upgraded
        .advance_turn_recovery_cursor(
            &inbox,
            &admitted,
            attempt,
            Some("legacy-page"),
            Some("after-upgrade"),
        )
        .await?;
    upgraded.close().await;
    let db = fixture_pool(&path).await?;
    let retained: Vec<(i64, Vec<u8>)> = sqlx::query_as(
        "SELECT version, checksum FROM _sqlx_migrations WHERE version <= 20 ORDER BY version",
    )
    .fetch_all(&db)
    .await?;
    assert_eq!(retained, history);
    assert_eq!(
        sqlx::query_scalar::<_, i64>(
            "SELECT COUNT(*) FROM _sqlx_migrations WHERE version = 21 AND success = 1",
        )
        .fetch_one(&db)
        .await?,
        1
    );
    db.close().await;
    Ok(())
}
