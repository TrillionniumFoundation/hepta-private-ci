//! Native SQLx primitives for an explicit legacy conversion candidate.
//! These fixtures do not grant Current, publish a generation, or install a fallback.

use super::*;
use crate::cognitive_test_support::agent_id;
use crate::cognitive_test_support::layout;
use pretty_assertions::assert_eq;
use sqlx::SqlSafeStr;
use sqlx::migrate::Migration;
use sqlx::migrate::MigrationType;
use sqlx::migrate::Migrator;

enum LegacyExtent {
    Original,
    WithDestinationGuard,
    WithAllGuards,
}

fn legacy_migrator(extent: LegacyExtent) -> Migrator {
    let mut migrations = MIGRATOR
        .iter()
        .take_while(|migration| migration.version <= 17)
        .cloned()
        .collect::<Vec<_>>();
    for (version, description, sql) in [
        (
            18,
            "objective sender",
            include_str!("../legacy_migrations/0018_objective_sender.sql"),
        ),
        (
            19,
            "operation pre boundary rejections",
            include_str!("../legacy_migrations/0019_operation_pre_boundary_rejections.sql"),
        ),
        (
            20,
            "application retirement ack",
            include_str!("../legacy_migrations/0020_application_retirement_ack.sql"),
        ),
        (
            21,
            "notes fence settlement",
            include_str!("../legacy_migrations/0021_notes_fence_settlement.sql"),
        ),
    ] {
        migrations.push(Migration::new(
            version,
            description.into(),
            MigrationType::Simple,
            sql.into_sql_str(),
            /*no_tx*/ false,
        ));
    }
    if matches!(
        extent,
        LegacyExtent::WithDestinationGuard | LegacyExtent::WithAllGuards
    ) {
        let guard = MIGRATOR
            .iter()
            .find(|migration| migration.version == 19)
            .unwrap();
        migrations.push(Migration::new(
            /*version*/ 22,
            "legacy destination terminal insert guard".into(),
            MigrationType::Simple,
            guard.sql.clone(),
            /*no_tx*/ false,
        ));
    }
    if matches!(extent, LegacyExtent::WithAllGuards) {
        migrations.push(Migration::new(
            23,
            "legacy pre boundary rejection insert guard".into(),
            MigrationType::Simple,
            include_str!("../migrations/0023_pre_boundary_rejection_insert_guard.sql")
                .into_sql_str(),
            false,
        ));
        migrations.push(Migration::new(
            24,
            "legacy replay grant effect".into(),
            MigrationType::Simple,
            include_str!("../migrations/0024_replay_grant_effect.sql").into_sql_str(),
            false,
        ));
        migrations.push(Migration::new(
            25,
            "federation terminal revision".into(),
            MigrationType::Simple,
            include_str!("../migrations/0025_federation_terminal_revision.sql").into_sql_str(),
            false,
        ));
    }
    Migrator::with_migrations(migrations)
}

// Independent source16d producer with exact original SQL bytes, descriptions,
// and versions. This fixture does not grant Current or publish a generation.
fn source16d_migrator() -> Migrator {
    let mut migrations = MIGRATOR
        .iter()
        .take_while(|m| m.version <= 15)
        .cloned()
        .collect::<Vec<_>>();
    for (version, description, sql) in [
        (
            16,
            "operation pre boundary rejections",
            include_str!(
                "../legacy_migrations/source16d/0016_operation_pre_boundary_rejections.sql"
            ),
        ),
        (
            17,
            "objective sender",
            include_str!("../legacy_migrations/source16d/0017_objective_sender.sql"),
        ),
        (
            18,
            "application retirement ack",
            include_str!("../legacy_migrations/source16d/0018_application_retirement_ack.sql"),
        ),
        (
            19,
            "notes fence exclusion",
            include_str!("../legacy_migrations/source16d/0019_notes_fence_exclusion.sql"),
        ),
        (
            20,
            "pre boundary rejection insert guard",
            include_str!(
                "../legacy_migrations/source16d/0020_pre_boundary_rejection_insert_guard.sql"
            ),
        ),
        (
            21,
            "source16d atomic semantic commits",
            include_str!("../migrations/0016_atomic_semantic_commits.sql"),
        ),
        (
            22,
            "source16d destination terminal",
            include_str!("../migrations/0017_kernel_operation_destination_terminal.sql"),
        ),
        (
            23,
            "source16d destination terminal insert guard",
            include_str!("../migrations/0019_kernel_operation_destination_insert_guard.sql"),
        ),
        (
            24,
            "source16d replay grant effect",
            include_str!("../migrations/0024_replay_grant_effect.sql"),
        ),
        (
            25,
            "federation terminal revision",
            include_str!("../migrations/0025_federation_terminal_revision.sql"),
        ),
    ] {
        migrations.push(Migration::new(
            version,
            description.into(),
            MigrationType::Simple,
            sql.into_sql_str(),
            false,
        ));
    }
    Migrator::with_migrations(migrations)
}

