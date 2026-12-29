use rustix::time::{clock_gettime, ClockId};
use sqlx::{Connection, Row, Sqlite, SqliteConnection};
use sqlx::sqlite::{SqliteConnectOptions, SqliteJournalMode, SqliteSynchronous, SqliteRow};

#[derive(Debug)]
#[allow(dead_code)]
enum CognitiveStoreError {
    Corrupt(String),
    Unavailable(String),
}
fn unavailable(error: impl std::fmt::Display) -> CognitiveStoreError {
    CognitiveStoreError::Unavailable(error.to_string())
}
fn cpu() -> u64 {
    let t = clock_gettime(ClockId::ProcessCPUTime);
    u64::try_from(t.tv_sec).unwrap() * 1_000_000_000 + u64::try_from(t.tv_nsec).unwrap()
}

/* REQUIRED_NAMES */
/* BASE_QUERY */
/* JSON_QUERY */

type Selected = (Option<i64>, Option<String>, Option<String>);
fn selected(rows: Vec<SqliteRow>) -> Vec<Selected> {
    rows.iter().map(|r| (r.try_get("schema_rowid").unwrap(),
                        r.try_get("type").unwrap(),r.try_get("sql").unwrap())).collect()
}
async fn connect(name: &str) -> SqliteConnection {
    let options = SqliteConnectOptions::new()
        .filename(name)
        .foreign_keys(true)
        .journal_mode(SqliteJournalMode::Wal)
        .synchronous(SqliteSynchronous::Full);
    SqliteConnection::connect_with(&options).await.unwrap()
}
async fn check(db: &mut SqliteConnection) -> Vec<Selected> {
    let a = selected(read_required_schema_objects(&mut *db).await.unwrap());
    let b = selected(read_candidate(&mut *db).await.unwrap());
    assert_eq!(a, b);
    assert_eq!(a.len(), 131);
    for ((name, _), row) in REQUIRED_SCHEMA_OBJECTS.iter().zip(&a) {
        let expected = sqlx::query("SELECT rowid AS schema_rowid,type,sql FROM sqlite_schema WHERE name = ?")
            .bind(*name)
            .fetch_optional(&mut *db).await.unwrap()
            .map(|v| selected(vec![v]).pop().unwrap())
            .unwrap_or((None,None,None));
        assert_eq!(row, &expected);
    }
    a
}
async fn controls(image: &[u8]) -> (String, Vec<Selected>) {
    std::fs::write("checks.sqlite", image).unwrap();
    let mut db=connect("checks.sqlite").await;
    let version: String=sqlx::query_scalar("SELECT sqlite_version()").fetch_one(&mut db).await.unwrap();
    let reference=check(&mut db).await;
    sqlx::query("CREATE TRIGGER cognitive_meta AFTER INSERT ON memory_heads BEGIN SELECT 1; END")
        .execute(&mut db).await.unwrap();
    let forward=check(&mut db).await;
    sqlx::query("PRAGMA reverse_unordered_selects=ON").execute(&mut db).await.unwrap();
    let reverse=check(&mut db).await;
    let pos=REQUIRED_SCHEMA_OBJECTS.iter().position(|(n,_)| *n=="cognitive_meta").unwrap();
    assert_eq!(forward[pos].1.as_deref(), Some("table"));
    assert_eq!(reverse[pos].1.as_deref(), Some("trigger"));
    let idx=REQUIRED_SCHEMA_OBJECTS.iter()
        .position(|(n,_)| *n=="kg_projection_generation_semantics_digest_lookup").unwrap();
    sqlx::query("DROP INDEX kg_projection_generation_semantics_digest_lookup")
        .execute(&mut db).await.unwrap();
    assert_eq!(check(&mut db).await[idx].0,None);
    sqlx::query("CREATE VIEW kg_projection_generation_semantics_digest_lookup AS SELECT 1 AS value")
        .execute(&mut db).await.unwrap();
    assert_eq!(check(&mut db).await[idx].1.as_deref(), Some("view"));
    db.close().await.unwrap();
    (version,reference)
}

async fn run() {
    let image=std::fs::read("seed.sqlite").unwrap();
    let (version,expected)=controls(&image).await;
    let mut pairs=Vec::new();
    for j in 0..4 {
        let mut elapsed=[0u64;2];
        for i in 0..64 {
            for k in 0..2 {
                let arm=(i+j+k)%2;
                let path=format!("sample-{j}-{i}-{k}.sqlite");
                std::fs::write(&path, &image).unwrap();
                let mut db=connect(&path).await;
                let ok: Vec<String>=sqlx::query_scalar("PRAGMA quick_check(1)").fetch_all(&mut db).await.unwrap();
                assert_eq!(ok,vec!["ok".to_string()]);
                assert!(sqlx::query("PRAGMA foreign_key_check").fetch_all(&mut db).await.unwrap().is_empty());
                let start=cpu();
                let rows=if arm==0 {
                    read_required_schema_objects(&mut db).await.unwrap()
                } else {
                    read_candidate(&mut db).await.unwrap()
                };
                elapsed[arm]+=cpu()-start;
                assert_eq!(selected(rows),expected);
                db.close().await.unwrap();
                std::fs::remove_file(&path).unwrap();
            }
        }
        pairs.push(elapsed);
    }
    println!("{}",serde_json::json!({"sqlite":version,"total_ns":pairs,"queries":512,
                                     "per_arm_per_pair":64,"direct_checks":655}));
}
fn main() {
    tokio::runtime::Builder::new_current_thread().enable_all().build().unwrap().block_on(run());
}
