use std::error::Error;

use codex_hepta_matrix_protocol::MatrixSyncBatchV2;
use codex_hepta_matrix_protocol::MatrixSyncDecisionV2;
use codex_hepta_matrix_protocol::MatrixSyncMutationBodyV2;
use codex_hepta_matrix_protocol::MatrixSyncMutationV2;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;

use super::*;

type TestResult<T = ()> = Result<T, Box<dyn Error>>;
type HistoryRow = (i64, String, String, bool, Vec<u8>, i64);
type SchemaRow = (String, String, Option<String>);

async fn original_fixture(
    version: i64,
) -> TestResult<(tempfile::TempDir, HeptaAgentLayout, SqlitePool)> {
    let temp = tempfile::tempdir()?;
    let agent = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?;
    let layout = HeptaFleetRoot::parse(temp.path().canonicalize()?)?
        .layout()
        .agent(&agent);
    create_private_directory(layout.matrix_root())?;
    let path = layout.matrix_root().join(MATRIX_DB_FILENAME);
    let pool = SqliteConfig::from_sqlite_home(AbsolutePathBuf::try_from(
        layout.matrix_root().to_path_buf(),
    )?)
    .open_durable_evidence_pool(&path)
    .await?;
    migration_profile::original_profile()?
        .run_to(version, &pool)
        .await?;
    sqlx::query(
        "INSERT INTO matrix_meta (singleton, schema_version, owner_agent_id) VALUES (1, 1, ?)",
    )
    .bind(agent.as_str())
    .execute(&pool)
    .await?;
    Ok((temp, layout, pool))
}

async fn history(pool: &SqlitePool) -> TestResult<Vec<HistoryRow>> {
    Ok(sqlx::query_as(
        "SELECT version, description, installed_on, success, checksum, execution_time
         FROM _sqlx_migrations ORDER BY version",
    )
    .fetch_all(pool)
    .await?)
}

async fn schema(pool: &SqlitePool) -> TestResult<Vec<SchemaRow>> {
    Ok(sqlx::query_as(
        "SELECT name, type, sql FROM sqlite_schema
         WHERE name NOT LIKE 'sqlite_%' ORDER BY name",
    )
    .fetch_all(pool)
    .await?)
}

