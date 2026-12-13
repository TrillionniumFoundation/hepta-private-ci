//! Real private SQLite migration fixtures. Metadata rows deliberately contain
//! no publication artifact and cannot establish a signed commit or payload use.

use codex_hepta_types::Digest32;
use codex_state::SqliteConfig;
use sqlx::SqlitePool;
use tempfile::TempDir;

use super::migrate;
use super::next_cursor;
use crate::durable_v2::CompactionCoordinatorErrorV2;
use crate::durable_v2::DurableCompactionError;

// Exact original four-object, eight-column recovery schema. New scan objects
// are absent from the legacy image; migration must preserve every old field.
const LEGACY_RECOVERY_SCHEMA: &str = r#"CREATE TABLE IF NOT EXISTS compaction_admission_recovery_v3 (
    owner_id TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    checkpoint_digest TEXT NOT NULL CHECK (length(checkpoint_digest) = 64),
    recovery_state TEXT NOT NULL CHECK (
        recovery_state IN (
            'no-artifact',
            'committed-unfinalized',
            'indeterminate',
            'terminal-failure',
            'quarantined',
            'committed'
        )
    ),
    observed_publication_digest TEXT CHECK (
        observed_publication_digest IS NULL OR length(observed_publication_digest) = 64
    ),
    detail_digest TEXT NOT NULL CHECK (length(detail_digest) = 64),
    observation_revision INTEGER NOT NULL CHECK (observation_revision > 0),
    observed_at_unix_seconds INTEGER NOT NULL CHECK (observed_at_unix_seconds >= 0),
    PRIMARY KEY (owner_id, idempotency_key),
    FOREIGN KEY (owner_id, idempotency_key)
      REFERENCES compaction_publication_admissions_v2(owner_id, idempotency_key)
      ON DELETE RESTRICT
) WITHOUT ROWID;

CREATE INDEX IF NOT EXISTS compaction_admission_recovery_state_v3
  ON compaction_admission_recovery_v3(
      owner_id, recovery_state, observed_at_unix_seconds, idempotency_key
  );

CREATE TRIGGER IF NOT EXISTS compaction_admission_recovery_identity_v3
BEFORE UPDATE ON compaction_admission_recovery_v3
WHEN NEW.owner_id != OLD.owner_id
 OR NEW.idempotency_key != OLD.idempotency_key
 OR NEW.checkpoint_digest != OLD.checkpoint_digest
 OR NEW.observation_revision <= OLD.observation_revision
BEGIN
    SELECT RAISE(ABORT, 'compaction admission recovery identity/revision is invalid');
END;

CREATE TRIGGER IF NOT EXISTS compaction_admission_recovery_no_delete_v3
BEFORE DELETE ON compaction_admission_recovery_v3 BEGIN
    SELECT RAISE(ABORT, 'compaction admission recovery history is append-only');
END;

"#;

struct SchemaFixture {
    _directory: TempDir,
    pool: SqlitePool,
}
impl SchemaFixture {
    async fn new() -> Self {
        let directory = TempDir::new().expect("private migration directory");
        let config = SqliteConfig::new_for_testing(
            directory
                .path()
                .try_into()
                .expect("absolute private directory"),
        );
        let pool = config
            .open_durable_evidence_pool(&directory.path().join("metadata.db"))
            .await
            .expect("real FULL metadata pool");
        let mut transaction = pool
            .begin_with("BEGIN IMMEDIATE")
            .await
            .expect("schema transaction");
        sqlx::raw_sql(super::super::FENCE_SCHEMA)
            .execute(&mut *transaction)
            .await
            .expect("original admission schema");
        transaction.commit().await.expect("persist original schema");
        Self {
            _directory: directory,
            pool,
        }
    }
    async fn seed_original(&self, owner: &str, key: &str, reserved_at: i64) {
        let digest = Digest32::of_bytes(key.as_bytes()).to_string();
        sqlx::query(
            "INSERT INTO compaction_publication_admissions_v2
             (owner_id, idempotency_key, request_digest, archive_digest, checkpoint_digest,
              root_key_digest, manifest_digest, publication_digest, state,
              retain_source_until_unix_seconds, reserved_at_unix_seconds,
              committed_at_unix_seconds, released_at_unix_seconds)
             VALUES (?, ?, ?, ?, ?, ?, ?, NULL, 'reserved', 1800000500, ?, NULL, NULL)",
        )
        .bind(owner)
        .bind(key)
        .bind(&digest)
        .bind(&digest)
        .bind(&digest)
        .bind(&digest)
        .bind(&digest)
        .bind(reserved_at)
        .execute(&self.pool)
        .await
        .expect("original key");
    }
    async fn install_legacy(&self) {
        sqlx::raw_sql(LEGACY_RECOVERY_SCHEMA)
            .execute(&self.pool)
            .await
            .expect("legacy schema");
    }
    async fn migrate_once(&self) -> Result<(), CompactionCoordinatorErrorV2> {
        let mut transaction = self
            .pool
            .begin_with("BEGIN IMMEDIATE")
            .await
            .expect("migration lock");
        match migrate(&mut transaction).await {
            Ok(()) => {
                transaction.commit().await.expect("migration commit");
                Ok(())
            }
            Err(error) => {
                transaction.rollback().await.expect("migration rollback");
                Err(error)
            }
        }
    }
}
type RecoveryImage = (
    String,
    String,
    String,
    String,
    Option<String>,
    String,
    i64,
    i64,
);

