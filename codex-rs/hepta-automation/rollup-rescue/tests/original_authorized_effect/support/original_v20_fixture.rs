//! Build the actual original v20 catalog using its published SQL.
//! The retained facts come from the real owner execution in the parent test.
//! No applied migration row or checksum is relabelled as an older release.

use super::*;
use pretty_assertions::assert_eq;
use sqlx::QueryBuilder;
use sqlx::Row;
use sqlx::Sqlite;

static CURRENT: sqlx::migrate::Migrator = sqlx::migrate!("./migrations");
static ORIGINAL_PQ: sqlx::migrate::Migrator = sqlx::migrate!("./migrations/pq_original");

fn identifier(value: &str) -> String {
    assert!(
        value
            .bytes()
            .all(|byte| byte.is_ascii_alphanumeric() || byte == b'_'),
        "compiled migration uses an ordinary identifier"
    );
    format!("\"{value}\"")
}

pub(super) async fn restore_original_v20(store: &AutomationStore, retain_recovery_material: bool) {
    let source = store.path();
    let parent = source.parent().expect("real owner directory");
    let legacy_path = parent.join("original-pq-v20-fixture.sqlite3");
    assert!(
        !legacy_path.exists(),
        "fixture does not replace another database"
    );
    let migrations = CURRENT
        .iter()
        .filter(|migration| migration.version <= 19)
        .chain(
            ORIGINAL_PQ
                .iter()
                .filter(|migration| migration.version == 20),
        )
        .cloned()
        .collect();
    let original = sqlx::migrate::Migrator::with_migrations(migrations);
    let version = if retain_recovery_material { 20 } else { 19 };
    let pool = SqliteConfig::from_sqlite_home(
        AbsolutePathBuf::from_absolute_path(parent).expect("owner directory"),
    )
    .open_durable_evidence_pool(&legacy_path)
    .await
    .expect("new original database");
    original
        .run_to(version, &pool)
        .await
        .expect("actual original migration prefix");

    {
        let mut connection = pool.acquire().await.expect("original fixture writer");
        sqlx::query("ATTACH DATABASE ? AS actual_current")
            .bind(source.to_str().expect("fixture path"))
            .execute(&mut *connection)
            .await
            .expect("attach the closed owner database");
        sqlx::query("BEGIN IMMEDIATE")
            .execute(&mut *connection)
            .await
            .expect("fixture transaction");
        sqlx::query("PRAGMA defer_foreign_keys=ON")
            .execute(&mut *connection)
            .await
            .expect("check original foreign keys at commit");
        sqlx::query(
            "INSERT INTO automation_meta (singleton,schema_version,owner_agent_id) VALUES (1,?,?)",
        )
        .bind(version)
        .bind(store.owner_agent_id().as_str())
        .execute(&mut *connection)
        .await
        .expect("same actual durable owner");
        let tables: Vec<String> = sqlx::query_scalar(
            "SELECT name FROM main.sqlite_schema WHERE type='table'
             AND name NOT LIKE 'sqlite_%' AND name NOT IN ('_sqlx_migrations','automation_meta')
             ORDER BY rowid",
        )
        .fetch_all(&mut *connection)
        .await
        .expect("actual original tables");
        for table in tables {
            let name = identifier(&table);
            let mut count = QueryBuilder::<Sqlite>::new("SELECT count(*) FROM main.");
            count.push(&name);
            let initialized: i64 = count
                .build()
                .fetch_one(&mut *connection)
                .await
                .expect("original bootstrap rows")
                .try_get(0)
                .expect("original row count");
            if initialized != 0 {
                // The migration owns its initial timer lifecycle row. It is
                // unrelated to the effect history asserted by this fixture.
                assert_eq!(table, "automation_timer_lifecycle");
                continue;
            }
            let mut column_query = QueryBuilder::<Sqlite>::new("PRAGMA main.table_info(");
            column_query.push(&name).push(")");
            let rows = column_query
                .build()
                .fetch_all(&mut *connection)
                .await
                .expect("original columns");
            let columns = rows
                .into_iter()
                .map(|row| identifier(&row.try_get::<String, _>("name").expect("column name")))
                .collect::<Vec<_>>()
                .join(",");
            let mut copy = QueryBuilder::<Sqlite>::new("INSERT INTO main.");
            copy.push(&name)
                .push(" (")
                .push(&columns)
                .push(") SELECT ")
                .push(&columns)
                .push(" FROM actual_current.")
                .push(&name);
            copy.build()
                .execute(&mut *connection)
                .await
                .expect("retain original owner facts");
        }
        sqlx::query("COMMIT")
            .execute(&mut *connection)
            .await
            .expect("validate original snapshot");
        sqlx::query("DETACH DATABASE actual_current")
            .execute(&mut *connection)
            .await
            .expect("release current snapshot");
    }
    // A pre-v20 row acquires NULL key/wire by the real ALTER TABLE migration.
    // The original INSERT guard is created only after those historical rows.
    if !retain_recovery_material {
        original
            .run_to(20, &pool)
            .await
            .expect("actual v19 to v20 migration");
    }
    sqlx::query("PRAGMA wal_checkpoint(TRUNCATE)")
        .execute(&pool)
        .await
        .expect("flush original fixture");
    pool.close().await;
    for suffix in ["-wal", "-shm"] {
        let sidecar = source.with_file_name(format!(
            "{}{suffix}",
            source.file_name().expect("database file").to_string_lossy()
        ));
        assert!(
            !sidecar.exists(),
            "all current owner connections were closed"
        );
    }
    std::fs::rename(&legacy_path, source).expect("install the actual original fixture");
}
