//! Decode stored row identities against values verified in this snapshot.

use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use sqlx::Row;
use sqlx::sqlite::SqliteRow;

use super::LocalLeaseOutboxError;
use super::corrupt;

/// Each caller supplies the canonical output freshly computed from this row
/// or its fully verified predecessor in the same transaction.
/// An exact match proves the stored string has the same canonical format, so
/// it need not be parsed again. Mismatches retain the original parser error
/// before the original field-specific mismatch error. No prior snapshot or
/// stored digest authorizes this comparison.
pub(super) fn checked_digest_from_row(
    row: &SqliteRow,
    column: impl sqlx::ColumnIndex<SqliteRow> + Copy,
    recomputed: Sha256Digest,
    mismatch: &str,
) -> Result<Sha256Digest, LocalLeaseOutboxError> {
    // Use the checked borrowed decoder for the common exact match. On any
    // mismatch or decoding failure, retain the original owned decoder and
    // parser below, including their exact error classification and messages.
    if row
        .try_get::<&str, _>(column)
        .is_ok_and(|value| value == recomputed.as_str())
    {
        return Ok(recomputed);
    }
    let value: String = row
        .try_get(column)
        .map_err(crate::cognitive_store::unavailable)?;
    if value == recomputed.as_str() {
        return Ok(recomputed);
    }
    Sha256Digest::parse(value).map_err(corrupt)?;
    Err(corrupt(mismatch))
}

/// Reuse the caller's validated owner only for an exact stored-text match.
/// Foreign or malformed values still pass through the original parser; the
/// caller retains its original owner comparison and rejection order.
pub(super) fn agent_from_row_with_expected(
    row: &SqliteRow,
    column: impl sqlx::ColumnIndex<SqliteRow> + Copy,
    expected: &AgentId,
) -> Result<AgentId, LocalLeaseOutboxError> {
    if row
        .try_get::<&str, _>(column)
        .is_ok_and(|value| value == expected.as_str())
    {
        return Ok(expected.clone());
    }
    super::parse_agent(row, column)
}

/// A column position belongs only to the metadata of the query that resolved it.
/// Values still pass through SQLx's checked decoder on every read. Another
/// projection falls back to the original name lookup, including its error.
#[derive(Clone, Copy)]
pub(super) struct ResolvedColumn<'r> {
    name: &'r str,
    ordinal: Option<usize>,
    columns: &'r [sqlx::sqlite::SqliteColumn],
}

impl std::fmt::Debug for ResolvedColumn<'_> {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        std::fmt::Debug::fmt(&self.name, formatter)
    }
}

impl std::fmt::Display for ResolvedColumn<'_> {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        std::fmt::Display::fmt(&self.name, formatter)
    }
}

impl sqlx::ColumnIndex<SqliteRow> for ResolvedColumn<'_> {
    fn index(&self, row: &SqliteRow) -> Result<usize, sqlx::Error> {
        if let Some(ordinal) = self.ordinal
            && std::ptr::eq(self.columns, row.columns())
        {
            return Ok(ordinal);
        }
        sqlx::ColumnIndex::index(&self.name, row)
    }
}

/// Resolve the fixed projection once for this fetched batch. SQLx shares its
/// column metadata across these rows; neither values nor validation results
/// are retained across rows, queries, or transactions.
pub(super) fn resolve_columns<'r, const N: usize>(
    rows: &'r [SqliteRow],
    names: [&'r str; N],
) -> [ResolvedColumn<'r>; N] {
    let metadata = rows.first().map(|row| row.columns()).unwrap_or(&[]);
    std::array::from_fn(|index| ResolvedColumn {
        name: names[index],
        // An absent column still fails at the original field read, through
        // the named fallback. Resolving metadata must not reorder errors.
        ordinal: rows
            .first()
            .and_then(|row| sqlx::ColumnIndex::index(&names[index], row).ok()),
        columns: metadata,
    })
}

#[cfg(test)]
#[path = "local_lease_outbox_row_digest_tests.rs"]
mod tests;
