//! Explicit transitional C -> original SQLx -> Store consumer.
//!
//! The effect result stays borrowed beside the reconstructed error. Neither
//! this conversion nor a successful error comparison resolves commit UNKNOWN.
//! The existing LocalLeaseOutbox writer and SQLx effect driver are unchanged.

use codex_utils_hia_native::sqlite_error_capture::BoundaryError;
use codex_utils_hia_native::sqlite_error_capture::Effect;
use codex_utils_hia_native::sqlite_error_capture::ErrorSlot;
use codex_utils_hia_native::sqlite_error_capture::ResultSnapshot;
use codex_utils_hia_native::sqlite_error_capture::Row;
use sqlx::sqlite::SqliteTypeInfo;

use crate::local_sqlite_error_capture::CaptureStatus;
use crate::local_sqlite_error_capture::ErrorSnapshot;
use crate::local_sqlite_error_capture::FailurePoint;
use crate::local_sqlite_error_capture::ReconstructionIssue;
use crate::local_sqlite_error_capture::UnlockNotify;

#[derive(Debug)]
pub(crate) enum ConsumerIssue {
    Boundary(BoundaryError),
    CaptureUnavailable,
    MismatchedEffect,
    Reconstruction(ReconstructionIssue),
}

impl From<BoundaryError> for ConsumerIssue {
    fn from(error: BoundaryError) -> Self {
        Self::Boundary(error)
    }
}

pub(crate) struct CapturedFailure<'a> {
    pub effect: &'a ResultSnapshot,
    pub error: sqlx::Error,
}

/// Bind/primary/cleanup are distinct. A cleanup rc never replaces the original
/// error, and an unavailable snapshot never becomes an invented Store error.
pub(crate) fn captured_failure<'a>(
    effect: &'a Effect,
    point: FailurePoint,
    unlock_notify: UnlockNotify,
) -> Result<CapturedFailure<'a>, ConsumerIssue> {
    let result = effect
        .result
        .as_ref()
        .ok_or(ConsumerIssue::CaptureUnavailable)?;
    if effect.returned != 0 || result.bridge_status != 0 || result.semantic_code != 0 {
        return Err(ConsumerIssue::MismatchedEffect);
    }
    let (request, acknowledgements, slot, returned): (u64, &[u64], ErrorSlot, i32) = match point {
        FailurePoint::Open => (1, &[3, 25], ErrorSlot::Primary, result.sqlite_rc),
        FailurePoint::Begin => (4, &[6, 25], ErrorSlot::Primary, result.sqlite_rc),
        FailurePoint::Prepare => (7, &[9, 25], ErrorSlot::Primary, result.sqlite_rc),
        FailurePoint::Bind => (7, &[9, 25], ErrorSlot::Bind, result.bind_sqlite_rc),
        FailurePoint::Step => (10, &[13, 25], ErrorSlot::Primary, result.sqlite_rc),
        FailurePoint::Commit => (17, &[19, 25], ErrorSlot::Primary, result.sqlite_rc),
        FailurePoint::Rollback => (21, &[25], ErrorSlot::Primary, result.sqlite_rc),
    };
    if result.request_event != request
        || !acknowledgements.contains(&result.acknowledgement_event)
        || matches!(returned, 0 | 100 | 101)
        || (point == FailurePoint::Bind
            && (result.sqlite_rc != 0 || result.data_status != 3 || result.failed_bind_index == 0))
    {
        return Err(ConsumerIssue::MismatchedEffect);
    }
    let errors = effect
        .errors
        .as_ref()
        .map_err(|_| ConsumerIssue::CaptureUnavailable)?;
    let facts = &errors[slot as usize];
    if facts.returned != returned {
        return Err(ConsumerIssue::MismatchedEffect);
    }
    let status = match facts.capture_status {
        0 => CaptureStatus::NotCalled,
        1 => CaptureStatus::Captured,
        2 => CaptureStatus::NoConnection,
        3 => CaptureStatus::CodeZero,
        4 => CaptureStatus::MessageNull,
        5 => CaptureStatus::AllocationFailed,
        _ => return Err(ConsumerIssue::CaptureUnavailable),
    };
    let error = crate::local_sqlite_error_capture::sqlx_error(
        point,
        unlock_notify,
        ErrorSnapshot {
            status,
            returned: facts.returned,
            extended: facts.extended,
            message: &facts.message,
        },
    )
    .map_err(ConsumerIssue::Reconstruction)?;
    Ok(CapturedFailure {
        effect: result,
        error,
    })
}

#[derive(Debug)]
pub(crate) enum ColumnFailure {
    Boundary(BoundaryError),
    Sqlx(sqlx::Error),
}
impl From<BoundaryError> for ColumnFailure {
    fn from(error: BoundaryError) -> Self {
        Self::Boundary(error)
    }
}
impl From<sqlx::Error> for ColumnFailure {
    fn from(error: sqlx::Error) -> Self {
        Self::Sqlx(error)
    }
}

fn column_type(row: &Row, index: usize) -> Result<(i32, SqliteTypeInfo), ColumnFailure> {
    let storage = row.storage_type(index)?;
    let actual = SqliteTypeInfo::from_external_storage_class(storage)
        .ok_or_else(|| BoundaryError::Rejected("unrecognized SQLite storage class".into()))?;
    Ok((storage, actual))
}

pub(crate) fn row_string(row: &Row, index: usize, name: &str) -> Result<String, ColumnFailure> {
    let (storage, actual) = column_type(row, index)?;
    // Do not call a converting getter before original SQLx compatibility.
    // The original decoder constructs its original type error on this path.
    let bytes = if matches!(storage, 3 | 5) {
        row.text_bytes(index)?
    } else {
        &[]
    };
    Ok(crate::local_sqlite_error_capture::decode_string(
        name, &actual, bytes,
    )?)
}

pub(crate) fn row_i64(row: &Row, index: usize, name: &str) -> Result<i64, ColumnFailure> {
    let (storage, actual) = column_type(row, index)?;
    let integer = if matches!(storage, 1 | 5) {
        row.integer(index)?
    } else {
        0
    };
    Ok(crate::local_sqlite_error_capture::decode_i64(
        name, &actual, integer,
    )?)
}

pub(crate) fn row_optional_i64(
    row: &Row,
    index: usize,
    name: &str,
) -> Result<Option<i64>, ColumnFailure> {
    let (storage, actual) = column_type(row, index)?;
    let integer = if matches!(storage, 1 | 5) {
        row.integer(index)?
    } else {
        0
    };
    Ok(crate::local_sqlite_error_capture::decode_optional_i64(
        name, &actual, integer,
    )?)
}

#[cfg(test)]
#[path = "local_sqlite_error_bridge_tests.rs"]
mod tests;
