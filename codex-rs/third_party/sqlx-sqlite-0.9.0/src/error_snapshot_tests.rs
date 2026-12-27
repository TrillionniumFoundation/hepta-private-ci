use super::SqliteError;
use libsqlite3_sys::SQLITE_CONSTRAINT_UNIQUE;
use libsqlite3_sys::SQLITE_ERROR;
use sqlx_core::error::DatabaseError;
use sqlx_core::error::ErrorKind;

#[test]
fn detached_extended_error_retains_original_type_behavior() {
    let mut original_message = b"UNIQUE constraint failed: event.event_id".to_vec();
    let error =
        SqliteError::from_external_error_snapshot(SQLITE_CONSTRAINT_UNIQUE, &original_message)
            .expect("nonzero error snapshot");
    original_message.fill(b'x');
    assert_eq!(
        (
            error.code().map(|code| code.into_owned()),
            error.message().to_owned(),
            error.kind(),
            error.to_string(),
        ),
        (
            Some("2067".to_owned()),
            "UNIQUE constraint failed: event.event_id".to_owned(),
            ErrorKind::UniqueViolation,
            "(code: 2067) UNIQUE constraint failed: event.event_id".to_owned(),
        )
    );
}

#[test]
fn detached_message_uses_original_lossy_utf8_semantics() {
    let error = SqliteError::from_external_error_snapshot(SQLITE_ERROR, &[b'a', 0xff, b'b'])
        .expect("nonzero error snapshot");
    assert_eq!(
        (error.message(), error.to_string(), error.kind()),
        (
            "a\u{fffd}b",
            "(code: 1) a\u{fffd}b".to_owned(),
            ErrorKind::Other
        )
    );
}

#[test]
fn zero_code_cannot_be_invented_into_a_database_error() {
    assert!(SqliteError::from_external_error_snapshot(0, b"stale message").is_none());
}
