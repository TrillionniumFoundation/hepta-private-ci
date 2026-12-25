//! SQL migration fixtures exercise actual RESTRICT relationships and byte
//! preservation. These structurally valid rows are not authenticated product
//! journal proofs and are never passed off as accepted recovery evidence.
use super::*;
use pretty_assertions::assert_eq;

const TABLES: &[&str] = &[
    "cognitive_local_leases",
    "cognitive_local_events",
    "cognitive_local_outbox",
    "cognitive_operation_ledger",
    "cognitive_operation_dispatch_claims",
    "cognitive_operation_pre_boundary_rejections",
];

async fn retained_rows(pool: &SqlitePool) -> Vec<(String, Vec<String>)> {
    let mut snapshot = Vec::new();
    for table in TABLES {
        let columns: Vec<String> =
            sqlx::query_scalar("SELECT name FROM pragma_table_info(?) ORDER BY cid")
                .bind(*table)
                .fetch_all(pool)
                .await
                .unwrap();
        let expressions = columns
            .iter()
            .map(|column| format!("quote(\"{}\")", column.replace('"', "\"\"")))
            .collect::<Vec<_>>()
            .join(", ");
        // Table names are the closed TABLES list above. Column identifiers
        // come from this fixture schema and retain the same double-quote escaping.
        let mut query = sqlx::QueryBuilder::<sqlx::Sqlite>::new("SELECT json_array(");
        query
            .push(expressions)
            .push(") AS original FROM ")
            .push(*table)
            .push(" ORDER BY original");
        let rows: Vec<String> = query.build_query_scalar().fetch_all(pool).await.unwrap();
        assert!(!rows.is_empty(), "the legacy fixture must exercise {table}");
        snapshot.push(((*table).to_owned(), rows));
    }
    snapshot
}