type LedgerRow = (i64, String, String, bool, Vec<u8>, i64);
type SchemaObject = (String, String, String, Option<String>);

async fn ledger(pool: &SqlitePool) -> Vec<LedgerRow> {
    sqlx::query_as(
        "SELECT version, description, installed_on, success, checksum, execution_time
         FROM _sqlx_migrations ORDER BY version",
    )
    .fetch_all(pool)
    .await
    .unwrap()
}

async fn schema(pool: &SqlitePool) -> Vec<SchemaObject> {
    sqlx::query_as(
        "SELECT type, name, tbl_name, sql FROM sqlite_schema
         ORDER BY type, name, tbl_name, sql",
    )
    .fetch_all(pool)
    .await
    .unwrap()
}

async fn require_exact_original_prefix(pool: &SqlitePool) -> Result<i64, String> {
    let rows = ledger(pool).await;
    if !(18..=21).contains(&rows.len()) {
        return Err("unknown original ARM prefix".into());
    }
    let original = legacy_migrator(LegacyExtent::Original);
    for (row, migration) in rows.iter().zip(original.iter()) {
        if row.0 != migration.version
            || row.1 != migration.description
            || !row.3
            || row.4.as_slice() != migration.checksum.as_ref()
        {
            return Err(format!("non-original ARM migration identity at {}", row.0));
        }
    }
    Ok(rows.last().unwrap().0)
}

#[derive(Debug, PartialEq, Eq)]
struct BusinessSnapshot {
    owner: Vec<(i64, i64, String)>,
    sources: Vec<String>,
    memories: Vec<String>,
    citations: Vec<(String, i64, i64, String, i64)>,
    heads: Vec<(String, i64)>,
    fact_sets: Vec<String>,
    search: Vec<(String, i64, String)>,
}

async fn business(pool: &SqlitePool) -> BusinessSnapshot {
    BusinessSnapshot {
        owner: sqlx::query_as("SELECT singleton, schema_version, owner_agent_id FROM cognitive_meta ORDER BY singleton").fetch_all(pool).await.unwrap(),
        sources: sqlx::query_scalar(
            "SELECT json_array(source_id, source_revision, owner_agent_id, scope_kind,
             workspace_sha256, source_kind, hex(content), content_sha256,
             observed_at_unix_seconds, recorded_at_unix_seconds)
             FROM source_ledger ORDER BY source_id, source_revision",
        ).fetch_all(pool).await.unwrap(),
        memories: sqlx::query_scalar(
            "SELECT json_array(memory_id, revision, owner_agent_id, scope_kind,
             workspace_sha256, content, content_sha256, verification, lifecycle,
             tombstone_reason, valid_from_unix_seconds, valid_to_unix_seconds,
             supersedes_revision, recorded_at_unix_seconds)
             FROM memory_revisions ORDER BY memory_id, revision",
        ).fetch_all(pool).await.unwrap(),
        citations: sqlx::query_as(
            "SELECT memory_id, memory_revision, ordinal, source_id, source_revision
             FROM memory_citations ORDER BY memory_id, memory_revision, ordinal",
        ).fetch_all(pool).await.unwrap(),
        heads: sqlx::query_as("SELECT memory_id, revision FROM memory_heads ORDER BY memory_id").fetch_all(pool).await.unwrap(),
        fact_sets: sqlx::query_scalar("SELECT json_array(memory_id, memory_revision, extractor_contract, fact_set_sha256, source_id, source_revision, entity_count, relation_count, recorded_at_unix_seconds) FROM kg_revision_fact_sets ORDER BY memory_id, memory_revision").fetch_all(pool).await.unwrap(),
        search: sqlx::query_as("SELECT memory_id, revision, content FROM memory_fts ORDER BY memory_id, revision").fetch_all(pool).await.unwrap(),
    }
}

