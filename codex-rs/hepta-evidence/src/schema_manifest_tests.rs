//! Compare the batch with the original per-object query on a real schema.

use codex_state::SqliteConfig;
use codex_utils_absolute_path::AbsolutePathBuf;
use pretty_assertions::assert_eq;

use super::*;
use crate::HeptaEvidenceStore;

async fn assert_original_schema_selection(pool: &SqlitePool) {
    let batched = read_required_schema_objects(pool)
        .await
        .expect("bounded schema batch");
    let mut expected = Vec::new();
    for spec in REQUIRED_SCHEMA_OBJECTS
        .iter()
        .chain(authbus_recovery_schema::REQUIRED_SCHEMA_OBJECTS)
    {
        // Preserve the exact original query, including its unordered first row
        // when a table and a trigger have the same name.
        let selected = sqlx::query(
            "SELECT type AS object_type, tbl_name, sql
             FROM sqlite_schema WHERE name = ?",
        )
        .bind(spec.name)
        .fetch_optional(pool)
        .await
        .expect("original per-object lookup")
        .map(|row| {
            (
                row.get::<String, _>("object_type"),
                row.get::<String, _>("tbl_name"),
                row.get::<Option<String>, _>("sql"),
            )
        });
        expected.push(selected);
    }
    let actual = batched
        .iter()
        .map(|row| {
            row.get::<Option<i64>, _>("schema_rowid").map(|_| {
                (
                    row.get::<String, _>("object_type"),
                    row.get::<String, _>("tbl_name"),
                    row.get::<Option<String>, _>("sql"),
                )
            })
        })
        .collect::<Vec<_>>();
    // Whole-vector equality checks both fixed required order and the result
    // bound, rather than silently truncating an oversized result with zip.
    assert_eq!(actual, expected);
}

#[tokio::test]
async fn batched_manifest_preserves_first_match_missing_and_wrong_class() {
    let temp = tempfile::tempdir().expect("schema selection directory");
    let sqlite = SqliteConfig::new_for_testing(
        AbsolutePathBuf::try_from(temp.path().to_path_buf()).expect("absolute fixture path"),
    );
    let store = HeptaEvidenceStore::open(&sqlite)
        .await
        .expect("actual migrated evidence schema");
    assert_original_schema_selection(&store.pool).await;

    sqlx::raw_sql(
        "CREATE TRIGGER authbus_outbox AFTER INSERT ON governance_decisions BEGIN SELECT 1; END;
         CREATE INDEX schema_batch_extra_index ON governance_decisions(decision_id);",
    )
    .execute(&store.pool)
    .await
    .expect("legal extra objects including a same-name trigger");
    let same_name: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM sqlite_schema WHERE name = 'authbus_outbox'")
            .fetch_one(&store.pool)
            .await
            .expect("actual duplicate name");
    assert_eq!(same_name, 2);
    assert_original_schema_selection(&store.pool).await;
    verify_schema_manifest(&store.pool)
        .await
        .expect("retain the required-only schema checks with extra objects");

    sqlx::query("DROP TRIGGER authbus_time_floor_delete_forbidden")
        .execute(&store.pool)
        .await
        .expect("remove a required recovery object");
    assert_original_schema_selection(&store.pool).await;
    assert!(matches!(
        verify_schema_manifest(&store.pool).await,
        Err(EvidenceError::Corrupt(message))
            if message == "required SQLite schema object authbus_time_floor_delete_forbidden is missing"
    ));

    sqlx::query("CREATE VIEW authbus_time_floor_delete_forbidden AS SELECT 1 AS value")
        .execute(&store.pool)
        .await
        .expect("same required name with the wrong definition class");
    assert_original_schema_selection(&store.pool).await;
    assert!(matches!(
        verify_schema_manifest(&store.pool).await,
        Err(EvidenceError::Corrupt(message))
            if message == "required SQLite schema object authbus_time_floor_delete_forbidden has an invalid definition"
    ));
    store.close().await;
}