async fn legacy_pool_with_restrict_children(
    owner: &AgentId,
    layout: &HeptaAgentLayout,
) -> SqlitePool {
    let pool = open_v2_test_pool(layout).await.unwrap();
    MIGRATOR.run_to(/*target*/ 20, &pool).await.unwrap();
    assert_eq!(migration_ledger(&pool).await.len(), 20);
    // A legacy ledger remains incomplete under the new compiled migration set.
    // Recovery verification must reject it instead of silently migrating it.
    assert!(matches!(
        verify_migration_ledger(&pool).await,
        Err(CognitiveStoreError::Corrupt(reason))
            if reason == "cognitive migration ledger is incomplete or has unknown entries"
    ));
    // Every original child relationship is enforced while inserting this
    // fixture. No FK/trigger flag is disabled and no existing row is rewritten.
    let statements: &[(&'static str, bool)] = &[
        (
            r#"INSERT INTO cognitive_local_leases (
 lease_id, lease_sequence, owner_agent_id, generation, fencing_token, state,
 previous_sha256, lease_sha256, recorded_at_unix_seconds,
 authority_epoch, owner_epoch, lease_expires_at_unix_seconds
) VALUES ('migration-lease', 1, ?1, 1, 'fixture-token', 'active',
 lower(hex(zeroblob(32))), printf('%064d', 1), 1, 1, 1, 4000000000)"#,
            true,
        ),
        (
            r#"INSERT INTO cognitive_local_events (
 lease_id, event_sequence, event_id, occurrence_key, owner_agent_id, generation,
 fencing_token, event_kind, payload_json, payload_sha256, previous_sha256,
 event_sha256, recorded_at_unix_seconds
) VALUES ('migration-lease', 1, 'admission', 'operation', ?1, 1,
 'fixture-token', 'admitted', '{"value":"retained original bytes"}',
 printf('%064d', 2), lower(hex(zeroblob(32))), printf('%064d', 3), 1)"#,
            true,
        ),
        (
            r#"INSERT INTO cognitive_local_events (
 lease_id, event_sequence, event_id, occurrence_key, owner_agent_id, generation,
 fencing_token, event_kind, payload_json, payload_sha256, previous_sha256,
 event_sha256, recorded_at_unix_seconds
) VALUES ('migration-lease', 2, 'dispatch', 'operation', ?1, 1,
 'fixture-token', 'indeterminate', '{"reason":"retained dispatch"}',
 printf('%064d', 4), printf('%064d', 3), printf('%064d', 5), 2)"#,
            true,
        ),
        (
            r#"INSERT INTO cognitive_local_outbox (
 lease_id, outbox_sequence, outbox_id, event_id, occurrence_key, owner_agent_id,
 generation, fencing_token, topic, payload_json, payload_sha256, previous_sha256,
 outbox_sha256, dispatch_state, recorded_at_unix_seconds
) VALUES ('migration-lease', 1, 'outbox', 'admission', 'operation', ?1,
 1, 'fixture-token', 'fixture', '{"value":"retained original bytes"}',
 printf('%064d', 2), lower(hex(zeroblob(32))), printf('%064d', 6), 'queued', 1)"#,
            true,
        ),
        (
            r#"INSERT INTO cognitive_operation_ledger (
 operation_id, semantic_sha256, subject_id, destination_id, payload_sha256,
 scope_sha256, policy_generation, lease_id, event_id, outbox_id, owner_agent_id,
 generation, fencing_token, authority_epoch, owner_epoch, prepared_at_unix_seconds
) VALUES ('operation', printf('%064d', 7), ?1, 'migration:fixture',
 printf('%064d', 2), printf('%064d', 8), 1, 'migration-lease', 'admission', 'outbox',
 ?1, 1, 'fixture-token', 1, 1, 1)"#,
            true,
        ),
        (
            r#"INSERT INTO cognitive_operation_dispatch_claims (
 operation_id, claim_sequence, attempt, owner_generation, fencing_token, claim_state,
 lease_expires_at_unix_ms, next_eligible_at_unix_ms, previous_sha256, claim_sha256,
 recorded_at_unix_ms
) VALUES ('operation', 1, 1, 1, 'fixture-token', 'entered', 30000, 30000,
 lower(hex(zeroblob(32))), printf('%064d', 9), 1)"#,
            false,
        ),
        (
            r#"INSERT INTO cognitive_operation_dispatch_claims (
 operation_id, claim_sequence, attempt, owner_generation, fencing_token, claim_state,
 lease_expires_at_unix_ms, next_eligible_at_unix_ms, previous_sha256, claim_sha256,
 recorded_at_unix_ms
) VALUES ('operation', 2, 1, 1, 'fixture-token', 'settled', 30000, 30000,
 printf('%064d', 9), printf('%064d', 10), 2)"#,
            false,
        ),
        (
            r#"INSERT INTO cognitive_operation_pre_boundary_rejections (
 operation_id, entered_claim_sha256, settled_claim_sha256, dispatch_event_id,
 lease_id, proof_json, proof_sha256, recorded_at_unix_ms
) VALUES ('operation', printf('%064d', 9), printf('%064d', 10), 'dispatch',
 'migration-lease', '{"fixture":"retained prior rejection"}', printf('%064d', 11), 2)"#,
            false,
        ),
    ];
    for &(statement, has_owner) in statements {
        let query = sqlx::query(statement);
        let query = if has_owner {
            query.bind(owner.as_str())
        } else {
            query
        };
        query.execute(&pool).await.unwrap();
    }
    assert_evidence_pragmas(&pool).await;
    pool
}

async fn assert_settled_foreign_keys(pool: &SqlitePool) {
    let violations: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM pragma_foreign_key_check")
        .fetch_one(pool)
        .await
        .unwrap();
    assert_eq!(violations, 0);
    let deferred: i64 = sqlx::query_scalar("PRAGMA defer_foreign_keys")
        .fetch_one(pool)
        .await
        .unwrap();
    assert_eq!(deferred, 0);
    let guard: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM sqlite_temp_schema
         WHERE name = 'retirement_ack_migration_fk_guard'",
    )
    .fetch_one(pool)
    .await
    .unwrap();
    assert_eq!(guard, 0);
    assert_evidence_pragmas(pool).await;
}

