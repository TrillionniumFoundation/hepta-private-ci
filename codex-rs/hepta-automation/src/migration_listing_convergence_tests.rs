//! Original listing and crash-cut controls under the combined owner schema.
use pretty_assertions::assert_eq;

use super::*;

async fn historical_listing_pool(original_v20: bool) -> (SqlitePool, TempDir) {
    let (pool, home) = historical_pool(/*displaced*/ false)
        .await
        .expect("historical SQLite fixture");
    let mut connection = pool.acquire().await.expect("original listing connection");
    for migration in MIGRATOR
        .iter()
        .filter(|migration| (6..=19).contains(&migration.version))
    {
        connection
            .apply("_sqlx_migrations", migration)
            .await
            .expect("common original listing migration");
    }
    if original_v20 {
        let mut listing = MIGRATOR
            .iter()
            .find(|migration| migration.version == 29)
            .expect("unchanged original listing SQL")
            .clone();
        listing.version = 20;
        connection
            .apply("_sqlx_migrations", &listing)
            .await
            .expect("original listing version 20");
    } else {
        for migration in MIGRATOR
            .iter()
            .filter(|migration| (20..=22).contains(&migration.version))
        {
            connection
                .apply("_sqlx_migrations", migration)
                .await
                .expect("common original owner schema");
        }
        let mut bounded = LEGACY_MIGRATOR
            .iter()
            .find(|migration| migration.version == 24)
            .expect("unchanged original compound bounded SQL")
            .clone();
        bounded.version = 23;
        connection
            .apply("_sqlx_migrations", &bounded)
            .await
            .expect("original bounded version 23");
    }
    sqlx::query("INSERT INTO automation_tasks(task_id, owner_agent_id, thread_id, prompt, schedule_kind, state, next_occurrence, created_at_ms, updated_at_ms) VALUES ('018f4f72-5f8f-7cc1-8f55-df9fb3aa2c30', '018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12', 'retained-listing-thread', 'retained listing task', 'once', 'cancelled', 1, 10, 20)")
        .execute(&mut *connection)
        .await
        .expect("original listing task");
    sqlx::query("UPDATE automation_timer_lifecycle SET phase = 'draining' WHERE singleton = 1")
        .execute(&mut *connection)
        .await
        .expect("original draining owner");
    drop(connection);
    (pool, home)
}

#[tokio::test]
async fn listing_v20_owner_reopens_with_exact_original_history_and_tasks() {
    assert_listing_history_reopens(/*original_v20*/ true).await;
}

#[tokio::test]
async fn canonical_v23_owner_reopens_with_retained_history_and_tasks() {
    assert_listing_history_reopens(/*original_v20*/ false).await;
}

