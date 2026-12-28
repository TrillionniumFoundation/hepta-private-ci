use super::*;
use codex_state::SqliteConfig;
use codex_utils_absolute_path::AbsolutePathBuf;
use pretty_assertions::assert_eq;
use sqlx::migrate::Migrator;

const OWNER: &str = "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12";
type MigrationRecord = (i64, String, String, bool, Vec<u8>, i64);
type TaskRecord = (
    String,
    String,
    String,
    String,
    String,
    String,
    i64,
    i64,
    i64,
);

#[derive(Clone, Copy, Debug)]
enum Profile {
    Current,
    OriginalEffect,
    OriginalPq,
    OriginalWire,
}

impl Profile {
    fn source(self) -> &'static Migrator {
        match self {
            Self::Current => &MIGRATOR,
            Self::OriginalEffect => migration_profiles::original_effect_migrator()
                .expect("retained original effect SQL"),
            Self::OriginalPq => {
                migration_profiles::original_pq_migrator().expect("retained original PQ SQL")
            }
            Self::OriginalWire => {
                migration_profiles::original_wire_migrator().expect("retained original wire SQL")
            }
        }
    }

    fn expected_catalog(self, prefix: i64) -> migration_profiles::Catalog {
        use migration_profiles::Catalog;

        // Shared SQL does not distinguish an original owner from a current one.
        // Only each published catalog's first divergent identity selects it.
        match self {
            Self::OriginalEffect if prefix >= 26 => Catalog::OriginalEffect,
            Self::OriginalPq if prefix >= 20 => Catalog::OriginalPq,
            Self::OriginalWire if prefix >= 26 => Catalog::OriginalWire,
            _ => Catalog::Current,
        }
    }

    fn has_displaced_bounded_prefix(self, prefix: i64) -> bool {
        matches!(self, Self::OriginalEffect | Self::OriginalWire) && (23..=25).contains(&prefix)
    }
}

#[derive(Debug, Eq, PartialEq)]
struct Snapshot {
    journal: Vec<MigrationRecord>,
    schema: Vec<(String, String, String, String)>,
    tasks: Vec<TaskRecord>,
    metadata: (i64, String),
    phase: String,
}

async fn inspect(home: &tempfile::TempDir) -> SqlitePool {
    let root = home.path().canonicalize().expect("canonical private root");
    SqliteConfig::new_for_testing(AbsolutePathBuf::try_from(root.clone()).expect("absolute root"))
        .open_durable_evidence_pool(&root.join(AUTOMATION_DB_FILENAME))
        .await
        .expect("open existing owner without running migrations")
}

async fn fixture(profile: Profile, prefix: i64) -> (tempfile::TempDir, SqlitePool) {
    let temporary_root = std::env::temp_dir()
        .canonicalize()
        .expect("canonical temporary root");
    let home = tempfile::tempdir_in(temporary_root).expect("isolated SQLx owner");
    create_private_directory(home.path()).expect("private owner directory");
    let pool = inspect(&home).await;
    let migrator = profile.source();
    migrator.run_to(1, &pool).await.expect("initial owner SQL");
    // Every subsequent metadata value must be emitted by the real SQL. Inserting
    // the desired prefix number after migration would manufacture its provenance.
    sqlx::query(
        "INSERT INTO automation_meta(singleton, schema_version, owner_agent_id) VALUES(1, 1, ?)",
    )
    .bind(OWNER)
    .execute(&pool)
    .await
    .expect("original owner before its migrations");
    migrator
        .run_to(prefix, &pool)
        .await
        .expect("real published SQLx prefix");
    sqlx::query(
        "INSERT INTO automation_tasks
         (task_id, owner_agent_id, thread_id, prompt, schedule_kind, state,
          next_occurrence, created_at_ms, updated_at_ms)
         VALUES('018f4f72-5f8f-7cc1-8f55-df9fb3aa2c40', ?,
                'retained-effect-profile-thread', 'retained effect profile task',
                'once', 'cancelled', 1, 10, 20)",
    )
    .bind(OWNER)
    .execute(&pool)
    .await
    .expect("nonempty original task history");
    sqlx::query("UPDATE automation_timer_lifecycle SET phase='draining' WHERE singleton=1")
        .execute(&pool)
        .await
        .expect("retained lifecycle phase");
    (home, pool)
}

