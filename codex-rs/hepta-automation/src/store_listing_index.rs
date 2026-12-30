//! Validate the complete ordering index required by bounded task reads.

use sqlx::Row;
use sqlx::SqlitePool;

use crate::AutomationError;

use super::unavailable;

pub(super) async fn verify_listing_index(pool: &SqlitePool) -> Result<(), AutomationError> {
    let index = sqlx::query(
        r#"SELECT "unique" AS is_unique, origin, partial
           FROM pragma_index_list('automation_tasks')
           WHERE name = 'automation_tasks_listing_idx'"#,
    )
    .fetch_optional(pool)
    .await
    .map_err(unavailable)?
    .ok_or(AutomationError::Corrupt)?;
    let unique: i64 = index
        .try_get("is_unique")
        .map_err(|_| AutomationError::Corrupt)?;
    let origin: String = index
        .try_get("origin")
        .map_err(|_| AutomationError::Corrupt)?;
    let partial: i64 = index
        .try_get("partial")
        .map_err(|_| AutomationError::Corrupt)?;
    if unique != 0 || origin != "c" || partial != 0 {
        return Err(AutomationError::Corrupt);
    }
    let columns = sqlx::query(
        r#"SELECT seqno, cid, name, "desc" AS descending, coll, "key" AS key_column
           FROM pragma_index_xinfo('automation_tasks_listing_idx') ORDER BY seqno"#,
    )
    .fetch_all(pool)
    .await
    .map_err(unavailable)?;
    // This rowid table has two explicit ordering columns and the implicit rowid.
    // Extra keys, expressions, collation changes and alternate directions cannot
    // advertise the same ordering contract merely by retaining the index name.
    if columns.len() != 3 {
        return Err(AutomationError::Corrupt);
    }
    for (position, row) in columns.iter().enumerate() {
        let sequence: i64 = row.try_get("seqno").map_err(|_| AutomationError::Corrupt)?;
        let column: i64 = row.try_get("cid").map_err(|_| AutomationError::Corrupt)?;
        let name: Option<String> = row.try_get("name").map_err(|_| AutomationError::Corrupt)?;
        let descending: i64 = row
            .try_get("descending")
            .map_err(|_| AutomationError::Corrupt)?;
        let collation: String = row.try_get("coll").map_err(|_| AutomationError::Corrupt)?;
        let key: i64 = row
            .try_get("key_column")
            .map_err(|_| AutomationError::Corrupt)?;
        let expected_name = [Some("created_at_ms"), Some("task_id"), None][position];
        if sequence != position as i64
            || name.as_deref() != expected_name
            || descending != 0
            || collation != "BINARY"
            || key != i64::from(position < 2)
            || (position < 2 && column < 0)
            || (position == 2 && column != -1)
        {
            return Err(AutomationError::Corrupt);
        }
    }
    Ok(())
}
