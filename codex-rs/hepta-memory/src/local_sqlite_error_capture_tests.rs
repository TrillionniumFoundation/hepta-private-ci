use super::CaptureStatus;
use super::ErrorSnapshot;
use super::FailurePoint;
use super::ReconstructionIssue;
use super::UnlockNotify;
use super::decode_i64;
use super::decode_optional_i64;
use super::decode_string;
use super::sqlx_error;
use super::store_error;
use sqlx::Sqlite;
use sqlx::error::ErrorKind;
use sqlx::sqlite::SqliteError;
use sqlx::sqlite::SqliteTypeInfo;

#[test]
fn detached_error_rebuilds_original_database_type_and_transparent_store_chain() {
    let error = sqlx_error(
        FailurePoint::Bind,
        UnlockNotify::Disabled,
        ErrorSnapshot {
            status: CaptureStatus::Captured,
            returned: 19,
            extended: 2067,
            message: b"UNIQUE constraint failed: event.event_id",
        },
    )
    .expect("complete capture");
    let database = error
        .as_database_error()
        .expect("original Database variant");
    assert!(database.try_downcast_ref::<SqliteError>().is_some());
    assert_eq!(
        (
            database.code().map(|code| code.into_owned()),
            database.kind()
        ),
        (Some("2067".to_owned()), ErrorKind::UniqueViolation)
    );
    let wrapped = store_error(
        FailurePoint::Bind,
        UnlockNotify::Disabled,
        ErrorSnapshot {
            status: CaptureStatus::Captured,
            returned: 19,
            extended: 2067,
            message: b"UNIQUE constraint failed: event.event_id",
        },
    )
    .expect("complete capture");
    assert_eq!(
        wrapped.to_string(),
        "cognitive store is unavailable: error returned from database: (code: 2067) UNIQUE constraint failed: event.event_id"
    );
}

#[test]
fn missing_open_handle_uses_original_io_error_not_a_fabricated_database_error() {
    let error = sqlx_error(
        FailurePoint::Open,
        UnlockNotify::Disabled,
        ErrorSnapshot {
            status: CaptureStatus::NoConnection,
            returned: 7,
            extended: -1,
            message: &[],
        },
    )
    .expect("the original open path has a specified Io error");
    let sqlx::Error::Io(error) = error else {
        panic!("expected original Io variant");
    };
    assert_eq!(
        (error.kind(), error.to_string()),
        (
            std::io::ErrorKind::OutOfMemory,
            "SQLite is unable to allocate memory to hold the sqlite3 object".to_owned(),
        )
    );
}

#[test]
fn incomplete_and_original_retry_or_panic_paths_cannot_be_reported_as_store_errors() {
    assert_eq!(
        sqlx_error(
            FailurePoint::Step,
            UnlockNotify::Disabled,
            ErrorSnapshot {
                status: CaptureStatus::Captured,
                returned: 21,
                extended: 21,
                message: b"misuse",
            },
        )
        .unwrap_err(),
        ReconstructionIssue::OriginalStepMisusePanic
    );
    assert_eq!(
        sqlx_error(
            FailurePoint::Commit,
            UnlockNotify::Enabled,
            ErrorSnapshot {
                status: CaptureStatus::Captured,
                returned: 6,
                extended: 262,
                message: b"database table is locked",
            },
        )
        .unwrap_err(),
        ReconstructionIssue::OriginalUnlockNotifyWaitRequired(FailurePoint::Commit)
    );
    assert_eq!(
        sqlx_error(
            FailurePoint::Prepare,
            UnlockNotify::Disabled,
            ErrorSnapshot {
                status: CaptureStatus::AllocationFailed,
                returned: 1,
                extended: 1,
                message: &[],
            },
        )
        .unwrap_err(),
        ReconstructionIssue::IncompleteCapture {
            status: CaptureStatus::AllocationFailed,
            returned: 1,
            extended: 1,
        }
    );
}

#[test]
fn enabled_unlock_notify_does_not_invent_a_wait_for_open_prepare_or_bind() {
    for point in [
        FailurePoint::Open,
        FailurePoint::Prepare,
        FailurePoint::Bind,
    ] {
        let error = sqlx_error(
            point,
            UnlockNotify::Enabled,
            ErrorSnapshot {
                status: CaptureStatus::Captured,
                returned: 6,
                extended: 262,
                message: b"database table is locked",
            },
        )
        .expect("original open/prepare/bind return their captured error without a notify loop");
        assert_eq!(
            error.to_string(),
            "error returned from database: (code: 262) database table is locked"
        );
        assert!(
            error
                .as_database_error()
                .unwrap()
                .try_downcast_ref::<SqliteError>()
                .is_some()
        );
    }
}

#[test]
fn string_decode_retains_actual_utf8_source_and_debug_column_index() {
    let text = SqliteTypeInfo::from_external_storage_class(3).expect("TEXT");
    let raw = [b'a', 0xff];
    let expected_source = std::str::from_utf8(&raw).unwrap_err();
    let error = decode_string("payload_json", &text, &raw).unwrap_err();
    let sqlx::Error::ColumnDecode { index, source } = error else {
        panic!("expected original ColumnDecode variant");
    };
    assert_eq!(index, "\"payload_json\"");
    assert_eq!(
        source.downcast_ref::<std::str::Utf8Error>(),
        Some(&expected_source)
    );
    assert_eq!(
        decode_string("payload_json", &text, b"a\0b").unwrap(),
        "a\0b"
    );
}

#[test]
fn type_mismatch_precedes_utf8_and_preserves_requested_option_type() {
    let blob = SqliteTypeInfo::from_external_storage_class(4).expect("BLOB");
    let error = decode_string("payload_json", &blob, &[0xff]).unwrap_err();
    let sqlx::Error::ColumnDecode { index, source } = error else {
        panic!("expected original ColumnDecode variant");
    };
    assert_eq!(index, "\"payload_json\"");
    assert_eq!(
        source.to_string(),
        sqlx::error::mismatched_types::<Sqlite, String>(&blob).to_string()
    );
    let text = SqliteTypeInfo::from_external_storage_class(3).expect("TEXT");
    let error = decode_optional_i64("authority_epoch", &text, 99).unwrap_err();
    let sqlx::Error::ColumnDecode { index, source } = error else {
        panic!("expected original ColumnDecode variant");
    };
    assert_eq!(index, "\"authority_epoch\"");
    assert_eq!(
        source.to_string(),
        sqlx::error::mismatched_types::<Sqlite, Option<i64>>(&text).to_string()
    );
}

#[test]
fn null_defaults_and_signed_boundaries_remain_for_original_business_validation() {
    let null = SqliteTypeInfo::from_external_storage_class(5).expect("NULL");
    assert_eq!(decode_string("payload_json", &null, &[0xff]).unwrap(), "");
    assert_eq!(decode_i64("generation", &null, -1).unwrap(), 0);
    assert_eq!(
        decode_optional_i64("authority_epoch", &null, -1).unwrap(),
        None
    );
    let integer = SqliteTypeInfo::from_external_storage_class(1).expect("INTEGER");
    assert_eq!(
        decode_i64("generation", &integer, i64::MIN).unwrap(),
        i64::MIN
    );
    assert_eq!(
        decode_i64("generation", &integer, i64::MAX).unwrap(),
        i64::MAX
    );
}