async fn snapshot(pool: &SqlitePool) -> Snapshot {
    Snapshot {
        journal: sqlx::query_as(
            "SELECT version, description, CAST(installed_on AS TEXT), success, checksum, execution_time
             FROM _sqlx_migrations ORDER BY version",
        )
        .fetch_all(pool)
        .await
        .expect("all six SQLx journal columns"),
        schema: sqlx::query_as(
            "SELECT type, name, tbl_name, sql FROM main.sqlite_schema
             WHERE sql IS NOT NULL ORDER BY type, name",
        )
        .fetch_all(pool)
        .await
        .expect("exact original schema"),
        tasks: sqlx::query_as(
            "SELECT task_id, owner_agent_id, thread_id, prompt, schedule_kind, state,
                    next_occurrence, created_at_ms, updated_at_ms
             FROM automation_tasks ORDER BY task_id",
        )
        .fetch_all(pool)
        .await
        .expect("all original task values"),
        metadata: sqlx::query_as(
            "SELECT schema_version, owner_agent_id FROM automation_meta WHERE singleton=1",
        )
        .fetch_one(pool)
        .await
        .expect("original owner metadata"),
        phase: sqlx::query_scalar(
            "SELECT phase FROM automation_timer_lifecycle WHERE singleton=1",
        )
        .fetch_one(pool)
        .await
        .expect("original owner phase"),
    }
}

fn expected_original(
    profile: Profile,
    prefix: i64,
    original: &[MigrationRecord],
) -> Vec<MigrationRecord> {
    let mut expected = original.to_vec();
    if profile.has_displaced_bounded_prefix(prefix) {
        for row in &mut expected {
            row.0 = match row.0 {
                23 => 24,
                24 => 29,
                25 => 30,
                version => version,
            };
        }
    }
    expected
}

async fn assert_completed(
    store: &AutomationStore,
    profile: Profile,
    prefix: i64,
    before: &Snapshot,
) -> Snapshot {
    let after = snapshot(&store.pool).await;
    let catalog = profile.expected_catalog(prefix);
    let expected_count = if catalog == migration_profiles::Catalog::Current {
        36
    } else {
        39
    };
    assert_eq!(after.journal.len(), expected_count, "{profile:?}/{prefix}");
    let mut connection = store
        .pool
        .acquire()
        .await
        .expect("retained owner connection");
    assert_eq!(
        migration_profiles::catalog(&mut connection)
            .await
            .expect("whole persisted catalog"),
        catalog,
        "{profile:?}/{prefix}",
    );
    drop(connection);
    let expected_catalog = catalog.migrator().expect("audited target catalog");
    assert_eq!(expected_catalog.iter().count(), expected_count);
    for current in expected_catalog.iter() {
        let expected = if profile.has_displaced_bounded_prefix(prefix) {
            LEGACY_MIGRATOR
                .iter()
                .find(|original| original.version == current.version)
                .unwrap_or(current)
        } else {
            current
        };
        let actual = after
            .journal
            .iter()
            .find(|row| row.0 == expected.version)
            .expect("exact target SQL identity");
        assert_eq!(actual.1.as_str(), expected.description.as_ref());
        assert!(
            actual.3,
            "successful journal row {profile:?}/{prefix}/{}",
            actual.0
        );
        assert_eq!(actual.4.as_slice(), expected.checksum.as_ref());
    }
    for original in expected_original(profile, prefix, &before.journal) {
        let actual = after
            .journal
            .iter()
            .find(|row| row.0 == original.0)
            .expect("retained historical identity");
        assert_eq!(
            actual, &original,
            "all six original columns {profile:?}/{prefix}"
        );
    }
    assert_eq!(after.tasks, before.tasks);
    assert_eq!(
        after.metadata,
        (i64::from(AUTOMATION_SCHEMA_VERSION), OWNER.to_owned())
    );
    assert_eq!(after.phase, before.phase);
    after
}