#[tokio::test]
async fn legacy_eight_columns_and_original_admissions_survive_exact_schema_migration() {
    let fixture = SchemaFixture::new().await;
    fixture
        .seed_original("owner:legacy", "key:later", /*reserved_at*/ 20)
        .await;
    fixture
        .seed_original("owner:legacy", "key:earlier", /*reserved_at*/ 10)
        .await;
    fixture.install_legacy().await;
    sqlx::query(
        "INSERT INTO compaction_admission_recovery_v3
         (owner_id, idempotency_key, checkpoint_digest, recovery_state,
          observed_publication_digest, detail_digest, observation_revision, observed_at_unix_seconds)
         VALUES ('owner:legacy', 'key:earlier', ?, 'quarantined', ?, ?, 19, 23)",
    ).bind(Digest32::of_bytes(b"key:earlier").to_string())
        .bind(Digest32::of_bytes(b"historical observed publication").to_string())
        .bind(Digest32::of_bytes(b"historical reason").to_string())
        .execute(&fixture.pool).await.expect("complete legacy image");
    let before: RecoveryImage = sqlx::query_as(
        "SELECT owner_id, idempotency_key, checkpoint_digest, recovery_state,
                observed_publication_digest, detail_digest, observation_revision, observed_at_unix_seconds
         FROM compaction_admission_recovery_v3",
    ).fetch_one(&fixture.pool).await.expect("all eight old columns");
    let original: Vec<(String, i64, Option<i64>)> = sqlx::query_as(
        "SELECT idempotency_key, reserved_at_unix_seconds, committed_at_unix_seconds
         FROM compaction_publication_admissions_v2 ORDER BY idempotency_key",
    )
    .fetch_all(&fixture.pool)
    .await
    .expect("original times");
    fixture.migrate_once().await.expect("supported old schema");
    fixture.migrate_once().await.expect("idempotent reopen");
    let after: RecoveryImage = sqlx::query_as(
        "SELECT owner_id, idempotency_key, checkpoint_digest, recovery_state,
                observed_publication_digest, detail_digest, observation_revision, observed_at_unix_seconds
         FROM compaction_admission_recovery_v3",
    ).fetch_one(&fixture.pool).await.expect("same eight columns");
    assert_eq!(after, before);
    let current: Vec<(String, i64, Option<i64>)> = sqlx::query_as(
        "SELECT idempotency_key, reserved_at_unix_seconds, committed_at_unix_seconds
         FROM compaction_publication_admissions_v2 ORDER BY idempotency_key",
    )
    .fetch_all(&fixture.pool)
    .await
    .expect("same original times");
    assert_eq!(current, original);
    let order: Vec<String> = sqlx::query_scalar(
        "SELECT idempotency_key FROM compaction_admission_sequence_v4 ORDER BY sequence",
    )
    .fetch_all(&fixture.pool)
    .await
    .expect("one-time stable order");
    assert_eq!(
        order,
        vec!["key:earlier".to_string(), "key:later".to_string()]
    );
}

#[tokio::test]
async fn partial_and_unknown_complete_schema_are_rejected_atomically() {
    let partial = SchemaFixture::new().await;
    sqlx::query("CREATE TABLE compaction_admission_scan_v4 (unexpected TEXT)")
        .execute(&partial.pool)
        .await
        .expect("partial persisted image");
    assert!(matches!(
        partial.migrate_once().await,
        Err(CompactionCoordinatorErrorV2::Durable(
            DurableCompactionError::Corrupt(_)
        )),
    ));
    let names: Vec<String> = sqlx::query_scalar(
        "SELECT name FROM sqlite_schema WHERE name LIKE 'compaction_admission_%_v4' ORDER BY name",
    )
    .fetch_all(&partial.pool)
    .await
    .expect("partial image untouched");
    assert_eq!(names, vec!["compaction_admission_scan_v4".to_string()]);

    let unknown = SchemaFixture::new().await;
    unknown.install_legacy().await;
    sqlx::raw_sql(
        "DROP INDEX compaction_admission_recovery_state_v3;
         CREATE INDEX compaction_admission_recovery_state_v3
           ON compaction_admission_recovery_v3(owner_id, idempotency_key);",
    )
    .execute(&unknown.pool)
    .await
    .expect("unknown legacy index definition");
    assert!(matches!(
        unknown.migrate_once().await,
        Err(CompactionCoordinatorErrorV2::Durable(
            DurableCompactionError::Corrupt(_)
        )),
    ));
    let added: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM sqlite_schema WHERE name LIKE 'compaction_admission_%_v4'",
    )
    .fetch_one(&unknown.pool)
    .await
    .expect("new schema rolled back");
    assert_eq!(added, 0);
}

