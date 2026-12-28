//! Exact known DDL producer representations on independent FULL SQLite files.
//! No actual sqlite_schema text is normalized or rewritten by the opener.
use super::*;

const CURRENT_LF_SCHEMA: &str = concat!(
    "CREATE TABLE IF NOT EXISTS compaction_admission_recovery_v3 (\n",
    "    owner_id TEXT NOT NULL,\n",
    "    idempotency_key TEXT NOT NULL,\n",
    "    checkpoint_digest TEXT NOT NULL CHECK (length(checkpoint_digest) = 64),\n",
    "    recovery_state TEXT NOT NULL CHECK (\n",
    "        recovery_state IN (\n",
    "            'no-artifact',\n",
    "            'committed-unfinalized',\n",
    "            'indeterminate',\n",
    "            'terminal-failure',\n",
    "            'quarantined',\n",
    "            'committed'\n",
    "        )\n",
    "    ),\n",
    "    observed_publication_digest TEXT CHECK (\n",
    "        observed_publication_digest IS NULL OR length(observed_publication_digest) = 64\n",
    "    ),\n",
    "    detail_digest TEXT NOT NULL CHECK (length(detail_digest) = 64),\n",
    "    observation_revision INTEGER NOT NULL CHECK (observation_revision > 0),\n",
    "    observed_at_unix_seconds INTEGER NOT NULL CHECK (observed_at_unix_seconds >= 0),\n",
    "    PRIMARY KEY (owner_id, idempotency_key),\n",
    "    FOREIGN KEY (owner_id, idempotency_key)\n",
    "      REFERENCES compaction_publication_admissions_v2(owner_id, idempotency_key)\n",
    "      ON DELETE RESTRICT\n",
    ") WITHOUT ROWID;\n",
    "\n",
    "CREATE INDEX IF NOT EXISTS compaction_admission_recovery_state_v3\n",
    "  ON compaction_admission_recovery_v3(\n",
    "      owner_id, recovery_state, observed_at_unix_seconds, idempotency_key\n",
    "  );\n",
    "\n",
    "CREATE TRIGGER IF NOT EXISTS compaction_admission_recovery_identity_v3\n",
    "BEFORE UPDATE ON compaction_admission_recovery_v3\n",
    "WHEN NEW.owner_id != OLD.owner_id\n",
    " OR NEW.idempotency_key != OLD.idempotency_key\n",
    " OR NEW.checkpoint_digest != OLD.checkpoint_digest\n",
    " OR NEW.observation_revision <= OLD.observation_revision\n",
    "BEGIN\n",
    "    SELECT RAISE(ABORT, 'compaction admission recovery identity/revision is invalid');\n",
    "END;\n",
    "\n",
    "CREATE TRIGGER IF NOT EXISTS compaction_admission_recovery_no_delete_v3\n",
    "BEFORE DELETE ON compaction_admission_recovery_v3 BEGIN\n",
    "    SELECT RAISE(ABORT, 'compaction admission recovery history is append-only');\n",
    "END;\n",
    "\n",
    "-- Stable insertion order is metadata only. Original admissions and every\n",
    "-- existing commit timestamp remain unchanged. AUTOINCREMENT fails at exhaustion\n",
    "-- rather than choosing a new arbitrary row id.\n",
    "CREATE TABLE IF NOT EXISTS compaction_admission_sequence_v4 (\n",
    "    sequence INTEGER PRIMARY KEY AUTOINCREMENT CHECK (sequence > 0),\n",
    "    owner_id TEXT NOT NULL,\n",
    "    idempotency_key TEXT NOT NULL,\n",
    "    UNIQUE (owner_id, idempotency_key),\n",
    "    FOREIGN KEY (owner_id, idempotency_key)\n",
    "      REFERENCES compaction_publication_admissions_v2(owner_id, idempotency_key)\n",
    "      ON DELETE RESTRICT\n",
    ");\n",
    "CREATE INDEX IF NOT EXISTS compaction_admission_sequence_owner_v4\n",
    "    ON compaction_admission_sequence_v4(owner_id, sequence);\n",
    "CREATE TRIGGER IF NOT EXISTS compaction_admission_sequence_no_update_v4\n",
    "BEFORE UPDATE ON compaction_admission_sequence_v4 BEGIN\n",
    "    SELECT RAISE(ABORT, 'compaction admission scan identity is immutable');\n",
    "END;\n",
    "CREATE TRIGGER IF NOT EXISTS compaction_admission_sequence_no_delete_v4\n",
    "BEFORE DELETE ON compaction_admission_sequence_v4 BEGIN\n",
    "    SELECT RAISE(ABORT, 'compaction admission scan order is append-only');\n",
    "END;\n",
    "CREATE TRIGGER IF NOT EXISTS compaction_admission_register_sequence_v4\n",
    "AFTER INSERT ON compaction_publication_admissions_v2 BEGIN\n",
    "    INSERT INTO compaction_admission_sequence_v4(owner_id, idempotency_key)\n",
    "    VALUES (NEW.owner_id, NEW.idempotency_key);\n",
    "END;\n",
    "\n",
    "CREATE TABLE IF NOT EXISTS compaction_admission_scan_v4 (\n",
    "    owner_id TEXT PRIMARY KEY NOT NULL,\n",
    "    round INTEGER NOT NULL CHECK (round > 0),\n",
    "    last_sequence INTEGER NOT NULL CHECK (last_sequence >= 0),\n",
    "    high_sequence INTEGER NOT NULL CHECK (high_sequence >= last_sequence),\n",
    "    observed_at_unix_seconds INTEGER NOT NULL CHECK (observed_at_unix_seconds >= 0)\n",
    ") WITHOUT ROWID;\n",
    "CREATE TRIGGER IF NOT EXISTS compaction_admission_scan_no_delete_v4\n",
    "BEFORE DELETE ON compaction_admission_scan_v4 BEGIN\n",
    "    SELECT RAISE(ABORT, 'compaction admission scan progress cannot be deleted');\n",
    "END;\n",
    "CREATE TRIGGER IF NOT EXISTS compaction_admission_scan_forward_v4\n",
    "BEFORE UPDATE ON compaction_admission_scan_v4\n",
    "WHEN NEW.owner_id != OLD.owner_id OR NOT (\n",
    "    (NEW.round = OLD.round AND NEW.high_sequence = OLD.high_sequence\n",
    "      AND NEW.last_sequence > OLD.last_sequence)\n",
    "    OR\n",
    "    (NEW.round = OLD.round + 1 AND OLD.last_sequence = OLD.high_sequence\n",
    "      AND NEW.high_sequence >= OLD.high_sequence)\n",
    ")\n",
    "BEGIN\n",
    "    SELECT RAISE(ABORT, 'compaction admission scan progress is not monotonic');\n",
    "END;\n",
);

