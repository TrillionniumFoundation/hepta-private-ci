//! Bounded reads for the existing required-schema checks.

use sqlx::Row;
use sqlx::Sqlite;
use sqlx::SqlitePool;

use super::REQUIRED_SCHEMA_OBJECTS;
use super::authbus_recovery_schema;
use super::classify_sqlx_error;
use crate::EvidenceError;

/// Read only the fixed required names in one driver round trip.
///
/// The scalar lookup retains the original unordered first-match predicate:
/// a trigger can have the same name as a table. Only the outer required-object
/// order is fixed; schema matches receive no new ordering or type filter.
async fn read_required_schema_objects(
    pool: &SqlitePool,
) -> Result<Vec<sqlx::sqlite::SqliteRow>, EvidenceError> {
    let required_count =
        REQUIRED_SCHEMA_OBJECTS.len() + authbus_recovery_schema::REQUIRED_SCHEMA_OBJECTS.len();
    let specs = REQUIRED_SCHEMA_OBJECTS
        .iter()
        .chain(authbus_recovery_schema::REQUIRED_SCHEMA_OBJECTS);
    let mut query =
        sqlx::QueryBuilder::<Sqlite>::new("WITH required_names(name, ordinal) AS (VALUES ");
    for (spec, ordinal) in specs.zip(0_i64..) {
        if ordinal != 0 {
            query.push(", ");
        }
        query
            .push("(")
            .push_bind(spec.name)
            .push(", ")
            .push_bind(ordinal)
            .push(")");
    }
    query.push(
        ") SELECT s.rowid AS schema_rowid, s.type AS object_type, s.tbl_name, s.sql
         FROM required_names r
         LEFT JOIN sqlite_schema s ON s.rowid = (
             SELECT rowid FROM sqlite_schema WHERE name = r.name LIMIT 1
         )
         ORDER BY r.ordinal",
    );
    let rows = query
        .build()
        .fetch_all(pool)
        .await
        .map_err(classify_sqlx_error)?;
    // Every required name yields one row, including an absent object. Extra
    // definitions and duplicate-name tails are never materialized.
    if rows.len() != required_count {
        return Err(EvidenceError::Corrupt(
            "required SQLite schema lookup returned an incomplete inventory".to_string(),
        ));
    }
    Ok(rows)
}

pub(crate) async fn verify_schema_manifest(pool: &SqlitePool) -> Result<(), EvidenceError> {
    crate::authbus_crypto_profile::verify_schema(pool).await?;
    let schema_objects = read_required_schema_objects(pool).await?;
    for (spec, row) in REQUIRED_SCHEMA_OBJECTS
        .iter()
        .chain(authbus_recovery_schema::REQUIRED_SCHEMA_OBJECTS)
        .zip(schema_objects)
    {
        if row
            .try_get::<Option<i64>, _>("schema_rowid")
            .map_err(classify_sqlx_error)?
            .is_none()
        {
            return Err(EvidenceError::Corrupt(format!(
                "required SQLite schema object {} is missing",
                spec.name
            )));
        }
        let object_type: String = row.get("object_type");
        let table_name: String = row.get("tbl_name");
        let sql: Option<String> = row.get("sql");
        let Some(sql) = sql else {
            return Err(EvidenceError::Corrupt(format!(
                "required SQLite schema object {} has no definition",
                spec.name
            )));
        };
        let normalized_sql = sql
            .split_ascii_whitespace()
            .collect::<Vec<_>>()
            .join(" ")
            .to_ascii_lowercase();
        if object_type != spec.object_type
            || table_name != spec.table_name
            || spec
                .required_sql_fragments
                .iter()
                .any(|fragment| !normalized_sql.contains(fragment))
        {
            return Err(EvidenceError::Corrupt(format!(
                "required SQLite schema object {} has an invalid definition",
                spec.name
            )));
        }
    }
    Ok(())
}

#[cfg(test)]
#[path = "schema_manifest_tests.rs"]
mod tests;
