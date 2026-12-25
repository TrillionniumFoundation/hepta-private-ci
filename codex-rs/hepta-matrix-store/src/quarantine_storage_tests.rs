use super::verify_storage;
use crate::MatrixDurableError;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn retained_quarantine_rows_must_match_both_source_and_dispatch()
-> Result<(), Box<dyn std::error::Error>> {
    // A small owned relational fixture exercises the startup consistency check.
    // Production schema protections remain unchanged.
    for change in [
        "DELETE FROM matrix_sync_mutations_v2",
        "DELETE FROM inbox_dispatches",
        "UPDATE matrix_sync_mutations_v2 SET mutation_kind = 'timeline'",
        "UPDATE matrix_sync_mutations_v2 SET room_id = '!other:example.test'",
        "UPDATE matrix_sync_mutations_v2 SET binding_revision = 2",
        "UPDATE matrix_sync_mutations_v2 SET generation = 2",
        "UPDATE matrix_sync_mutations_v2 SET tombstone_scope_id = '$other'",
        "UPDATE inbox_dispatches SET room_id = '!other:example.test'",
        "UPDATE inbox_dispatches SET binding_revision = 2",
        "UPDATE inbox_dispatches SET generation = 2",
    ] {
        let temp = tempfile::TempDir::new()?;
        let path = temp.path().join("quarantine-relations.sqlite3");
        let pool = codex_state::SqliteConfig::new_for_testing(
            codex_utils_absolute_path::AbsolutePathBuf::try_from(temp.path())?,
        )
        .open_durable_evidence_pool(&path)
        .await?;
        sqlx::raw_sql(
            "CREATE TABLE matrix_sync_mutations_v2 (
                 source_event_id TEXT, mutation_kind TEXT, room_id TEXT,
                 binding_revision INTEGER, generation INTEGER, tombstone_scope_id TEXT
             );
             CREATE TABLE inbox_dispatches (
                 event_id TEXT, room_id TEXT, binding_revision INTEGER, generation INTEGER
             );
             CREATE TABLE matrix_redaction_quarantines (
                 room_id TEXT, binding_revision INTEGER, generation INTEGER,
                 source_redaction_event_id TEXT, target_event_id TEXT
             );
             INSERT INTO matrix_sync_mutations_v2
                 VALUES ('$redaction', 'redaction', '!room:example.test', 1, 1, '$target');
             INSERT INTO inbox_dispatches VALUES ('$target', '!room:example.test', 1, 1);
             INSERT INTO matrix_redaction_quarantines
                 VALUES ('!room:example.test', 1, 1, '$redaction', '$target');",
        )
        .execute(&pool)
        .await?;
        verify_storage(&pool).await?;
        sqlx::query(change).execute(&pool).await?;
        assert_eq!(
            verify_storage(&pool).await,
            Err(MatrixDurableError::Corrupt)
        );
        pool.close().await;
    }
    Ok(())
}
