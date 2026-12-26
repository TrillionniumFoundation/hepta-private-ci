//! Original SQLx column-index and scalar decoding for fixed reconcile rows.
//!
//! The C bridge owns each detached row. This module performs no SQLite effect,
//! transaction decision, retry, or cleanup. Bounds/name resolution precedes
//! storage-class checks, and SQLx errors retain the original index Debug.

use std::fmt;

use codex_utils_hia_native::sqlite_error_capture::BoundaryError;
use codex_utils_hia_native::sqlite_error_capture::Row;
use sqlx::sqlite::SqliteTypeInfo;

use crate::local_sqlite_error_bridge::ColumnFailure;

#[derive(Clone, Copy)]
pub(crate) enum Column<'a> {
    Ordinal(usize),
    Name(&'a str),
}

impl fmt::Debug for Column<'_> {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Ordinal(index) => fmt::Debug::fmt(index, formatter),
            Self::Name(name) => fmt::Debug::fmt(name, formatter),
        }
    }
}

const LEASE_COLUMNS: &[&str] = &[
    "lease_sequence",
    "owner_agent_id",
    "generation",
    "fencing_token",
    "state",
    "authority_epoch",
    "owner_epoch",
    "lease_expires_at_unix_seconds",
    "previous_sha256",
    "lease_sha256",
];
const EVENT_COLUMNS: &[&str] = &[
    "event_sequence",
    "event_id",
    "occurrence_key",
    "owner_agent_id",
    "generation",
    "fencing_token",
    "event_kind",
    "payload_json",
    "payload_sha256",
    "previous_sha256",
    "event_sha256",
];
const OUTBOX_COLUMNS: &[&str] = &[
    "outbox_sequence",
    "outbox_id",
    "event_id",
    "occurrence_key",
    "owner_agent_id",
    "generation",
    "fencing_token",
    "topic",
    "payload_json",
    "payload_sha256",
    "previous_sha256",
    "outbox_sha256",
];

fn index(row: &Row, column: Column<'_>) -> Result<usize, ColumnFailure> {
    let len = row.column_count();
    match column {
        Column::Ordinal(index) => {
            if index >= len {
                return Err(sqlx::Error::ColumnIndexOutOfBounds { len, index }.into());
            }
            Ok(index)
        }
        Column::Name(name) => {
            // These are the locked SQL SELECT lists, not arbitrary statement
            // metadata. The SQL8 expression label is also compared with the
            // locked provider's actual column name by the native row tests.
            let names = match row.statement_id() {
                1 => LEASE_COLUMNS,
                2 | 4 | 5 | 7 => EVENT_COLUMNS,
                3 => OUTBOX_COLUMNS,
                6 => &["state"],
                8 => &["MAX(event_sequence)"],
                9 => &["event_sha256"],
                other => {
                    return Err(BoundaryError::Rejected(format!(
                        "no fixed SELECT metadata for statement {other}"
                    ))
                    .into());
                }
            };
            if names.len() != len {
                return Err(BoundaryError::Rejected(
                    "fixed SELECT metadata differs from the actual row extent".into(),
                )
                .into());
            }
            names
                .iter()
                .position(|candidate| *candidate == name)
                .ok_or_else(|| sqlx::Error::ColumnNotFound(name.to_owned()).into())
        }
    }
}

fn column_type(
    row: &Row,
    column: Column<'_>,
) -> Result<(usize, i32, SqliteTypeInfo), ColumnFailure> {
    let index = index(row, column)?;
    let storage = row.storage_type(index)?;
    let actual = SqliteTypeInfo::from_external_storage_class(storage)
        .ok_or_else(|| BoundaryError::Rejected("unrecognized SQLite storage class".into()))?;
    Ok((index, storage, actual))
}

pub(crate) fn string(row: &Row, column: Column<'_>) -> Result<String, ColumnFailure> {
    let (index, storage, actual) = column_type(row, column)?;
    let bytes = if matches!(storage, 3 | 5) {
        row.text_bytes(index)?
    } else {
        &[]
    };
    Ok(crate::local_sqlite_error_capture::decode_string(
        column, &actual, bytes,
    )?)
}

pub(crate) fn integer(row: &Row, column: Column<'_>) -> Result<i64, ColumnFailure> {
    let (index, storage, actual) = column_type(row, column)?;
    let value = if matches!(storage, 1 | 5) {
        row.integer(index)?
    } else {
        0
    };
    Ok(crate::local_sqlite_error_capture::decode_i64(
        column, &actual, value,
    )?)
}

pub(crate) fn optional_integer(
    row: &Row,
    column: Column<'_>,
) -> Result<Option<i64>, ColumnFailure> {
    let (index, storage, actual) = column_type(row, column)?;
    let value = if matches!(storage, 1 | 5) {
        row.integer(index)?
    } else {
        0
    };
    Ok(crate::local_sqlite_error_capture::decode_optional_i64(
        column, &actual, value,
    )?)
}

/// The scalar tuple's original FromRow reads ordinal zero. No row and a
/// present NULL value remain distinct; no business sequence check occurs here.
pub(crate) fn sequence_scalar(rows: &[Row]) -> Result<Option<i64>, ColumnFailure> {
    let row = rows.first().ok_or(sqlx::Error::RowNotFound)?;
    if row.statement_id() != 8 {
        return Err(
            BoundaryError::Rejected("SQL8 scalar received another statement's row".into()).into(),
        );
    }
    optional_integer(row, Column::Ordinal(0))
}

pub(crate) fn head_scalar(rows: &[Row]) -> Result<Option<String>, ColumnFailure> {
    let Some(row) = rows.first() else {
        return Ok(None);
    };
    if row.statement_id() != 9 {
        return Err(
            BoundaryError::Rejected("SQL9 scalar received another statement's row".into()).into(),
        );
    }
    string(row, Column::Ordinal(0)).map(Some)
}