async fn assert_listing_history_reopens(original_v20: bool) {
    let (pool, _history_home) = historical_listing_pool(original_v20).await;
    let before: Vec<Vec<u8>> =
        sqlx::query_scalar("SELECT checksum FROM _sqlx_migrations ORDER BY version")
            .fetch_all(&pool)
            .await
            .expect("original listing checksums");
    let root = tempfile::tempdir().expect("listing destination root");
    let destination = root.path().canonicalize().expect("canonical listing path");
    sqlx::query("VACUUM INTO ?")
        .bind(
            destination
                .join(AUTOMATION_DB_FILENAME)
                .to_str()
                .expect("path"),
        )
        .execute(&pool)
        .await
        .expect("persist original listing history");
    pool.close().await;
    let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").expect("owner");
    let provider = MIGRATOR
        .iter()
        .find(|migration| migration.version == 20)
        .expect("provider SQL");
    let listing = MIGRATOR
        .iter()
        .find(|migration| migration.version == 29)
        .expect("listing SQL");
    for _ in 0..2 {
        let store = AutomationStore::open_root(destination.clone(), owner.clone())
            .await
            .expect("matching original listing owner reopens");
        let adopted: Vec<(i64, Vec<u8>)> = sqlx::query_as(
            "SELECT version, checksum FROM _sqlx_migrations WHERE version IN (20, 29) ORDER BY version",
        )
        .fetch_all(&store.pool)
        .await
        .expect("distinct provider and original listing identities");
        assert_eq!(
            adopted,
            [
                (20, provider.checksum.to_vec()),
                (29, listing.checksum.to_vec())
            ]
        );
        let checksums: Vec<Vec<u8>> =
            sqlx::query_scalar("SELECT checksum FROM _sqlx_migrations ORDER BY version")
                .fetch_all(&store.pool)
                .await
                .expect("complete canonical history");
        assert!(before.iter().all(|checksum| checksums.contains(checksum)));
        assert_eq!(checksums.len(), MIGRATOR.iter().count());
        let task: (String, String, String, i64, i64) = sqlx::query_as(
            "SELECT thread_id,prompt,state,created_at_ms,updated_at_ms FROM automation_tasks",
        )
        .fetch_one(&store.pool)
        .await
        .expect("retained original listing task");
        assert_eq!(
            task,
            (
                "retained-listing-thread".to_owned(),
                "retained listing task".to_owned(),
                "cancelled".to_owned(),
                10,
                20,
            )
        );
        let timer: (i64, String) = sqlx::query_as(
            "SELECT writer_epoch,phase FROM automation_timer_lifecycle WHERE singleton = 1",
        )
        .fetch_one(&store.pool)
        .await
        .expect("retained original timer lifecycle");
        assert_eq!(timer, (1, "draining".to_owned()));
        let schema: i64 =
            sqlx::query_scalar("SELECT schema_version FROM automation_meta WHERE singleton = 1")
                .fetch_one(&store.pool)
                .await
                .expect("final owner schema");
        assert_eq!(schema, i64::from(AUTOMATION_SCHEMA_VERSION));
        store.close().await;
    }
}

#[tokio::test]
async fn unknown_dirty_or_occupied_listing_history_is_not_relabelled() {
    for mutation in [
        "UPDATE _sqlx_migrations SET checksum = x'00' WHERE version = 20",
        "UPDATE _sqlx_migrations SET success = 0 WHERE version = 20",
        "INSERT INTO _sqlx_migrations(version,description,installed_on,success,checksum,execution_time) SELECT 29,description,installed_on,success,checksum,execution_time FROM _sqlx_migrations WHERE version = 20",
    ] {
        let (pool, _history_home) = historical_listing_pool(/*original_v20*/ true).await;
        sqlx::query(mutation)
            .execute(&pool)
            .await
            .expect("invalid original listing history");
        let before: Vec<(i64, Vec<u8>, bool)> = sqlx::query_as(
            "SELECT version,checksum,success FROM _sqlx_migrations ORDER BY version",
        )
        .fetch_all(&pool)
        .await
        .expect("before rejected listing remap");
        assert!(matches!(
            reconcile_legacy_migration_ids(&pool).await,
            Err(AutomationError::Corrupt)
        ));
        let after: Vec<(i64, Vec<u8>, bool)> = sqlx::query_as(
            "SELECT version,checksum,success FROM _sqlx_migrations ORDER BY version",
        )
        .fetch_all(&pool)
        .await
        .expect("after rejected listing remap");
        assert_eq!(after, before);
        let schema: i64 =
            sqlx::query_scalar("SELECT schema_version FROM automation_meta WHERE singleton = 1")
                .fetch_one(&pool)
                .await
                .expect("unmodified listing metadata");
        assert_eq!(schema, 20);
        pool.close().await;
    }
}