#[tokio::test]
async fn original_17_and_18_profiles_upgrade_without_rewriting_history_or_evidence() -> TestResult {
    for version in [17, 18] {
        let (_temp, layout, pool) = original_fixture(version).await?;
        let before_history = history(&pool).await?;
        let room = MatrixRoomId::parse("!original-profile:example.test")?;
        let target = MatrixEventId::parse("$original-profile-input")?;
        let mut retained_dispatch = None;
        let mut retained_quarantines = Vec::new();
        let mut retained_checkpoint = None;
        if version == 18 {
            // Construct the old deployed profile using the original migration
            // SQL; these unchanged public operations populate its real rows.
            let old = MatrixDurableStore {
                pool: pool.clone(),
                owner_agent_id: layout.agent_id().clone(),
                path: layout.matrix_root().join(MATRIX_DB_FILENAME),
                config: MatrixDurableConfig::default(),
            };
            old.bind_room(&RoomBindingDraft {
                room_id: room.clone(),
                agent_user_id: MatrixUserId::parse("@agent:example.test")?,
                expected_revision: None,
                generation: 1,
                changed_at_ms: 1,
            })
            .await?;
            old.bind_room_thread(&RoomThreadBindingDraft {
                room_id: room.clone(),
                binding_revision: 1,
                generation: 1,
                project_id: room_project_idempotency_key(layout.agent_id(), &room),
                thread_id: Some("original-profile-thread".to_string()),
                changed_at_ms: 2,
            })
            .await?;
            old.ingest_inbox(&InboxDraft {
                event_id: target.clone(),
                room_id: room.clone(),
                sender: MatrixUserId::parse("@owner:example.test")?,
                event_type: "m.room.message".to_string(),
                payload: b"original profile payload".to_vec(),
                binding_revision: 1,
                generation: 1,
                origin_server_ts_ms: 10,
                received_at_ms: 11,
            })
            .await?;
            let begun = old
                .begin_inbox_dispatch(&target, /*begun_at_ms*/ 12)
                .await?;
            let dispatch = old
                .record_inbox_admitted(&InboxAdmissionDraft {
                    event_id: target.clone(),
                    client_user_message_id: begun.client_user_message_id,
                    project_id: begun.project_id,
                    thread_id: "original-profile-thread".to_string(),
                    queued_submission_id: None,
                    turn_id: "original-profile-turn".to_string(),
                    admitted_at_ms: 13,
                })
                .await?;
            // This is the exact original four-column progress format.
            sqlx::query("INSERT INTO matrix_turn_recovery (event_id, thread_id, turn_id, cursor) VALUES (?, ?, ?, ?)")
                .bind(target.as_str()).bind("original-profile-thread")
                .bind("original-profile-turn").bind("original opaque cursor")
                .execute(&pool).await?;
            old.apply_sync_decision_v2(&MatrixSyncDecisionV2::Commit {
                batch: MatrixSyncBatchV2 {
                    schema_version: 2,
                    operation_id: "original-profile-redaction".to_string(),
                    checkpoint_revision: 1,
                    checkpoint_generation: 1,
                    expected_next_batch: None,
                    next_batch: "original-profile-checkpoint".to_string(),
                    observed_at_ms: 21,
                    mutations: vec![MatrixSyncMutationV2 {
                        source_event_id: MatrixEventId::parse("$original-profile-redaction")?,
                        room_id: room.clone(),
                        sender: MatrixUserId::parse("@owner:example.test")?,
                        transaction_id: None,
                        binding_revision: 1,
                        generation: 1,
                        origin_server_ts_ms: 20,
                        received_at_ms: 21,
                        body: MatrixSyncMutationBodyV2::Redaction {
                            target_event_id: target.clone(),
                        },
                    }],
                },
            })
            .await?;
            retained_dispatch = Some(dispatch);
            retained_quarantines = old.redaction_quarantines(/*limit*/ 10).await?;
            retained_checkpoint = old
                .sync_checkpoint(/*binding_revision*/ 1, /*generation*/ 1)
                .await?;
        }
        pool.close().await;
        let upgraded = MatrixDurableStore::open(&layout, MatrixDurableConfig::default()).await?;
        let after_history = history(upgraded.sqlite_pool()).await?;
        assert_eq!(
            &after_history[..before_history.len()],
            before_history.as_slice()
        );
        assert_eq!(after_history.last().map(|row| row.0), Some(22));
        assert_eq!(
            after_history.len(),
            migration_profile::original_profile()?.iter().len()
        );
        for (row, migration) in after_history
            .iter()
            .zip(migration_profile::original_profile()?.iter())
        {
            assert_eq!(row.0, migration.version);
            assert_eq!(row.4.as_slice(), migration.checksum.as_ref());
            assert!(row.3);
        }
        assert_eq!(
            sqlx::query_scalar::<_, i64>(
                "SELECT COUNT(*) FROM sqlite_schema WHERE name LIKE 'matrix_unquarantined_%'"
            )
            .fetch_one(upgraded.sqlite_pool())
            .await?,
            0,
        );
        assert_eq!(
            upgraded.redaction_quarantines(/*limit*/ 10).await?,
            retained_quarantines
        );
        if version == 18 {
            assert_eq!(upgraded.inbox_dispatch(&target).await?, retained_dispatch);
            assert!(upgraded.inbox(&target).await?.is_none());
            assert_eq!(
                upgraded
                    .sync_checkpoint(/*binding_revision*/ 1, /*generation*/ 1)
                    .await?,
                retained_checkpoint,
            );
            let progress: (String, String, String, String, i64, i64) = sqlx::query_as(
                "SELECT thread_id, turn_id, cursor, cycle_anchor_sha256, cycle_power, cycle_distance
                 FROM matrix_turn_recovery WHERE event_id = ?",
            ).bind(target.as_str()).fetch_one(upgraded.sqlite_pool()).await?;
            assert_eq!(
                progress,
                (
                    "original-profile-thread".to_string(),
                    "original-profile-turn".to_string(),
                    "original opaque cursor".to_string(),
                    "fde3d4b6734352f11ee295c7f5dcfaf78ded628f801acd0ac040ce727e3bcd22".to_string(),
                    1,
                    1,
                )
            );
            assert_eq!(
                upgraded
                    .bind_room(&RoomBindingDraft {
                        room_id: room.clone(),
                        agent_user_id: MatrixUserId::parse("@agent:example.test")?,
                        expected_revision: Some(1),
                        generation: 2,
                        changed_at_ms: 30,
                    })
                    .await,
                Err(MatrixDurableError::AccessDenied)
            );
        }
        upgraded.close().await;
        let reopened = MatrixDurableStore::open(&layout, MatrixDurableConfig::default()).await?;
        assert_eq!(history(reopened.sqlite_pool()).await?, after_history);
        assert_eq!(
            reopened.redaction_quarantines(/*limit*/ 10).await?,
            retained_quarantines
        );
        reopened.close().await;
    }
    Ok(())
}