async fn reopen_prefix(profile: Profile, prefix: i64) {
    let (home, pool) = fixture(profile, prefix).await;
    let before = snapshot(&pool).await;
    assert_eq!(before.tasks.len(), 1);
    let mut connection = pool.acquire().await.expect("original persisted catalog");
    assert_eq!(
        migration_profiles::catalog(&mut connection)
            .await
            .expect("original catalog selection"),
        profile.expected_catalog(prefix),
        "{profile:?}/{prefix}",
    );
    drop(connection);
    pool.close().await;
    let owner = AgentId::parse(OWNER).expect("owner ID");
    let store = AutomationStore::open_root(home.path().to_path_buf(), owner.clone())
        .await
        .expect("published SQL prefix completes through the real owner");
    let completed = assert_completed(&store, profile, prefix, &before).await;
    store.close().await;
    let reopened = AutomationStore::open_root(home.path().to_path_buf(), owner)
        .await
        .expect("complete catalog cold-opens through the same owner");
    let retained = assert_completed(&reopened, profile, prefix, &before).await;
    assert_eq!(
        retained, completed,
        "cold-open preserves journal, schema and data"
    );
    reopened.close().await;
}

#[tokio::test]
async fn current_sql_prefixes_route_without_claiming_a_historical_origin() {
    for prefix in (19..=31).chain([34, 35, 36, 37, 39]) {
        reopen_prefix(Profile::Current, prefix).await;
    }
}

#[tokio::test]
async fn original_effect_sql_prefixes_retain_exact_catalogs() {
    for prefix in 19..=33 {
        reopen_prefix(Profile::OriginalEffect, prefix).await;
    }
}

#[tokio::test]
async fn original_pq_sql_prefixes_retain_exact_catalogs() {
    for prefix in 19..=33 {
        reopen_prefix(Profile::OriginalPq, prefix).await;
    }
}

#[tokio::test]
async fn original_wire_sql_prefixes_retain_exact_catalogs() {
    for prefix in 19..=33 {
        reopen_prefix(Profile::OriginalWire, prefix).await;
    }
}

async fn forge_only_metadata(pool: &SqlitePool, schema: i64) {
    let mut transaction = pool
        .begin_with("BEGIN IMMEDIATE")
        .await
        .expect("private fixture mutation");
    let trigger: String = sqlx::query_scalar(
        "SELECT sql FROM main.sqlite_schema WHERE type='trigger' AND name='automation_meta_no_update'",
    )
    .fetch_one(&mut *transaction).await.expect("exact original metadata guard");
    sqlx::query("DROP TRIGGER automation_meta_no_update")
        .execute(&mut *transaction)
        .await
        .expect("private fixture fault injection");
    let changed = sqlx::query("UPDATE automation_meta SET schema_version=? WHERE singleton=1")
        .bind(schema)
        .execute(&mut *transaction)
        .await
        .expect("only the injected metadata value");
    assert_eq!(changed.rows_affected(), 1);
    // The private fixture loaded this exact trigger from its compiled migration.
    sqlx::query(sqlx::AssertSqlSafe(trigger.as_str()))
        .execute(&mut *transaction)
        .await
        .expect("restore the exact original guard");
    transaction
        .commit()
        .await
        .expect("commit only the private test fault");
}

async fn reject_metadata(profile: Profile, prefix: i64, versions: &[i64]) {
    for &schema in versions {
        let (home, pool) = fixture(profile, prefix).await;
        let original_schema = snapshot(&pool).await.schema;
        forge_only_metadata(&pool, schema).await;
        let before = snapshot(&pool).await;
        assert_eq!(before.schema, original_schema, "only metadata was forged");
        assert_eq!(before.metadata, (schema, OWNER.to_owned()));
        pool.close().await;
        assert!(
            matches!(
                AutomationStore::open_root(
                    home.path().to_path_buf(),
                    AgentId::parse(OWNER).expect("owner ID")
                )
                .await,
                Err(AutomationError::Corrupt)
            ),
            "bare metadata must be corrupt: {profile:?}/{prefix}/{schema}"
        );
        let pool = inspect(&home).await;
        assert_eq!(
            snapshot(&pool).await,
            before,
            "refusal cannot relabel or migrate the owner"
        );
        pool.close().await;
    }
}