#[tokio::test]
async fn historical_disk_pool_shares_connections_but_isolates_fixtures() {
    let (canonical, canonical_home) = historical_pool(/*displaced*/ false)
        .await
        .expect("historical SQLite fixture");
    let (displaced, _displaced_home) = historical_pool(/*displaced*/ true)
        .await
        .expect("historical SQLite fixture");
    let mut first = canonical
        .acquire()
        .await
        .expect("first physical connection");
    let mut peer = tokio::time::timeout(std::time::Duration::from_secs(5), canonical.acquire())
        .await
        .expect("second connection deadline")
        .expect("second physical connection");
    let first_checksum: Vec<u8> =
        sqlx::query_scalar("SELECT checksum FROM _sqlx_migrations WHERE version = 4")
            .fetch_one(&mut *first)
            .await
            .expect("first retained history");
    let peer_checksum: Vec<u8> =
        sqlx::query_scalar("SELECT checksum FROM _sqlx_migrations WHERE version = 4")
            .fetch_one(&mut *peer)
            .await
            .expect("peer retained history");
    let displaced_checksum: Vec<u8> =
        sqlx::query_scalar("SELECT checksum FROM _sqlx_migrations WHERE version = 4")
            .fetch_one(&displaced)
            .await
            .expect("isolated retained history");
    assert_eq!(first_checksum, peer_checksum);
    assert_ne!(first_checksum, displaced_checksum);
    let expected_database = canonical_home
        .path()
        .join("historical.sqlite3")
        .canonicalize()
        .expect("canonical historical database");
    for connection in [&mut first, &mut peer] {
        let filename: String =
            sqlx::query_scalar("SELECT file FROM pragma_database_list WHERE name = 'main'")
                .fetch_one(&mut **connection)
                .await
                .expect("physical database location");
        assert_eq!(
            Path::new(&filename)
                .canonicalize()
                .expect("opened historical database"),
            expected_database,
            "both physical connections must use the same private disk fixture"
        );
    }
    drop(first);
    drop(peer);
    canonical.close().await;
    displaced.close().await;
}

const MIGRATION_CRASH_ROOT: &str = "HEPTA_AUTOMATION_MIGRATION_CRASH_ROOT";
const MIGRATION_CRASH_CUT: &str = "HEPTA_AUTOMATION_MIGRATION_CRASH_CUT";
const RETAINED_TASK: &str = "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c30";

#[tokio::test]
async fn migration_crash_worker() {
    let Some(root) = std::env::var_os(MIGRATION_CRASH_ROOT) else {
        return;
    };
    let root = std::path::PathBuf::from(root);
    let cut: i64 = std::env::var(MIGRATION_CRASH_CUT)
        .expect("cut")
        .parse()
        .expect("version");
    let path = root.join(AUTOMATION_DB_FILENAME);
    let pool = SqliteConfig::from_sqlite_home(
        AbsolutePathBuf::try_from(root.clone()).expect("absolute crash-fixture root"),
    )
    .open_durable_evidence_pool(&path)
    .await
    .expect("historical on-disk owner");
    let mut connection = pool.acquire().await.expect("historical connection");
    connection
        .ensure_migrations_table("_sqlx_migrations")
        .await
        .expect("migration table");
    for migration in MIGRATOR.iter().filter(|migration| migration.version <= 3) {
        connection
            .apply("_sqlx_migrations", migration)
            .await
            .expect("historical schema");
    }
    drop(connection);
    sqlx::query(
        "INSERT INTO automation_meta VALUES (1, 3, '018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12')",
    )
    .execute(&pool)
    .await
    .expect("historical owner identity");
    sqlx::query("INSERT INTO automation_tasks(task_id, owner_agent_id, thread_id, prompt, schedule_kind, state, next_occurrence, created_at_ms, updated_at_ms) VALUES (?, '018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12', 'retained-thread', 'retained-cancelled-task', 'once', 'cancelled', 2, 10, 20)")
        .bind(RETAINED_TASK).execute(&pool).await.expect("committed historical task");
    sqlx::query("INSERT INTO automation_runs(task_id, occurrence, scheduled_for_ms, client_user_message_id, state) VALUES (?, 1, 15, 'retained-client-id', 'cancelled')")
        .bind(RETAINED_TASK).execute(&pool).await.expect("committed historical occurrence");
    let mut connection = pool.acquire().await.expect("migration connection");
    // Use the actual SQLx migration transaction/checksum implementation used by
    // the product opener. Crash after each possible committed migration prefix.
    for migration in MIGRATOR
        .iter()
        .filter(|migration| migration.version > 3 && migration.version <= cut)
    {
        connection
            .apply("_sqlx_migrations", migration)
            .await
            .expect("committed migration");
    }
    std::process::exit(37);
}