#[tokio::test]
async fn missing_and_orphan_sequence_rows_are_rejected_on_reopen() {
    let missing = SchemaFixture::new().await;
    missing
        .seed_original("owner:missing", "key:original", /*reserved_at*/ 10)
        .await;
    missing
        .migrate_once()
        .await
        .expect("supported initial image");
    sqlx::raw_sql(
        "DROP TRIGGER compaction_admission_sequence_no_delete_v4;
         DELETE FROM compaction_admission_sequence_v4;",
    )
    .execute(&missing.pool)
    .await
    .expect("ordinary missing-row corruption fixture");
    // Restore the exact embedded trigger definition so schema-name checks alone
    // cannot hide a missing relation. The original admission remains intact.
    sqlx::raw_sql(include_str!("admission_recovery_schema.sql"))
        .execute(&missing.pool)
        .await
        .expect("exact schema definition");
    assert!(matches!(
        missing.migrate_once().await,
        Err(CompactionCoordinatorErrorV2::Durable(
            DurableCompactionError::Corrupt(_)
        )),
    ));
    let retained: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM compaction_publication_admissions_v2")
            .fetch_one(&missing.pool)
            .await
            .expect("original retained");
    assert_eq!(retained, 1);

    let orphan = SchemaFixture::new().await;
    orphan.migrate_once().await.expect("supported empty schema");
    let mut connection = orphan
        .pool
        .acquire()
        .await
        .expect("isolated corruption writer");
    sqlx::query("PRAGMA foreign_keys = OFF")
        .execute(&mut *connection)
        .await
        .expect("fixture setup");
    sqlx::query(
        "INSERT INTO compaction_admission_sequence_v4(owner_id, idempotency_key)
         VALUES ('owner:orphan', 'key:absent')",
    )
    .execute(&mut *connection)
    .await
    .expect("persist orphan metadata fixture");
    sqlx::query("PRAGMA foreign_keys = ON")
        .execute(&mut *connection)
        .await
        .expect("restore validation");
    let enabled: i64 = sqlx::query_scalar("PRAGMA foreign_keys")
        .fetch_one(&mut *connection)
        .await
        .expect("foreign keys enabled");
    assert_eq!(enabled, 1);
    drop(connection);
    assert!(matches!(
        orphan.migrate_once().await,
        Err(CompactionCoordinatorErrorV2::Durable(
            DurableCompactionError::Corrupt(_)
        )),
    ));
}

#[tokio::test]
async fn cursor_high_water_must_belong_to_the_same_original_owner() {
    let fixture = SchemaFixture::new().await;
    fixture
        .seed_original("owner:a", "key:a", /*reserved_at*/ 10)
        .await;
    fixture
        .seed_original("owner:b", "key:b", /*reserved_at*/ 10)
        .await;
    fixture
        .migrate_once()
        .await
        .expect("two genuine metadata identities");
    let order: Vec<(i64, String)> = sqlx::query_as(
        "SELECT sequence, owner_id FROM compaction_admission_sequence_v4 ORDER BY sequence",
    )
    .fetch_all(&fixture.pool)
    .await
    .expect("exact backfill");
    assert_eq!(
        order,
        vec![(1, "owner:a".to_string()), (2, "owner:b".to_string())]
    );
    // The range is numerically valid but its high-water belongs to another
    // owner. The actual cursor loader must reject it before selecting any page.
    sqlx::query(
        "INSERT INTO compaction_admission_scan_v4
         (owner_id, round, last_sequence, high_sequence, observed_at_unix_seconds)
         VALUES ('owner:a', 1, 1, 2, 10)",
    )
    .execute(&fixture.pool)
    .await
    .expect("cross-owner cursor corruption fixture");
    let mut transaction = fixture
        .pool
        .begin_with("BEGIN IMMEDIATE")
        .await
        .expect("transaction");
    assert!(matches!(
        next_cursor(&mut transaction, "owner:a").await,
        Err(CompactionCoordinatorErrorV2::Durable(
            DurableCompactionError::Corrupt(_)
        )),
    ));
    transaction
        .rollback()
        .await
        .expect("no progress from rejected cursor");
    let retained: (i64, i64, i64) = sqlx::query_as(
        "SELECT round, last_sequence, high_sequence
         FROM compaction_admission_scan_v4 WHERE owner_id = 'owner:a'",
    )
    .fetch_one(&fixture.pool)
    .await
    .expect("original cursor retained");
    assert_eq!(retained, (1, 1, 2));
}

#[path = "admission_recovery_eol_tests.rs"]
mod eol;