async fn seed_business(pool: &SqlitePool, owner: &AgentId) {
    let content = [0_u8, 1, 2, 127, 255];
    let source_digest = codex_hepta_contracts::Sha256Digest::for_bytes(&content);
    let memory = "retained legacy memory";
    let memory_digest = codex_hepta_contracts::Sha256Digest::for_bytes(memory.as_bytes());
    let kind = serde_json::to_value(crate::LedgerSourceKind::ExplicitMemoryDirective).unwrap();
    sqlx::query(
        "INSERT INTO source_ledger
         (source_id, source_revision, owner_agent_id, scope_kind, workspace_sha256,
          source_kind, content, content_sha256, observed_at_unix_seconds, recorded_at_unix_seconds)
         VALUES ('legacy-source', 1, ?, 'agent_private', NULL, ?, ?, ?, 100, 101)",
    )
    .bind(owner.as_str())
    .bind(kind.as_str().unwrap())
    .bind(content.as_slice())
    .bind(source_digest.as_str())
    .execute(pool)
    .await
    .unwrap();
    sqlx::query(
        "INSERT INTO memory_revisions
         (memory_id, revision, owner_agent_id, scope_kind, workspace_sha256,
          content, content_sha256, verification, lifecycle, tombstone_reason,
          valid_from_unix_seconds, valid_to_unix_seconds, supersedes_revision,
          recorded_at_unix_seconds)
         VALUES ('legacy-memory', 1, ?, 'agent_private', NULL, ?, ?, 'verified',
                 'active', NULL, 100, NULL, NULL, 102)",
    )
    .bind(owner.as_str())
    .bind(memory)
    .bind(memory_digest.as_str())
    .execute(pool)
    .await
    .unwrap();
    sqlx::query(
        "INSERT INTO memory_citations(memory_id, memory_revision, ordinal, source_id, source_revision)
         VALUES ('legacy-memory', 1, 0, 'legacy-source', 1)",
    ).execute(pool).await.unwrap();
    // A real pre-G3 memory keeps the explicit empty receipt supplied by migration 3.
    // Full current-store integrity must still reject a head with no receipt.
    sqlx::query(
        "INSERT INTO kg_revision_fact_sets
         (memory_id, memory_revision, extractor_contract, fact_set_sha256,
          source_id, source_revision, entity_count, relation_count, recorded_at_unix_seconds)
         VALUES ('legacy-memory', 1, 'legacy_pre_g3_empty_v1',
                 '6eb8599ab837d22123cda62453adb0c22a20fb1986308de666507188e79297af',
                 'legacy-source', 1, 0, 0, 102)",
    )
    .execute(pool)
    .await
    .unwrap();
    sqlx::query("INSERT INTO memory_heads(memory_id, revision) VALUES ('legacy-memory', 1)")
        .execute(pool)
        .await
        .unwrap();
    sqlx::query(
        "INSERT INTO memory_fts(memory_id, revision, content) VALUES ('legacy-memory', 1, ?)",
    )
    .bind(memory)
    .execute(pool)
    .await
    .unwrap();
}

async fn fixture(prefix: i64, suffix: u8) -> (tempfile::TempDir, HeptaAgentLayout, SqlitePool) {
    let temp = tempfile::tempdir().unwrap();
    let owner = agent_id(suffix);
    let layout = layout(&temp, &owner);
    let pool = open_v2_test_pool(&layout).await.unwrap();
    legacy_migrator(if prefix > 21 {
        LegacyExtent::WithAllGuards
    } else {
        LegacyExtent::Original
    })
    .run_to(prefix, &pool)
    .await
    .unwrap();
    seed_business(&pool, &owner).await;
    (temp, layout, pool)
}