const CURRENT_CRLF_SCHEMA: &str = concat!(
    "CREATE TABLE IF NOT EXISTS compaction_admission_recovery_v3 (\r\n",
    "    owner_id TEXT NOT NULL,\r\n",
    "    idempotency_key TEXT NOT NULL,\r\n",
    "    checkpoint_digest TEXT NOT NULL CHECK (length(checkpoint_digest) = 64),\r\n",
    "    recovery_state TEXT NOT NULL CHECK (\r\n",
    "        recovery_state IN (\r\n",
    "            'no-artifact',\r\n",
    "            'committed-unfinalized',\r\n",
    "            'indeterminate',\r\n",
    "            'terminal-failure',\r\n",
    "            'quarantined',\r\n",
    "            'committed'\r\n",
    "        )\r\n",
    "    ),\r\n",
    "    observed_publication_digest TEXT CHECK (\r\n",
    "        observed_publication_digest IS NULL OR length(observed_publication_digest) = 64\r\n",
    "    ),\r\n",
    "    detail_digest TEXT NOT NULL CHECK (length(detail_digest) = 64),\r\n",
    "    observation_revision INTEGER NOT NULL CHECK (observation_revision > 0),\r\n",
    "    observed_at_unix_seconds INTEGER NOT NULL CHECK (observed_at_unix_seconds >= 0),\r\n",
    "    PRIMARY KEY (owner_id, idempotency_key),\r\n",
    "    FOREIGN KEY (owner_id, idempotency_key)\r\n",
    "      REFERENCES compaction_publication_admissions_v2(owner_id, idempotency_key)\r\n",
    "      ON DELETE RESTRICT\r\n",
    ") WITHOUT ROWID;\r\n",
    "\r\n",
    "CREATE INDEX IF NOT EXISTS compaction_admission_recovery_state_v3\r\n",
    "  ON compaction_admission_recovery_v3(\r\n",
    "      owner_id, recovery_state, observed_at_unix_seconds, idempotency_key\r\n",
    "  );\r\n",
    "\r\n",
    "CREATE TRIGGER IF NOT EXISTS compaction_admission_recovery_identity_v3\r\n",
    "BEFORE UPDATE ON compaction_admission_recovery_v3\r\n",
    "WHEN NEW.owner_id != OLD.owner_id\r\n",
    " OR NEW.idempotency_key != OLD.idempotency_key\r\n",
    " OR NEW.checkpoint_digest != OLD.checkpoint_digest\r\n",
    " OR NEW.observation_revision <= OLD.observation_revision\r\n",
    "BEGIN\r\n",
    "    SELECT RAISE(ABORT, 'compaction admission recovery identity/revision is invalid');\r\n",
    "END;\r\n",
    "\r\n",
    "CREATE TRIGGER IF NOT EXISTS compaction_admission_recovery_no_delete_v3\r\n",
    "BEFORE DELETE ON compaction_admission_recovery_v3 BEGIN\r\n",
    "    SELECT RAISE(ABORT, 'compaction admission recovery history is append-only');\r\n",
    "END;\r\n",
    "\r\n",
    "-- Stable insertion order is metadata only. Original admissions and every\r\n",
    "-- existing commit timestamp remain unchanged. AUTOINCREMENT fails at exhaustion\r\n",
    "-- rather than choosing a new arbitrary row id.\r\n",
    "CREATE TABLE IF NOT EXISTS compaction_admission_sequence_v4 (\r\n",
    "    sequence INTEGER PRIMARY KEY AUTOINCREMENT CHECK (sequence > 0),\r\n",
    "    owner_id TEXT NOT NULL,\r\n",
    "    idempotency_key TEXT NOT NULL,\r\n",
    "    UNIQUE (owner_id, idempotency_key),\r\n",
    "    FOREIGN KEY (owner_id, idempotency_key)\r\n",
    "      REFERENCES compaction_publication_admissions_v2(owner_id, idempotency_key)\r\n",
    "      ON DELETE RESTRICT\r\n",
    ");\r\n",
    "CREATE INDEX IF NOT EXISTS compaction_admission_sequence_owner_v4\r\n",
    "    ON compaction_admission_sequence_v4(owner_id, sequence);\r\n",
    "CREATE TRIGGER IF NOT EXISTS compaction_admission_sequence_no_update_v4\r\n",
    "BEFORE UPDATE ON compaction_admission_sequence_v4 BEGIN\r\n",
    "    SELECT RAISE(ABORT, 'compaction admission scan identity is immutable');\r\n",
    "END;\r\n",
    "CREATE TRIGGER IF NOT EXISTS compaction_admission_sequence_no_delete_v4\r\n",
    "BEFORE DELETE ON compaction_admission_sequence_v4 BEGIN\r\n",
    "    SELECT RAISE(ABORT, 'compaction admission scan order is append-only');\r\n",
    "END;\r\n",
    "CREATE TRIGGER IF NOT EXISTS compaction_admission_register_sequence_v4\r\n",
    "AFTER INSERT ON compaction_publication_admissions_v2 BEGIN\r\n",
    "    INSERT INTO compaction_admission_sequence_v4(owner_id, idempotency_key)\r\n",
    "    VALUES (NEW.owner_id, NEW.idempotency_key);\r\n",
    "END;\r\n",
    "\r\n",
    "CREATE TABLE IF NOT EXISTS compaction_admission_scan_v4 (\r\n",
    "    owner_id TEXT PRIMARY KEY NOT NULL,\r\n",
    "    round INTEGER NOT NULL CHECK (round > 0),\r\n",
    "    last_sequence INTEGER NOT NULL CHECK (last_sequence >= 0),\r\n",
    "    high_sequence INTEGER NOT NULL CHECK (high_sequence >= last_sequence),\r\n",
    "    observed_at_unix_seconds INTEGER NOT NULL CHECK (observed_at_unix_seconds >= 0)\r\n",
    ") WITHOUT ROWID;\r\n",
    "CREATE TRIGGER IF NOT EXISTS compaction_admission_scan_no_delete_v4\r\n",
    "BEFORE DELETE ON compaction_admission_scan_v4 BEGIN\r\n",
    "    SELECT RAISE(ABORT, 'compaction admission scan progress cannot be deleted');\r\n",
    "END;\r\n",
    "CREATE TRIGGER IF NOT EXISTS compaction_admission_scan_forward_v4\r\n",
    "BEFORE UPDATE ON compaction_admission_scan_v4\r\n",
    "WHEN NEW.owner_id != OLD.owner_id OR NOT (\r\n",
    "    (NEW.round = OLD.round AND NEW.high_sequence = OLD.high_sequence\r\n",
    "      AND NEW.last_sequence > OLD.last_sequence)\r\n",
    "    OR\r\n",
    "    (NEW.round = OLD.round + 1 AND OLD.last_sequence = OLD.high_sequence\r\n",
    "      AND NEW.high_sequence >= OLD.high_sequence)\r\n",
    ")\r\n",
    "BEGIN\r\n",
    "    SELECT RAISE(ABORT, 'compaction admission scan progress is not monotonic');\r\n",
    "END;\r\n",
);

