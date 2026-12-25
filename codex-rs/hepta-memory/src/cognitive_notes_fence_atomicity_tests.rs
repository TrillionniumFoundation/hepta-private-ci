//! Migration 22 retains the real migration-21 RESTRICT graph and receipt rows.
//! The SQL fixture is structural; it is not an authenticated product journal.

use super::*;
use pretty_assertions::assert_eq;

async fn version21_pool(owner: &AgentId, agent_layout: &HeptaAgentLayout) -> SqlitePool {
    let pool = legacy_pool_with_restrict_children(owner, agent_layout).await;
    MIGRATOR.run_to(/*target*/ 21, &pool).await.unwrap();
    assert_eq!(migration_ledger(&pool).await.len(), 21);
    sqlx::query(
        "INSERT INTO cognitive_local_events (
             lease_id, event_sequence, event_id, occurrence_key, owner_agent_id,
             generation, fencing_token, event_kind, payload_json, payload_sha256,
             previous_sha256, event_sha256, recorded_at_unix_seconds
         ) SELECT lease_id, 3, 'retirement-ack', occurrence_key, owner_agent_id,
             generation, fencing_token, 'retirement_acknowledged',
             '{\"fixture\":\"retained migration-21 ACK\"}', printf('%064d', 12),
             event_sha256, printf('%064d', 13), 3
           FROM cognitive_local_events WHERE event_id = 'dispatch'",
    )
    .execute(&pool)
    .await
    .unwrap();
    assert!(matches!(
        verify_migration_ledger(&pool).await,
        Err(CognitiveStoreError::Corrupt(reason))
            if reason == "cognitive migration ledger is incomplete or has unknown entries"
    ));
    assert_settled_foreign_keys(&pool).await;
    pool
}

async fn foreign_key_graph(pool: &SqlitePool) -> Vec<(String, Vec<String>)> {
    let mut result = Vec::new();
    for table in TABLES {
        let rows: Vec<String> = sqlx::query_scalar(
            r#"SELECT json_array(id, seq, "table", "from", "to", on_update, on_delete, "match")
               FROM pragma_foreign_key_list(?) ORDER BY id, seq"#,
        )
        .bind(*table)
        .fetch_all(pool)
        .await
        .unwrap();
        result.push(((*table).to_owned(), rows));
    }
    result
}

async fn assert_no_fence_guard(pool: &SqlitePool) {
    assert_settled_foreign_keys(pool).await;
    let guard: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM sqlite_temp_schema
         WHERE name = 'notes_fence_migration_fk_guard'",
    )
    .fetch_one(pool)
    .await
    .unwrap();
    assert_eq!(guard, 0);
}