#[tokio::test]
async fn unknown_mixed_dirty_or_changed_original_profiles_are_rejected_without_repair() -> TestResult
{
    for damage in [
        "checksum17",
        "checksum18",
        "missing16",
        "dirty18",
        "unknown999",
        "view",
        "turn",
    ] {
        let (_temp, layout, pool) = original_fixture(/*version*/ 18).await?;
        // Deliberately damage only this test-owned closed-owner database.
        match damage {
            "checksum17" => {
                sqlx::query(
                    "UPDATE _sqlx_migrations SET checksum = zeroblob(48) WHERE version = 17",
                )
                .execute(&pool)
                .await?;
            }
            "checksum18" => {
                sqlx::query(
                    "UPDATE _sqlx_migrations SET checksum = zeroblob(48) WHERE version = 18",
                )
                .execute(&pool)
                .await?;
            }
            "missing16" => {
                sqlx::query("DELETE FROM _sqlx_migrations WHERE version = 16")
                    .execute(&pool)
                    .await?;
            }
            "dirty18" => {
                sqlx::query("UPDATE _sqlx_migrations SET success = false WHERE version = 18")
                    .execute(&pool)
                    .await?;
            }
            "unknown999" => {
                sqlx::query("INSERT INTO _sqlx_migrations(version, description, success, checksum, execution_time) VALUES (999, 'unrecognized', true, zeroblob(48), 0)")
                    .execute(&pool).await?;
            }
            "view" => {
                sqlx::query("DROP VIEW matrix_visible_inbox_events_v2")
                    .execute(&pool)
                    .await?;
                sqlx::query(
                    "CREATE VIEW matrix_visible_inbox_events_v2 AS SELECT * FROM inbox_events",
                )
                .execute(&pool)
                .await?;
            }
            "turn" => {
                sqlx::query("ALTER TABLE matrix_turn_recovery ADD COLUMN unknown_column INTEGER")
                    .execute(&pool)
                    .await?;
            }
            _ => unreachable!(),
        }
        let before_history = history(&pool).await?;
        let before_schema = schema(&pool).await?;
        pool.close().await;
        let expected = if damage == "checksum17" {
            MatrixDurableError::Unavailable
        } else {
            MatrixDurableError::Corrupt
        };
        assert_eq!(
            MatrixDurableStore::open(&layout, MatrixDurableConfig::default())
                .await
                .err(),
            Some(expected),
        );
        let evidence = SqliteConfig::from_sqlite_home(AbsolutePathBuf::try_from(
            layout.matrix_root().to_path_buf(),
        )?)
        .open_read_only_pool(&layout.matrix_root().join(MATRIX_DB_FILENAME))
        .await?;
        assert_eq!(history(&evidence).await?, before_history);
        assert_eq!(schema(&evidence).await?, before_schema);
        evidence.close().await;
    }
    Ok(())
}

#[tokio::test]
async fn failed_original_profile_upgrade_rolls_back_earlier_steps_and_history() -> TestResult {
    let (_temp, layout, pool) = original_fixture(/*version*/ 18).await?;
    // A conflicting unrecorded object makes the real SQLx CREATE fail after
    // the preceding index-drop step. The outer writer transaction must retain both.
    sqlx::query("CREATE TABLE outbox_unresolved (unexpected TEXT)")
        .execute(&pool)
        .await?;
    let before_history = history(&pool).await?;
    let before_schema = schema(&pool).await?;
    pool.close().await;
    assert_eq!(
        MatrixDurableStore::open(&layout, MatrixDurableConfig::default())
            .await
            .err(),
        Some(MatrixDurableError::Unavailable),
    );
    let evidence = SqliteConfig::from_sqlite_home(AbsolutePathBuf::try_from(
        layout.matrix_root().to_path_buf(),
    )?)
    .open_read_only_pool(&layout.matrix_root().join(MATRIX_DB_FILENAME))
    .await?;
    assert_eq!(history(&evidence).await?, before_history);
    assert_eq!(schema(&evidence).await?, before_schema);
    assert_eq!(
        sqlx::query_scalar::<_, i64>("SELECT COUNT(*) FROM sqlite_schema WHERE type = 'index' AND name = 'outbox_txns_by_message'")
            .fetch_one(&evidence).await?,
        1,
    );
    evidence.close().await;
    Ok(())
}