const REPLACE_ONE_LEGACY_INDEX_WITH_CRLF: &str = concat!(
    "DROP INDEX compaction_admission_recovery_state_v3;\n",
    "CREATE INDEX IF NOT EXISTS compaction_admission_recovery_state_v3\r\n  ON compaction_admission_recovery_v3(\r\n      owner_id, recovery_state, observed_at_unix_seconds, idempotency_key\r\n  );\r\n",
);
const REPLACE_ONE_SCAN_INDEX_WITH_LF: &str = concat!(
    "DROP INDEX compaction_admission_sequence_owner_v4;\n",
    "CREATE INDEX IF NOT EXISTS compaction_admission_sequence_owner_v4\n    ON compaction_admission_sequence_v4(owner_id, sequence);\n",
);

async fn historical_image(pool: &SqlitePool) -> (Vec<RecoveryImage>, Vec<String>) {
    let recovery = sqlx::query_as(
        "SELECT owner_id, idempotency_key, checkpoint_digest, recovery_state,
                observed_publication_digest, detail_digest, observation_revision, observed_at_unix_seconds
         FROM compaction_admission_recovery_v3 ORDER BY owner_id, idempotency_key",
    ).fetch_all(pool).await.expect("all eight original recovery columns");
    let admissions = sqlx::query_scalar(
        "SELECT json_array(owner_id, idempotency_key, request_digest, archive_digest,
                checkpoint_digest, root_key_digest, manifest_digest, publication_digest,
                state, retain_source_until_unix_seconds, reserved_at_unix_seconds,
                committed_at_unix_seconds, released_at_unix_seconds)
         FROM compaction_publication_admissions_v2 ORDER BY owner_id, idempotency_key",
    )
    .fetch_all(pool)
    .await
    .expect("all thirteen original admission columns");
    (recovery, admissions)
}

