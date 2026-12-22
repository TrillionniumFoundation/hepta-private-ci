//! Checked positional reads for the fixed 13-column compact-journal SELECT.
//!
//! Only the unchanged `load_journal` projection may use this helper. SQLx still
//! performs its original NULL, compatibility, and Decode checks. The named
//! getter's Debug-formatted column label is restored only when decoding fails;
//! its original boxed source error is moved without formatting or replacement.

use sqlx::Decode;
use sqlx::Error;
use sqlx::Row;
use sqlx::Sqlite;
use sqlx::Type;
use sqlx::sqlite::SqliteRow;

pub(super) fn try_get<'row, T>(row: &'row SqliteRow, index: usize, name: &str) -> Result<T, Error>
where
    T: Decode<'row, Sqlite> + Type<Sqlite>,
{
    row.try_get(index).map_err(|error| match error {
        Error::ColumnDecode { source, .. } => Error::ColumnDecode {
            index: format!("{name:?}"),
            source,
        },
        error => error,
    })
}

#[cfg(test)]
#[path = "local_compact_fixed_columns_tests.rs"]
mod tests;