async fn source16d_fixture(
    prefix: i64,
    suffix: u8,
) -> (tempfile::TempDir, HeptaAgentLayout, SqlitePool) {
    let temp = tempfile::tempdir().unwrap();
    let owner = agent_id(suffix);
    let layout = layout(&temp, &owner);
    let pool = open_v2_test_pool(&layout).await.unwrap();
    source16d_migrator().run_to(prefix, &pool).await.unwrap();
    seed_business(&pool, &owner).await;
    (temp, layout, pool)
}

#[tokio::test]
async fn original_arm_prefixes_are_rejected_without_rewriting_original_records() {
    for prefix in 18..=21 {
        let (_temp, layout, pool) = fixture(prefix, /*suffix*/ 240).await;
        assert_eq!(require_exact_original_prefix(&pool).await.unwrap(), prefix);
        let before_ledger = ledger(&pool).await;
        let before_schema = schema(&pool).await;
        let before_business = business(&pool).await;
        pool.close().await;
        let error = match CognitiveStore::open(&layout).await {
            Ok(store) => {
                store.close().await;
                panic!("ordinary canonical open must not accept legacy ARM");
            }
            Err(error) => error,
        };
        assert!(matches!(error, CognitiveStoreError::Corrupt(message) if message.contains("18")));
        let config = SqliteConfig::from_sqlite_home(
            AbsolutePathBuf::try_from(layout.cognitive_root().to_path_buf()).unwrap(),
        );
        let inspected = config
            .open_durable_evidence_pool(&layout.cognitive_root().join(COGNITIVE_DB_FILENAME))
            .await
            .unwrap();
        assert_eq!(ledger(&inspected).await, before_ledger);
        assert_eq!(schema(&inspected).await, before_schema);
        assert_eq!(business(&inspected).await, before_business);
        assert!(
            !layout
                .cognitive_root()
                .join(COGNITIVE_ACTIVE_DB_POINTER)
                .exists()
        );
        inspected.close().await;
    }
}

#[tokio::test]
async fn selected_legacy_extension_appends_truthful_records_and_preserves_nonempty_data() {
    let canonical_temp = tempfile::tempdir().unwrap();
    let canonical_layout = layout(&canonical_temp, &agent_id(/*suffix*/ 241));
    let canonical = CognitiveStore::open(&canonical_layout).await.unwrap();
    let canonical_schema = schema(&canonical.pool).await;
    for prefix in 18..=21 {
        let (_temp, layout, pool) = fixture(prefix, /*suffix*/ 242).await;
        assert_eq!(require_exact_original_prefix(&pool).await.unwrap(), prefix);
        let before_ledger = ledger(&pool).await;
        let before_business = business(&pool).await;
        let mut transaction = pool.begin_with("BEGIN IMMEDIATE").await.unwrap();
        let extension = legacy_migrator(LegacyExtent::WithAllGuards);
        extension
            .run_direct(/*target*/ None, &mut *transaction, /*skip*/ false)
            .await
            .unwrap();
        transaction.commit().await.unwrap();
        let after = ledger(&pool).await;
        assert_eq!(&after[..before_ledger.len()], before_ledger.as_slice());
        assert_eq!(after.len(), extension.migrations.len());
        for (row, migration) in after.iter().zip(extension.iter()) {
            assert_eq!(row.0, migration.version);
            assert_eq!(row.1, migration.description);
            assert!(row.3);
            assert_eq!(row.4.as_slice(), migration.checksum.as_ref());
        }
        assert_eq!(business(&pool).await, before_business);
        assert_eq!(schema(&pool).await, canonical_schema);
        let foreign_keys = sqlx::query("PRAGMA foreign_key_check")
            .fetch_all(&pool)
            .await
            .unwrap();
        assert!(foreign_keys.is_empty());
        let mut observed = pool.begin().await.unwrap();
        let cut = capture_recovery_anchor(&mut observed, layout.agent_id())
            .await
            .unwrap();
        observed.rollback().await.unwrap();
        assert_eq!(
            cut.schema_digest,
            canonical.recovery_anchor().await.unwrap().schema_digest
        );
        // Exact approved lineage and schema are internal integrity checks;
        // protected startup still needs an independently authenticated Current.
        verify_store(&pool, layout.agent_id()).await.unwrap();
        pool.close().await;
    }
    canonical.close().await;
}