#[tokio::test]
async fn notes_fence_migration_preserves_v21_ack_rows_restrict_children_and_schema_objects() {
    let temp = tempfile::tempdir().unwrap();
    let owner = agent_id(/*suffix*/ 237);
    let agent_layout = layout(&temp, &owner);
    let pool = version21_pool(&owner, &agent_layout).await;
    let rows = retained_rows(&pool).await;
    let ledger = migration_ledger(&pool).await;
    let schema = schema_inventory(&pool).await;
    let foreign_keys = foreign_key_graph(&pool).await;
    let columns: Vec<String> = sqlx::query_scalar(
        "SELECT name FROM pragma_table_info('cognitive_local_events') ORDER BY cid",
    )
    .fetch_all(&pool)
    .await
    .unwrap();
    assert_eq!(columns.len(), 13);
    let event_objects = schema
        .iter()
        .filter(|row| row.2 == "cognitive_local_events" && row.0 != "table")
        .cloned()
        .collect::<Vec<_>>();
    // SQLite also reports the PRIMARY KEY and UNIQUE autoindexes. Verify
    // the three explicitly declared index identities instead of counting those
    // implicit constraint indexes as additional named migration objects.
    let mut explicit_indexes = event_objects
        .iter()
        .filter(|row| row.0 == "index" && row.3.is_some())
        .map(|row| row.1.as_str())
        .collect::<Vec<_>>();
    explicit_indexes.sort_unstable();
    assert_eq!(
        explicit_indexes,
        [
            "cognitive_local_events_admission_occurrence",
            "cognitive_local_events_owner_lookup",
            "cognitive_local_events_transition_kind",
        ]
    );
    assert_eq!(
        event_objects
            .iter()
            .filter(|row| row.0 == "trigger")
            .count(),
        2
    );

    let mut transaction = pool.begin_with("BEGIN IMMEDIATE").await.unwrap();
    MIGRATOR
        .run_direct(/*target*/ None, &mut *transaction, /*skip*/ false)
        .await
        .unwrap();
    transaction.commit().await.unwrap();
    assert_eq!(retained_rows(&pool).await, rows);
    assert_eq!(foreign_key_graph(&pool).await, foreign_keys);
    assert_complete_compiled_ledger(&pool).await;
    assert_eq!(&migration_ledger(&pool).await[..21], ledger.as_slice());
    let after_columns: Vec<String> = sqlx::query_scalar(
        "SELECT name FROM pragma_table_info('cognitive_local_events') ORDER BY cid",
    )
    .fetch_all(&pool)
    .await
    .unwrap();
    assert_eq!(after_columns, columns);
    let after_schema = schema_inventory(&pool).await;
    let after_objects = after_schema
        .iter()
        .filter(|row| row.2 == "cognitive_local_events" && row.0 != "table")
        .cloned()
        .collect::<Vec<_>>();
    assert_eq!(after_objects, event_objects);
    let unchanged = |entries: &Vec<(String, String, String, Option<String>)>| {
        entries
            .iter()
            .filter(|row| row.0 != "table" || row.1 != "cognitive_local_events")
            .filter(|row| {
                row.1 != "cognitive_operation_pre_boundary_rejections_no_replace"
                    && row.2 != "replay_grant_effect_v1"
            })
            .cloned()
            .collect::<Vec<_>>()
    };
    assert_eq!(unchanged(&after_schema), unchanged(&schema));
    // Only these exact append-only objects are new after the historical cut.
    let mut added = after_schema
        .iter()
        .filter(|row| {
            row.1 == "cognitive_operation_pre_boundary_rejections_no_replace"
                || row.2 == "replay_grant_effect_v1"
        })
        .map(|row| (row.0.as_str(), row.1.as_str()))
        .collect::<Vec<_>>();
    added.sort_unstable();
    assert_eq!(
        added,
        [
            ("index", "sqlite_autoindex_replay_grant_effect_v1_1"),
            ("index", "sqlite_autoindex_replay_grant_effect_v1_2"),
            ("table", "replay_grant_effect_v1"),
            (
                "trigger",
                "cognitive_operation_pre_boundary_rejections_no_replace"
            ),
            ("trigger", "replay_grant_effect_v1_no_delete"),
            ("trigger", "replay_grant_effect_v1_no_replace"),
            ("trigger", "replay_grant_effect_v1_no_update"),
        ]
    );

    let definition = after_schema
        .iter()
        .find(|row| row.0 == "table" && row.1 == "cognitive_local_events")
        .unwrap()
        .3
        .as_ref()
        .unwrap();
    assert!(definition.contains("'retirement_acknowledged'"));
    assert!(definition.contains("'notes_fence_excluded'"));
    assert_no_fence_guard(&pool).await;

    for sql in [
        "DELETE FROM cognitive_local_events WHERE event_id = 'retirement-ack'",
        "UPDATE cognitive_local_events SET payload_json = '{}' WHERE event_id = 'retirement-ack'",
    ] {
        let error = sqlx::query(sql).execute(&pool).await.unwrap_err();
        assert!(error.to_string().contains("local events are immutable"));
    }
    let orphan = sqlx::query(
        "INSERT INTO cognitive_operation_pre_boundary_rejections (
             operation_id, entered_claim_sha256, settled_claim_sha256,
             dispatch_event_id, lease_id, proof_json, proof_sha256, recorded_at_unix_ms
         ) VALUES ('operation', printf('%064d', 20), printf('%064d', 21),
             'absent', 'migration-lease', '{}', printf('%064d', 22), 4)",
    )
    .execute(&pool)
    .await
    .unwrap_err();
    assert!(orphan.to_string().contains("FOREIGN KEY constraint failed"));
    assert_eq!(retained_rows(&pool).await, rows);

    // Only the finite new SQL kind is probed. Roll it back: it is not an
    // authenticated Notes settlement and must not become product evidence.
    let mut probe = pool.begin_with("BEGIN IMMEDIATE").await.unwrap();
    sqlx::query(
        "INSERT INTO cognitive_local_events (
             lease_id, event_sequence, event_id, occurrence_key, owner_agent_id,
             generation, fencing_token, event_kind, payload_json, payload_sha256,
             previous_sha256, event_sha256, recorded_at_unix_seconds
         ) SELECT lease_id, 4, 'fence-kind-probe', occurrence_key, owner_agent_id,
             generation, fencing_token, 'notes_fence_excluded', '{}', printf('%064d', 14),
             event_sha256, printf('%064d', 15), 4
           FROM cognitive_local_events WHERE event_id = 'retirement-ack'",
    )
    .execute(&mut *probe)
    .await
    .unwrap();
    probe.rollback().await.unwrap();
    assert_eq!(retained_rows(&pool).await, rows);
    assert_no_fence_guard(&pool).await;
    pool.close().await;
}

