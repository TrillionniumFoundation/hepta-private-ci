//! Only the three original SQLx getters used by the shared checked-row bodies.
//! No eager row decode, extra business validation, hash or authority decision.

use crate::CognitiveStoreError;
use sqlx::Row as _;

/// Lazy access to the three original SQLx column types.
/// Implementations preserve the requested column and original error conversion;
/// they must not eagerly decode, validate, or alter another column.
pub(super) trait CheckedRow {
    fn get_text(&self, column: &str) -> Result<String, CognitiveStoreError>;
    fn get_i64(&self, column: &str) -> Result<i64, CognitiveStoreError>;
    fn get_optional_i64(&self, column: &str) -> Result<Option<i64>, CognitiveStoreError>;
}

// Keep the old concrete getter's reference coercion for existing callers.
impl<R: CheckedRow + ?Sized> CheckedRow for &R {
    fn get_text(&self, column: &str) -> Result<String, CognitiveStoreError> {
        R::get_text(*self, column)
    }
    fn get_i64(&self, column: &str) -> Result<i64, CognitiveStoreError> {
        R::get_i64(*self, column)
    }
    fn get_optional_i64(&self, column: &str) -> Result<Option<i64>, CognitiveStoreError> {
        R::get_optional_i64(*self, column)
    }
}

impl CheckedRow for sqlx::sqlite::SqliteRow {
    fn get_text(&self, column: &str) -> Result<String, CognitiveStoreError> {
        self.try_get(column)
            .map_err(crate::cognitive_store::unavailable)
    }
    fn get_i64(&self, column: &str) -> Result<i64, CognitiveStoreError> {
        self.try_get(column)
            .map_err(crate::cognitive_store::unavailable)
    }
    fn get_optional_i64(&self, column: &str) -> Result<Option<i64>, CognitiveStoreError> {
        self.try_get(column)
            .map_err(crate::cognitive_store::unavailable)
    }
}

#[cfg(all(
    feature = "hia-native",
    feature = "sqlite-error-capture",
    target_os = "linux",
    target_env = "gnu",
    target_arch = "x86_64",
    target_pointer_width = "64",
    target_endian = "little"
))]
mod native {
    use super::CheckedRow;
    use super::CognitiveStoreError;
    use crate::local_sqlite_error_bridge::ColumnFailure;
    use crate::local_sqlite_fixed_rows::Column;
    use crate::local_sqlite_fixed_rows::{self};
    use codex_utils_hia_native::sqlite_error_capture::Row;

    pub(in crate::local_lease_outbox) fn error(value: ColumnFailure) -> CognitiveStoreError {
        match value {
            ColumnFailure::Sqlx(value) => crate::cognitive_store::unavailable(value),
            ColumnFailure::Boundary(value) => {
                CognitiveStoreError::NativeBoundary(value.to_string())
            }
        }
    }

    impl CheckedRow for Row {
        fn get_text(&self, column: &str) -> Result<String, CognitiveStoreError> {
            local_sqlite_fixed_rows::string(self, Column::Name(column)).map_err(error)
        }
        fn get_i64(&self, column: &str) -> Result<i64, CognitiveStoreError> {
            local_sqlite_fixed_rows::integer(self, Column::Name(column)).map_err(error)
        }
        fn get_optional_i64(&self, column: &str) -> Result<Option<i64>, CognitiveStoreError> {
            local_sqlite_fixed_rows::optional_integer(self, Column::Name(column)).map_err(error)
        }
    }
}

#[cfg(all(
    feature = "hia-native",
    feature = "sqlite-error-capture",
    target_os = "linux",
    target_env = "gnu",
    target_arch = "x86_64",
    target_pointer_width = "64",
    target_endian = "little"
))]
pub(super) use native::error as native_column_error;

#[cfg(test)]
#[path = "local_lease_outbox_row_access_tests.rs"]
mod tests;