#[tokio::test]
async fn legacy_extension_late_ledger_failure_rolls_back_all_pending_scripts() {
    for (prefix, final_version) in
        (18..=21).flat_map(|prefix| [22, 23].map(|version| (prefix, version)))
    {
        let (_temp, _layout, pool) = fixture(prefix, /*suffix*/ 243).await;
        let abort_trigger: &'static str = match final_version {
            22 => "CREATE TRIGGER legacy_probe_abort_final BEFORE INSERT ON _sqlx_migrations
             WHEN NEW.version = 22 BEGIN SELECT RAISE(ABORT, 'legacy transition final ledger fixture'); END;",
            23 => "CREATE TRIGGER legacy_probe_abort_final BEFORE INSERT ON _sqlx_migrations
             WHEN NEW.version = 23 BEGIN SELECT RAISE(ABORT, 'legacy transition final ledger fixture'); END;",
            _ => unreachable!("the fixture enumerates only migration versions 22 and 23"),
        };
        sqlx::raw_sql(abort_trigger).execute(&pool).await.unwrap();
        let before_ledger = ledger(&pool).await;
        let before_schema = schema(&pool).await;
        let before_business = business(&pool).await;
        let mut transaction = pool.begin_with("BEGIN IMMEDIATE").await.unwrap();
        let error = legacy_migrator(LegacyExtent::WithAllGuards)
            .run_direct(/*target*/ None, &mut *transaction, /*skip*/ false)
            .await
            .unwrap_err();
        transaction.rollback().await.unwrap();
        assert!(
            error
                .to_string()
                .contains("legacy transition final ledger fixture")
        );
        assert_eq!(ledger(&pool).await, before_ledger);
        assert_eq!(schema(&pool).await, before_schema);
        assert_eq!(business(&pool).await, before_business);
        pool.close().await;
    }
}

#[tokio::test]
async fn original_prefix_recognition_rejects_wrong_descriptions_dirty_and_mixed_histories() {
    for mutation in [
        "UPDATE _sqlx_migrations SET description = 'different history' WHERE version = 18",
        "UPDATE _sqlx_migrations SET checksum = zeroblob(48) WHERE version = 18",
        "UPDATE _sqlx_migrations SET success = 0 WHERE version = 20",
        "INSERT INTO _sqlx_migrations SELECT 99, description, installed_on, success, checksum, execution_time FROM _sqlx_migrations WHERE version = 21",
    ] {
        let (_temp, _layout, pool) = fixture(/*prefix*/ 21, /*suffix*/ 244).await;
        sqlx::raw_sql(mutation).execute(&pool).await.unwrap();
        let before = ledger(&pool).await;
        assert!(require_exact_original_prefix(&pool).await.is_err());
        assert_eq!(ledger(&pool).await, before);
        pool.close().await;
    }
}

#[tokio::test]
async fn legacy_schema_descriptors_from_original_sqlx() {
    for prefix in 18..=21 {
        let (_temp, _layout, pool) = fixture(prefix, 245).await;
        let definitions: Vec<(String, String, String)> = sqlx::query_as(
            "SELECT name, type, sql FROM sqlite_schema WHERE sql IS NOT NULL ORDER BY name",
        )
        .fetch_all(&pool)
        .await
        .unwrap();
        let mut required = Vec::new();
        let mut absent = Vec::new();
        for (name, kind) in REQUIRED_SCHEMA_OBJECTS {
            match definitions.iter().find(|(actual, _, _)| actual == name) {
                Some((actual, actual_kind, sql)) => {
                    assert_eq!(actual_kind, kind);
                    required.push((actual.clone(), actual_kind.clone(), sql.clone()));
                }
                None => absent.push((*name).to_owned()),
            }
        }
        required.sort_by(|left, right| left.0.cmp(&right.0));
        absent.sort();
        let mut hasher = Sha256::new();
        frame_part(&mut hasher, b"hepta:cognitive:required-schema-oracle:v1");
        frame_part(&mut hasher, &(required.len() as u64).to_be_bytes());
        for (name, kind, sql) in &required {
            frame_part(&mut hasher, name.as_bytes());
            frame_part(&mut hasher, kind.as_bytes());
            frame_part(&mut hasher, sql.as_bytes());
        }
        let digest = Sha256Digest::from_sha256_output(hasher.finalize());
        if prefix == 21 {
            assert_eq!(
                digest.as_str(),
                "9aba39d2c5eebd144332806cd0307fc64bf357003056cd3a955a88884abd9f44"
            );
        }
        let mut allowed_tables = required
            .iter()
            .filter(|(_, kind, _)| kind == "table")
            .map(|(name, _, _)| name.clone())
            .collect::<Vec<_>>();
        allowed_tables.push("_sqlx_migrations".to_owned());
        allowed_tables.sort();
        let actual_tables: Vec<String> = sqlx::query_scalar(
            "SELECT name FROM pragma_table_list WHERE schema = 'main'
             AND type IN ('table', 'virtual') AND name NOT LIKE 'sqlite_%' ORDER BY name",
        )
        .fetch_all(&pool)
        .await
        .unwrap();
        assert_eq!(actual_tables, allowed_tables);
        eprintln!(
            "LEGACY_SCHEMA_DESCRIPTOR {}",
            serde_json::json!({
                "prefix": prefix,
                "required_object_count": required.len(),
                "schema_digest": digest.as_str(),
                "absent_from_canonical_required_objects": absent,
                "actual_registered_tables": actual_tables,
            })
        );
        pool.close().await;
    }
}

