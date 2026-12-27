//! Transitional reconstruction of original SQLx errors from detached facts.
//!
//! No connection, authority, retry, transaction, or writer is created here.
//! The effect caller must retain UNKNOWN/cancellation/resource state separately.
//! Registered only by the explicit sqlite-error-capture qualification feature.
//! The safe utils boundary owns every actual C snapshot and borrowed row span.

use sqlx::Sqlite;
use sqlx::Type;
use sqlx::TypeInfo;
use sqlx::sqlite::SqliteError;
use sqlx::sqlite::SqliteTypeInfo;

use crate::local_lease_outbox::LocalLeaseOutboxError;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) enum CaptureStatus {
    NotCalled,
    Captured,
    NoConnection,
    CodeZero,
    MessageNull,
    AllocationFailed,
}

/// Borrowed only while the detached C error frame is still owned by the caller.
pub(super) struct ErrorSnapshot<'a> {
    pub status: CaptureStatus,
    pub returned: i32,
    pub extended: i32,
    pub message: &'a [u8],
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) enum FailurePoint {
    Open,
    Begin,
    Prepare,
    Bind,
    Step,
    Commit,
    Rollback,
}

/// Must come from the locked original feature route, never inferred from rc.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) enum UnlockNotify {
    Disabled,
    Enabled,
}

#[derive(Debug, Eq, PartialEq)]
pub(super) enum ReconstructionIssue {
    IncompleteCapture {
        status: CaptureStatus,
        returned: i32,
        extended: i32,
    },
    OriginalZeroCodePanic(FailurePoint),
    OriginalStepMisusePanic,
    OriginalUnlockNotifyWaitRequired(FailurePoint),
}

/// Recreate the original error object, not an error string or a success ACK.
/// Finalize/close cleanup is intentionally not an ordinary failure point: the
/// original Drop paths ignore/panic differently and must not become Store.
pub(super) fn sqlx_error(
    point: FailurePoint,
    unlock_notify: UnlockNotify,
    snapshot: ErrorSnapshot<'_>,
) -> Result<sqlx::Error, ReconstructionIssue> {
    const SQLITE_MISUSE: i32 = 21;
    const SQLITE_LOCKED_SHAREDCACHE: i32 = 262;
    if point == FailurePoint::Open && snapshot.status == CaptureStatus::NoConnection {
        return Ok(sqlx::Error::Io(std::io::Error::new(
            std::io::ErrorKind::OutOfMemory,
            "SQLite is unable to allocate memory to hold the sqlite3 object",
        )));
    }
    if point == FailurePoint::Step && snapshot.returned == SQLITE_MISUSE {
        return Err(ReconstructionIssue::OriginalStepMisusePanic);
    }
    if unlock_notify == UnlockNotify::Enabled
        && snapshot.extended == SQLITE_LOCKED_SHAREDCACHE
        && matches!(
            point,
            FailurePoint::Begin
                | FailurePoint::Step
                | FailurePoint::Commit
                | FailurePoint::Rollback
        )
    {
        return Err(ReconstructionIssue::OriginalUnlockNotifyWaitRequired(point));
    }
    if snapshot.status == CaptureStatus::CodeZero {
        return Err(ReconstructionIssue::OriginalZeroCodePanic(point));
    }
    if snapshot.status != CaptureStatus::Captured || snapshot.extended == 0 {
        return Err(ReconstructionIssue::IncompleteCapture {
            status: snapshot.status,
            returned: snapshot.returned,
            extended: snapshot.extended,
        });
    }
    let Some(error) =
        SqliteError::from_external_error_snapshot(snapshot.extended, snapshot.message)
    else {
        return Err(ReconstructionIssue::OriginalZeroCodePanic(point));
    };
    Ok(sqlx::Error::Database(Box::new(error)))
}

pub(super) fn store_error(
    point: FailurePoint,
    unlock_notify: UnlockNotify,
    snapshot: ErrorSnapshot<'_>,
) -> Result<LocalLeaseOutboxError, ReconstructionIssue> {
    let error = sqlx_error(point, unlock_notify, snapshot)?;
    Ok(crate::cognitive_store::unavailable(error).into())
}

fn compatible<T: Type<Sqlite>>(
    column: impl std::fmt::Debug + Copy,
    actual: &SqliteTypeInfo,
) -> Result<(), sqlx::Error> {
    if !actual.is_null() && !T::compatible(actual) {
        return Err(sqlx::Error::ColumnDecode {
            index: format!("{column:?}"),
            source: sqlx::error::mismatched_types::<Sqlite, T>(actual),
        });
    }
    Ok(())
}

/// `actual` must come from from_external_storage_class, and bytes must come
/// from a successful raw getter. Copy/allocation/provider failures are not
/// re-labelled as SQLx Decode errors. Stored NUL bytes remain valid text.
pub(super) fn decode_string(
    column: impl std::fmt::Debug + Copy,
    actual: &SqliteTypeInfo,
    bytes: &[u8],
) -> Result<String, sqlx::Error> {
    compatible::<String>(column, actual)?;
    if actual.is_null() {
        return Ok(String::new());
    }
    std::str::from_utf8(bytes)
        .map(str::to_owned)
        .map_err(|source| sqlx::Error::ColumnDecode {
            index: format!("{column:?}"),
            source: Box::new(source),
        })
}

pub(super) fn decode_i64(
    column: impl std::fmt::Debug + Copy,
    actual: &SqliteTypeInfo,
    integer: i64,
) -> Result<i64, sqlx::Error> {
    compatible::<i64>(column, actual)?;
    Ok(if actual.is_null() { 0 } else { integer })
}

pub(super) fn decode_optional_i64(
    column: impl std::fmt::Debug + Copy,
    actual: &SqliteTypeInfo,
    integer: i64,
) -> Result<Option<i64>, sqlx::Error> {
    compatible::<Option<i64>>(column, actual)?;
    Ok(if actual.is_null() {
        None
    } else {
        Some(integer)
    })
}

#[cfg(test)]
#[path = "local_sqlite_error_capture_tests.rs"]
mod tests;