async fn seed_negative_history(fixture: &SchemaFixture) {
    fixture
        .seed_original("owner:eol", "key:later", /*reserved_at*/ 20)
        .await;
    fixture
        .seed_original("owner:eol", "key:earlier", /*reserved_at*/ 10)
        .await;
    sqlx::query(
        "INSERT INTO compaction_admission_recovery_v3
         (owner_id, idempotency_key, checkpoint_digest, recovery_state,
          observed_publication_digest, detail_digest, observation_revision, observed_at_unix_seconds)
         VALUES ('owner:eol', 'key:earlier', ?, 'quarantined', ?, ?, 19, 23)",
    ).bind(Digest32::of_bytes(b"key:earlier").to_string())
        .bind(Digest32::of_bytes(b"old observed publication").to_string())
        .bind(Digest32::of_bytes(b"old retained reason").to_string())
        .execute(&fixture.pool).await.expect("actual eight-column retained negative");
}

async fn schema_image(pool: &SqlitePool) -> Vec<(String, String, String)> {
    sqlx::query_as(
        "SELECT type, name, sql FROM sqlite_schema WHERE sql IS NOT NULL ORDER BY type, name",
    )
    .fetch_all(pool)
    .await
    .expect("complete schema before and after")
}

#[tokio::test]
async fn full_crlf_producer_schema_reopens_without_rewriting_rows_or_sql() {
    let fixture = SchemaFixture::new().await;
    sqlx::raw_sql(CURRENT_CRLF_SCHEMA)
        .execute(&fixture.pool)
        .await
        .expect("known full embedded CRLF producer");
    seed_negative_history(&fixture).await;
    let rows = historical_image(&fixture.pool).await;
    let schema = schema_image(&fixture.pool).await;
    assert!(schema.iter().any(|(_, _, sql)| sql.contains("\r\n")));
    fixture
        .migrate_once()
        .await
        .expect("exact full CRLF representation");
    fixture
        .migrate_once()
        .await
        .expect("idempotent full CRLF reopen");
    assert_eq!(historical_image(&fixture.pool).await, rows);
    assert_eq!(schema_image(&fixture.pool).await, schema);
}