#[tokio::test]
async fn metadata_twenty_one_accepts_each_real_published_sql_identity() {
    for (profile, prefix) in [
        (Profile::Current, 35),
        (Profile::OriginalEffect, 27),
        (Profile::OriginalPq, 21),
        (Profile::OriginalWire, 29),
    ] {
        let (home, pool) = fixture(profile, prefix).await;
        let before = snapshot(&pool).await;
        assert_eq!(before.metadata, (21, OWNER.to_owned()));
        pool.close().await;
        let store = AutomationStore::open_root(
            home.path().to_path_buf(),
            AgentId::parse(OWNER).expect("owner ID"),
        )
        .await
        .expect("actual provider-receipt SQL authorizes its metadata");
        assert_completed(&store, profile, prefix, &before).await;
        store.close().await;
    }
}

#[tokio::test]
async fn bare_current_historical_metadata_cannot_select_an_effect_catalog() {
    reject_metadata(Profile::Current, 31, &[21, 27, 30, 33]).await;
    reject_metadata(Profile::Current, 34, &[21, 27, 30, 33]).await;
}

#[tokio::test]
async fn bare_effect_metadata_requires_its_specific_published_sql() {
    reject_metadata(Profile::OriginalEffect, 26, &[21, 27, 28, 30, 31, 33, 39]).await;
}

#[tokio::test]
async fn bare_pq_metadata_requires_its_specific_published_sql() {
    reject_metadata(Profile::OriginalPq, 20, &[21, 26, 27, 28, 30, 31, 33, 39]).await;
}

#[tokio::test]
async fn bare_wire_metadata_requires_its_specific_published_sql() {
    reject_metadata(Profile::OriginalWire, 26, &[21, 26, 27, 28, 30, 31, 33, 39]).await;
}

#[tokio::test]
async fn final_owner_failure_rolls_back_catalog_selection_rebinding_and_all_data() {
    for (profile, prefix) in [
        (Profile::Current, 34),
        (Profile::OriginalEffect, 25),
        (Profile::OriginalEffect, 26),
        (Profile::OriginalPq, 20),
        (Profile::OriginalWire, 26),
    ] {
        let (home, pool) = fixture(profile, prefix).await;
        sqlx::query(
            "CREATE TRIGGER controlled_effect_owner_failure
             BEFORE INSERT ON _sqlx_migrations WHEN NEW.version=39
             BEGIN SELECT RAISE(ABORT, 'controlled final owner journal failure'); END",
        )
        .execute(&pool)
        .await
        .expect("actual last-migration write failure");
        let before = snapshot(&pool).await;
        pool.close().await;
        let owner = AgentId::parse(OWNER).expect("owner ID");
        assert!(
            matches!(
                AutomationStore::open_root(home.path().to_path_buf(), owner.clone()).await,
                Err(AutomationError::Unavailable)
            ),
            "a valid history must reach the actual SQLite failure: {profile:?}/{prefix}"
        );
        let pool = inspect(&home).await;
        assert_eq!(
            snapshot(&pool).await,
            before,
            "the entire owner transaction rolls back"
        );
        sqlx::query("DROP TRIGGER controlled_effect_owner_failure")
            .execute(&pool)
            .await
            .expect("remove only the private fault trigger");
        pool.close().await;
        let store = AutomationStore::open_root(home.path().to_path_buf(), owner.clone())
            .await
            .expect("the unchanged historical owner can retry");
        let completed = assert_completed(&store, profile, prefix, &before).await;
        store.close().await;
        let reopened = AutomationStore::open_root(home.path().to_path_buf(), owner)
            .await
            .expect("retried complete owner cold-opens");
        assert_eq!(snapshot(&reopened.pool).await, completed);
        reopened.close().await;
    }
}