#[tokio::test]
async fn every_committed_migration_prefix_recovers_retained_history_after_process_loss() {
    for cut in MIGRATOR
        .iter()
        .filter(|migration| migration.version >= 3)
        .map(|migration| migration.version)
    {
        let temp = tempfile::tempdir().expect("private migration root");
        let root = temp
            .path()
            .canonicalize()
            .expect("canonical migration root");
        let stdout = root.join("migration.stdout");
        let stderr = root.join("migration.stderr");
        let mut child =
            std::process::Command::new(std::env::current_exe().expect("test executable"))
                .args([
                    "--exact",
                    "store::migration_convergence_tests::listing::migration_crash_worker",
                    "--nocapture",
                ])
                .env(MIGRATION_CRASH_ROOT, &root)
                .env(MIGRATION_CRASH_CUT, cut.to_string())
                .stdout(std::fs::File::create(&stdout).expect("child stdout"))
                .stderr(std::fs::File::create(&stderr).expect("child stderr"))
                .spawn()
                .expect("migration process");
        let deadline = std::time::Instant::now() + std::time::Duration::from_secs(10);
        let status = loop {
            if let Some(status) = child.try_wait().expect("observe owned migration process") {
                break status;
            }
            if std::time::Instant::now() >= deadline {
                // The child can exit between try_wait and kill. Reap it even
                // if kill reports that race instead of panicking beforehand.
                let killed = child.kill();
                let reaped = child.wait();
                panic!(
                    "migration process exceeded its 10-second budget at cut {cut}: \
                     kill={killed:?}, reap={reaped:?}"
                );
            }
            std::thread::sleep(std::time::Duration::from_millis(10));
        };
        assert_eq!(
            status.code(),
            Some(37),
            "cut {cut}: {} {}",
            std::fs::read_to_string(stdout).expect("child stdout"),
            std::fs::read_to_string(stderr).expect("child stderr")
        );
        let owner = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").expect("owner");
        let store = AutomationStore::open_root(root, owner)
            .await
            .expect("ordinary owner recovery");
        let task: (String, String, i64, i64, i64) = sqlx::query_as("SELECT prompt,state,next_occurrence,created_at_ms,updated_at_ms FROM automation_tasks WHERE task_id=?")
            .bind(RETAINED_TASK).fetch_one(&store.pool).await.expect("retained task");
        assert_eq!(
            task,
            (
                "retained-cancelled-task".to_owned(),
                "cancelled".to_owned(),
                2,
                10,
                20
            ),
            "cut {cut}"
        );
        let occurrence: (String, String, i64) = sqlx::query_as("SELECT client_user_message_id,state,scheduled_for_ms FROM automation_runs WHERE task_id=? AND occurrence=1")
            .bind(RETAINED_TASK).fetch_one(&store.pool).await.expect("retained occurrence");
        assert_eq!(
            occurrence,
            ("retained-client-id".to_owned(), "cancelled".to_owned(), 15),
            "cut {cut}"
        );
        let versions: Vec<i64> = sqlx::query_scalar(
            "SELECT version FROM _sqlx_migrations WHERE success=1 ORDER BY version",
        )
        .fetch_all(&store.pool)
        .await
        .expect("complete migration history");
        assert_eq!(
            versions,
            MIGRATOR
                .iter()
                .map(|migration| migration.version)
                .collect::<Vec<_>>()
        );
        store.close().await;
    }
}
