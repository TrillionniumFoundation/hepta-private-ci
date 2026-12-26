//! SDK's disposable derived cache must migrate without touching Hepta state.
use matrix_sdk_sqlite::SqliteEventCacheStore;
use pretty_assertions::assert_eq;
use rusqlite::Connection;

#[tokio::test]
async fn sdk018_derived_cache_migrates_and_reopens() -> Result<(), Box<dyn std::error::Error>> {
    let fixture = tempfile::tempdir()?;
    let path = fixture.path().join("matrix-sdk-event-cache.sqlite3");
    {
        let db = Connection::open(&path)?;
        db.execute_batch(include_str!("support/sdk018_event_cache.sql"))?;
        let version: Vec<u8> =
            db.query_row("SELECT value FROM kv WHERE key='version'", [], |row| {
                row.get(/*idx*/ 0)
            })?;
        assert_eq!(version, vec![14]);
        assert_eq!(
            db.query_row("SELECT COUNT(*) FROM events", [], |row| row
                .get::<_, i64>(/*idx*/ 0))?,
            1
        );
    }
    let authoritative = fixture.path().join("hepta-authoritative-sentinel");
    std::fs::write(
        &authoritative,
        b"durable cursor and authorization remain owned by Hepta",
    )?;
    let store = SqliteEventCacheStore::open(fixture.path(), /*passphrase*/ None).await?;
    store.close().await?;
    store.reopen().await?;
    store.close().await?;
    let reopened = SqliteEventCacheStore::open(fixture.path(), /*passphrase*/ None).await?;
    reopened.close().await?;
    let db = Connection::open(&path)?;
    assert_eq!(
        db.query_row("SELECT COUNT(*) FROM events", [], |row| row
            .get::<_, i64>(/*idx*/ 0))?,
        0
    );
    let version: Vec<u8> = db.query_row("SELECT value FROM kv WHERE key='version'", [], |row| {
        row.get(/*idx*/ 0)
    })?;
    // SDK 0.20.1 advances the disposable cache through migrations 19 and 20.
    assert_eq!(version, vec![20]);
    assert_eq!(
        db.query_row(
            "SELECT COUNT(*) FROM pragma_table_info('events') \
             WHERE (name='timestamp' AND type='INTEGER') \
                OR (name='state_key' AND type='BLOB')",
            [],
            |row| row.get::<_, i64>(/*idx*/ 0),
        )?,
        2
    );
    assert_eq!(
        db.query_row(
            "SELECT COUNT(*) FROM sqlite_schema \
             WHERE type='index' AND name IN \
             ('events_timestamp_idx', 'events_state_key_timestamp_idx')",
            [],
            |row| row.get::<_, i64>(/*idx*/ 0),
        )?,
        2
    );
    assert_eq!(
        db.query_row("PRAGMA integrity_check", [], |row| row
            .get::<_, String>(/*idx*/ 0))?,
        "ok"
    );
    assert_eq!(
        std::fs::read(authoritative)?,
        b"durable cursor and authorization remain owned by Hepta"
    );
    Ok(())
}
