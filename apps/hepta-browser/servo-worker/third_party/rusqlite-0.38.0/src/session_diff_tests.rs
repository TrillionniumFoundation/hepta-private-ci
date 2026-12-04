use fallible_streaming_iterator::FallibleStreamingIterator;

use super::Session;
use crate::ffi;
use crate::hooks::Action;
use crate::hooks::AuthContext;
use crate::hooks::Authorization;
use crate::Connection;
use crate::Error;
use crate::Result;

#[test]
fn missing_source_schema_returns_the_sqlite_error() -> Result<()> {
    let db = Connection::open_in_memory()?;
    db.execute_batch("CREATE TABLE items(id INTEGER PRIMARY KEY, value TEXT);")?;
    let mut session = Session::new(&db)?;
    session.attach(Some("items"))?;

    let error = session.diff::<&str, &str>("missing", "items").unwrap_err();
    assert_eq!(
        error,
        Error::SqliteFailure(
            ffi::Error::new(ffi::SQLITE_SCHEMA),
            Some("no such table: missing.items".to_owned())
        )
    );
    assert!(session.is_empty());
    Ok(())
}

#[test]
fn denied_source_query_returns_an_error_without_a_message() -> Result<()> {
    let db = Connection::open_in_memory()?;
    db.execute_batch(
        "CREATE TABLE items(id INTEGER PRIMARY KEY, value TEXT);
         ATTACH ':memory:' AS baseline;
         CREATE TABLE baseline.items(id INTEGER PRIMARY KEY, value TEXT);",
    )?;
    let mut session = Session::new(&db)?;
    session.attach(Some("items"))?;
    session.diff::<&str, &str>("baseline", "items")?;
    db.authorizer(Some(|_: AuthContext<'_>| Authorization::Deny))?;

    let error = session.diff::<&str, &str>("baseline", "items").unwrap_err();
    assert_eq!(
        error,
        Error::SqliteFailure(ffi::Error::new(ffi::SQLITE_AUTH), None)
    );
    assert!(session.is_empty());
    Ok(())
}

#[test]
fn incompatible_source_table_returns_the_sqlite_error() -> Result<()> {
    let db = Connection::open_in_memory()?;
    db.execute_batch(
        "CREATE TABLE items(id INTEGER PRIMARY KEY, value TEXT);
         ATTACH ':memory:' AS baseline;
         CREATE TABLE baseline.items(id INTEGER PRIMARY KEY, other TEXT);",
    )?;
    let mut session = Session::new(&db)?;
    session.attach(Some("items"))?;

    let error = session.diff::<&str, &str>("baseline", "items").unwrap_err();
    assert_eq!(
        error,
        Error::SqliteFailure(
            ffi::Error::new(ffi::SQLITE_SCHEMA),
            Some("table schemas do not match".to_owned())
        )
    );
    assert!(session.is_empty());
    Ok(())
}

#[test]
fn compatible_source_records_the_difference() -> Result<()> {
    let db = Connection::open_in_memory()?;
    db.execute_batch(
        "CREATE TABLE items(id INTEGER PRIMARY KEY, value TEXT);
         ATTACH ':memory:' AS baseline;
         CREATE TABLE baseline.items(id INTEGER PRIMARY KEY, value TEXT);
         INSERT INTO items VALUES (7, 'current');",
    )?;
    let mut session = Session::new(&db)?;
    session.attach(Some("items"))?;
    session.diff::<&str, &str>("baseline", "items")?;

    let changeset = session.changeset()?;
    let mut changes = changeset.iter()?;
    let change = changes.next()?.expect("the inserted row is recorded");
    assert_eq!(change.op()?.code(), Action::SQLITE_INSERT);
    assert_eq!(change.new_value(0)?.as_i64()?, 7);
    assert_eq!(change.new_value(1)?.as_str()?, "current");
    assert!(changes.next()?.is_none());
    Ok(())
}