#[tokio::test]
async fn legacy_lf_then_crlf_scan_producer_reopens_without_rewriting_history() {
    let fixture = SchemaFixture::new().await;
    fixture.install_legacy().await;
    seed_negative_history(&fixture).await;
    let rows = historical_image(&fixture.pool).await;
    // Model the actual historical transition: four original Rust-literal LF
    // objects already exist; IF NOT EXISTS adds only the eight CRLF scan objects.
    // The original migration's metadata-only key backfill completes that image.
    let mut transaction = fixture
        .pool
        .begin_with("BEGIN IMMEDIATE")
        .await
        .expect("historical migration transaction");
    sqlx::raw_sql(CURRENT_CRLF_SCHEMA)
        .execute(&mut *transaction)
        .await
        .expect("exact original LF plus newly embedded CRLF producer");
    sqlx::query(
        "INSERT INTO compaction_admission_sequence_v4(owner_id, idempotency_key)
         SELECT owner_id, idempotency_key FROM compaction_publication_admissions_v2
         ORDER BY reserved_at_unix_seconds, owner_id, idempotency_key",
    )
    .execute(&mut *transaction)
    .await
    .expect("original ordered key-only backfill");
    transaction
        .commit()
        .await
        .expect("persist historical mixed representation");
    let schema = schema_image(&fixture.pool).await;
    let old_table = schema
        .iter()
        .find(|(_, name, _)| name == "compaction_admission_recovery_v3")
        .expect("legacy table");
    let new_table = schema
        .iter()
        .find(|(_, name, _)| name == "compaction_admission_sequence_v4")
        .expect("new sequence table");
    assert!(!old_table.2.contains('\r'));
    assert!(new_table.2.contains("\r\n"));
    fixture
        .migrate_once()
        .await
        .expect("known whole mixed vector");
    fixture
        .migrate_once()
        .await
        .expect("idempotent mixed reopen");
    assert_eq!(historical_image(&fixture.pool).await, rows);
    assert_eq!(schema_image(&fixture.pool).await, schema);
    let order: Vec<String> = sqlx::query_scalar(
        "SELECT idempotency_key FROM compaction_admission_sequence_v4 ORDER BY sequence",
    )
    .fetch_all(&fixture.pool)
    .await
    .expect("original stable key order");
    assert_eq!(
        order,
        vec!["key:earlier".to_string(), "key:later".to_string()]
    );
}

#[tokio::test]
async fn unsupported_per_object_eol_mixtures_are_rejected_without_normalization() {
    for all_crlf in [false, true] {
        let fixture = SchemaFixture::new().await;
        let known = if all_crlf {
            CURRENT_CRLF_SCHEMA
        } else {
            CURRENT_LF_SCHEMA
        };
        sqlx::raw_sql(known)
            .execute(&fixture.pool)
            .await
            .expect("known starting vector");
        seed_negative_history(&fixture).await;
        let one_object = if all_crlf {
            REPLACE_ONE_SCAN_INDEX_WITH_LF
        } else {
            REPLACE_ONE_LEGACY_INDEX_WITH_CRLF
        };
        sqlx::raw_sql(one_object)
            .execute(&fixture.pool)
            .await
            .expect("same semantics with an unsupported whole representation");
        let rows = historical_image(&fixture.pool).await;
        let schema = schema_image(&fixture.pool).await;
        assert!(matches!(
            fixture.migrate_once().await,
            Err(CompactionCoordinatorErrorV2::Durable(
                DurableCompactionError::Corrupt(_)
            )),
        ));
        assert_eq!(historical_image(&fixture.pool).await, rows);
        assert_eq!(schema_image(&fixture.pool).await, schema);
    }
}