#[tokio::test]
async fn production_recognition_is_exact_and_preserves_original_ledgers() {
    for prefix in 18..=21 {
        let (_temp, layout, pool) = fixture(prefix, 246).await;
        let before = ledger(&pool).await;
        let mut transaction = pool.begin_with("BEGIN IMMEDIATE").await.unwrap();
        let recognized = legacy_lineage::recognize(&mut transaction)
            .await
            .unwrap()
            .unwrap();
        assert_eq!(recognized.version(), prefix);
        assert!(!recognized.is_complete());
        assert_eq!(
            legacy_lineage::LegacyPrefix::from_schema_digest(recognized.schema_digest()),
            Some(recognized),
        );
        let cut = recovery::capture_legacy(&mut transaction, layout.agent_id(), recognized)
            .await
            .unwrap();
        assert_eq!(cut.schema_digest.as_str(), recognized.schema_digest());
        transaction.rollback().await.unwrap();
        assert_eq!(ledger(&pool).await, before);
        pool.close().await;
    }
}

#[tokio::test]
async fn completed_original_history_reopens_without_relabeling_any_record() {
    for prefix in 18..=21 {
        let (_temp, layout, pool) = fixture(prefix, 247).await;
        let mut transaction = pool.begin_with("BEGIN IMMEDIATE").await.unwrap();
        legacy_migrator(LegacyExtent::WithAllGuards)
            .run_direct(None, &mut *transaction, false)
            .await
            .unwrap();
        transaction.commit().await.unwrap();
        let before = ledger(&pool).await;
        let before_business = business(&pool).await;
        pool.close().await;
        let store = CognitiveStore::open(&layout).await.unwrap();
        assert_eq!(ledger(&store.pool).await, before);
        assert_eq!(business(&store.pool).await, before_business);
        assert_eq!(
            store
                .recovery_anchor()
                .await
                .unwrap()
                .schema_digest
                .as_str(),
            REQUIRED_SCHEMA_ORACLE_SHA256
        );
        store.close().await;
    }
}

#[path = "cognitive_legacy_transition_tests.rs"]
mod transition_tests;

#[tokio::test]
async fn completed_arm22_appends_only_the_new_guard_without_relabeling_history() {
    let (_temp, layout, pool) = fixture(21, 251).await;
    legacy_migrator(LegacyExtent::WithDestinationGuard)
        .run(&pool)
        .await
        .unwrap();
    let original = ledger(&pool).await;
    let retained = business(&pool).await;
    assert_eq!(original.len(), 22);
    pool.close().await;
    let store = CognitiveStore::open(&layout).await.unwrap();
    let migrated = ledger(&store.pool).await;
    assert_eq!(migrated.len(), 25);
    assert_eq!(&migrated[..22], original.as_slice());
    assert_eq!(migrated[22].0, 23);
    assert_eq!(migrated[22].1, "legacy pre boundary rejection insert guard");
    assert_eq!(migrated[23].0, 24);
    assert_eq!(migrated[23].1, "legacy replay grant effect");
    assert_eq!(migrated[24].0, 25);
    assert_eq!(migrated[24].1, "federation terminal revision");
    assert_eq!(business(&store.pool).await, retained);
    assert_eq!(
        store
            .recovery_anchor()
            .await
            .unwrap()
            .schema_digest
            .as_str(),
        REQUIRED_SCHEMA_ORACLE_SHA256
    );
    store.close().await;
}