#[tokio::test]
async fn retirement_migration_preserves_existing_restrict_children_and_immutable_rows() {
    let temp = tempfile::tempdir().unwrap();
    let owner = agent_id(/*suffix*/ 233);
    let agent_layout = layout(&temp, &owner);
    let pool = legacy_pool_with_restrict_children(&owner, &agent_layout).await;
    let rows = retained_rows(&pool).await;
    let ledger = migration_ledger(&pool).await;
    let schema = schema_inventory(&pool).await;
    let mut transaction = pool.begin_with("BEGIN IMMEDIATE").await.unwrap();
    MIGRATOR
        .run_direct(/*target*/ None, &mut *transaction, /*skip*/ false)
        .await
        .unwrap();
    transaction.commit().await.unwrap();
    assert_eq!(retained_rows(&pool).await, rows);
    assert_complete_compiled_ledger(&pool).await;
    assert_eq!(&migration_ledger(&pool).await[..20], ledger.as_slice());
    let next_schema = schema_inventory(&pool).await;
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
    assert_eq!(unchanged(&next_schema), unchanged(&schema));
    // Only these exact append-only objects are new after the historical cut.
    let mut added = next_schema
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

    let event_definition = next_schema
        .iter()
        .find(|row| row.0 == "table" && row.1 == "cognitive_local_events")
        .unwrap()
        .3
        .as_ref()
        .unwrap();
    assert!(event_definition.contains("'retirement_acknowledged'"));
    assert_settled_foreign_keys(&pool).await;

    let delete = sqlx::query("DELETE FROM cognitive_local_events WHERE event_id = 'admission'")
        .execute(&pool)
        .await
        .unwrap_err();
    assert!(delete.to_string().contains("local events are immutable"));
    let update = sqlx::query(
        "UPDATE cognitive_local_events SET payload_json = '{}' WHERE event_id = 'admission'",
    )
    .execute(&pool)
    .await
    .unwrap_err();
    assert!(update.to_string().contains("local events are immutable"));
    let orphan = sqlx::query(
        "INSERT INTO cognitive_operation_pre_boundary_rejections
         (operation_id, entered_claim_sha256, settled_claim_sha256, dispatch_event_id,
          lease_id, proof_json, proof_sha256, recorded_at_unix_ms)
         VALUES ('operation', printf('%064d', 12), printf('%064d', 13), 'absent',
          'migration-lease', '{}', printf('%064d', 14), 3)",
    )
    .execute(&pool)
    .await
    .unwrap_err();
    assert!(orphan.to_string().contains("FOREIGN KEY constraint failed"));
    assert_eq!(retained_rows(&pool).await, rows);
    pool.close().await;
}

#[tokio::test]
async fn retirement_migration_late_ledger_failure_preserves_all_prior_rows_and_schema() {
    let temp = tempfile::tempdir().unwrap();
    let owner = agent_id(/*suffix*/ 234);
    let agent_layout = layout(&temp, &owner);
    let pool = legacy_pool_with_restrict_children(&owner, &agent_layout).await;
    sqlx::raw_sql(
        "CREATE TRIGGER retirement_fixture_fail_v21 BEFORE INSERT ON _sqlx_migrations
         WHEN NEW.version = 21
         BEGIN SELECT RAISE(ABORT, 'retirement fixture late migration failure'); END;",
    )
    .execute(&pool)
    .await
    .unwrap();
    let rows = retained_rows(&pool).await;
    let ledger = migration_ledger(&pool).await;
    let schema = schema_inventory(&pool).await;
    let mut transaction = pool.begin_with("BEGIN IMMEDIATE").await.unwrap();
    let failed = MIGRATOR
        .run_direct(/*target*/ None, &mut *transaction, /*skip*/ false)
        .await
        .unwrap_err();
    assert!(
        failed
            .to_string()
            .contains("retirement fixture late migration failure")
    );
    transaction.rollback().await.unwrap();
    assert_eq!(retained_rows(&pool).await, rows);
    assert_eq!(migration_ledger(&pool).await, ledger);
    assert_eq!(schema_inventory(&pool).await, schema);
    assert_settled_foreign_keys(&pool).await;
    sqlx::query("DROP TRIGGER retirement_fixture_fail_v21")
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
    assert_complete_compiled_ledger(&pool).await;
    assert_settled_foreign_keys(&pool).await;
    pool.close().await;
}

#[path = "cognitive_notes_fence_atomicity_tests.rs"]
mod notes_fence_tests;