#[tokio::test]
async fn notes_fence_migration_late_ledger_failure_rolls_back_v21_rows_schema_and_foreign_keys() {
    let temp = tempfile::tempdir().unwrap();
    let owner = agent_id(/*suffix*/ 238);
    let agent_layout = layout(&temp, &owner);
    let pool = version21_pool(&owner, &agent_layout).await;
    sqlx::raw_sql(
        "CREATE TRIGGER notes_fixture_fail_v22 BEFORE INSERT ON _sqlx_migrations
         WHEN NEW.version = 22
         BEGIN SELECT RAISE(ABORT, 'notes fixture late migration failure'); END;",
    )
    .execute(&pool)
    .await
    .unwrap();
    let rows = retained_rows(&pool).await;
    let ledger = migration_ledger(&pool).await;
    let schema = schema_inventory(&pool).await;
    let foreign_keys = foreign_key_graph(&pool).await;
    let mut transaction = pool.begin_with("BEGIN IMMEDIATE").await.unwrap();
    let error = MIGRATOR
        .run_direct(/*target*/ None, &mut *transaction, /*skip*/ false)
        .await
        .unwrap_err();
    assert!(
        error
            .to_string()
            .contains("notes fixture late migration failure")
    );
    transaction.rollback().await.unwrap();
    assert_eq!(retained_rows(&pool).await, rows);
    assert_eq!(migration_ledger(&pool).await, ledger);
    assert_eq!(schema_inventory(&pool).await, schema);
    assert_eq!(foreign_key_graph(&pool).await, foreign_keys);
    assert_no_fence_guard(&pool).await;

    sqlx::query("DROP TRIGGER notes_fixture_fail_v22")
        .execute(&pool)
        .await
        .unwrap();
    let mut transaction = pool.begin_with("BEGIN IMMEDIATE").await.unwrap();
    MIGRATOR
        .run_direct(/*target*/ None, &mut *transaction, /*skip*/ false)
        .await
        .unwrap();
    transaction.commit().await.unwrap();
    assert_eq!(retained_rows(&pool).await, rows);
    assert_eq!(foreign_key_graph(&pool).await, foreign_keys);
    assert_eq!(&migration_ledger(&pool).await[..21], ledger.as_slice());
    assert_complete_compiled_ledger(&pool).await;
    assert_no_fence_guard(&pool).await;
    pool.close().await;
}