#[tokio::test]
async fn source16d_original_prefixes_require_current_and_keep_their_exact_ledgers() {
    for version in 16..=20 {
        let (_temp, layout, pool) = source16d_fixture(version, 252).await;
        let original = ledger(&pool).await;
        let original_schema = schema(&pool).await;
        let retained = business(&pool).await;
        let mut transaction = pool.begin().await.unwrap();
        let recognized = legacy_lineage::recognize(&mut transaction)
            .await
            .unwrap()
            .unwrap();
        assert_eq!(recognized.version(), version);
        assert!(!recognized.is_complete());
        let cut = recovery::capture_legacy(&mut transaction, layout.agent_id(), recognized)
            .await
            .unwrap();
        assert_eq!(cut.schema_digest.as_str(), recognized.schema_digest());
        transaction.rollback().await.unwrap();
        pool.close().await;
        let result = CognitiveStore::open(&layout).await;
        assert!(matches!(result, Err(CognitiveStoreError::Corrupt(_))));
        let config = SqliteConfig::from_sqlite_home(
            AbsolutePathBuf::try_from(layout.cognitive_root().to_path_buf()).unwrap(),
        );
        let inspected = config
            .open_durable_evidence_pool(&layout.cognitive_root().join(COGNITIVE_DB_FILENAME))
            .await
            .unwrap();
        assert_eq!(ledger(&inspected).await, original);
        assert_eq!(schema(&inspected).await, original_schema);
        assert_eq!(business(&inspected).await, retained);
        assert!(
            !layout
                .cognitive_root()
                .join(COGNITIVE_ACTIVE_DB_POINTER)
                .exists()
        );
        inspected.close().await;
    }
}

#[tokio::test]
async fn source16d_recognition_rejects_mixed_changed_or_dirty_original_records() {
    for mutation in [
        "UPDATE _sqlx_migrations SET description = 'different original history' WHERE version = 16",
        "UPDATE _sqlx_migrations SET checksum = zeroblob(48) WHERE version = 17",
        "UPDATE _sqlx_migrations SET success = 0 WHERE version = 18",
        "INSERT INTO _sqlx_migrations SELECT 99, description, installed_on, success, checksum, execution_time FROM _sqlx_migrations WHERE version = 20",
    ] {
        let (_temp, _layout, pool) = source16d_fixture(20, 253).await;
        sqlx::raw_sql(mutation).execute(&pool).await.unwrap();
        let original = ledger(&pool).await;
        let mut transaction = pool.begin().await.unwrap();
        assert!(legacy_lineage::recognize(&mut transaction).await.is_err());
        transaction.rollback().await.unwrap();
        assert_eq!(ledger(&pool).await, original);
        pool.close().await;
    }
}

#[tokio::test]
async fn completed_source16d_reopens_without_rewriting_its_original_records() {
    let (_temp, layout, pool) = source16d_fixture(24, 254).await;
    let original = ledger(&pool).await;
    let retained = business(&pool).await;
    assert_eq!(original.len(), 24);
    pool.close().await;
    let store = CognitiveStore::open(&layout).await.unwrap();
    let migrated = ledger(&store.pool).await;
    assert_eq!(&migrated[..original.len()], original.as_slice());
    assert_eq!(migrated.len(), 25);
    let terminal = MIGRATOR.iter().find(|migration| migration.version == 25).unwrap();
    assert_eq!(migrated[24].0, terminal.version);
    assert_eq!(migrated[24].1, terminal.description);
    assert!(migrated[24].3);
    assert_eq!(migrated[24].4.as_slice(), terminal.checksum.as_ref());
    assert_eq!(business(&store.pool).await, retained);
    assert_eq!(
        store
            .recovery_anchor()
            .await
            .unwrap()
            .schema_digest
            .as_str(),
        REQUIRED_SCHEMA_ORACLE_SHA256
    );
    store.close().await;
}
