//! Validate a stored digest against this snapshot's freshly recomputed value.

use codex_hepta_contracts::Sha256Digest;
use sqlx::Row;
use sqlx::sqlite::SqliteRow;

use super::LocalLeaseOutboxError;
use super::corrupt;

/// Each caller supplies the canonical output freshly computed from this row.
/// An exact match proves the stored string has the same canonical format, so
/// it need not be parsed again. Mismatches retain the original parser error
/// before the original field-specific mismatch error. No prior snapshot or
/// stored digest authorizes this comparison.
pub(super) fn checked_digest_from_row(
    row: &SqliteRow,
    column: &str,
    recomputed: Sha256Digest,
    mismatch: &str,
) -> Result<Sha256Digest, LocalLeaseOutboxError> {
    let value: String = row
        .try_get(column)
        .map_err(crate::cognitive_store::unavailable)?;
    if value == recomputed.as_str() {
        return Ok(recomputed);
    }
    Sha256Digest::parse(value).map_err(corrupt)?;
    Err(corrupt(mismatch))
}

#[cfg(test)]
#[path = "local_lease_outbox_row_digest_tests.rs"]
mod tests;
