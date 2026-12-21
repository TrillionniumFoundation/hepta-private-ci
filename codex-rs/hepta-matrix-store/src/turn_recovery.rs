//! Durable progress for one exact admitted input and running recovery attempt.
//! Pagination state is observation only; it cannot admit or complete a turn.

use super::*;

impl MatrixDurableStore {
    /// Read progress only while the complete source identity and attempt remain current.
    pub async fn turn_recovery_cursor(
        &self,
        inbox: &InboxRecord,
        dispatch: &InboxDispatchRecord,
        attempt: u64,
    ) -> Result<Option<String>, MatrixDurableError> {
        let mut tx = self
            .pool
            .begin_with("BEGIN IMMEDIATE")
            .await
            .map_err(unavailable)?;
        let recovery = RecoveredProjection::new(inbox, dispatch, attempt);
        recovered_projection::require_current(&mut tx, &self.owner_agent_id, &recovery).await?;
        let cursor = recovery_cursor(&mut tx, dispatch).await?;
        tx.commit().await.map_err(unavailable)?;
        Ok(cursor)
    }

    /// Compare-and-set only observation progress. Resetting to None restarts
    /// exhausted/in-progress scans and precedes stable terminal projection.
    pub async fn advance_turn_recovery_cursor(
        &self,
        inbox: &InboxRecord,
        dispatch: &InboxDispatchRecord,
        attempt: u64,
        expected: Option<&str>,
        next: Option<&str>,
    ) -> Result<(), MatrixDurableError> {
        if [expected, next]
            .into_iter()
            .flatten()
            .any(|cursor| !valid_cursor(cursor))
        {
            return Err(MatrixDurableError::Invalid);
        }
        let mut tx = self
            .pool
            .begin_with("BEGIN IMMEDIATE")
            .await
            .map_err(unavailable)?;
        let recovery = RecoveredProjection::new(inbox, dispatch, attempt);
        recovered_projection::require_current(&mut tx, &self.owner_agent_id, &recovery).await?;
        if recovery_cursor(&mut tx, dispatch).await?.as_deref() != expected {
            return Err(MatrixDurableError::Conflict);
        }
        match next {
            Some(cursor) => {
                sqlx::query(
                    "INSERT INTO matrix_turn_recovery (event_id, thread_id, turn_id, cursor)
                     VALUES (?, ?, ?, ?) ON CONFLICT(event_id) DO UPDATE SET cursor = excluded.cursor",
                )
                .bind(dispatch.event_id.as_str())
                .bind(dispatch.thread_id.as_deref())
                .bind(dispatch.turn_id.as_deref())
                .bind(cursor)
                .execute(&mut *tx)
                .await
                .map_err(unavailable)?;
            }
            None => {
                sqlx::query("DELETE FROM matrix_turn_recovery WHERE event_id = ?")
                    .bind(dispatch.event_id.as_str())
                    .execute(&mut *tx)
                    .await
                    .map_err(unavailable)?;
            }
        }
        tx.commit().await.map_err(unavailable)
    }
}

async fn recovery_cursor(
    tx: &mut Transaction<'_, Sqlite>,
    dispatch: &InboxDispatchRecord,
) -> Result<Option<String>, MatrixDurableError> {
    let row: Option<(String, String, String)> = sqlx::query_as(
        "SELECT thread_id, turn_id, cursor FROM matrix_turn_recovery WHERE event_id = ?",
    )
    .bind(dispatch.event_id.as_str())
    .fetch_optional(&mut **tx)
    .await
    .map_err(unavailable)?;
    match row {
        Some((thread_id, turn_id, cursor)) => {
            if Some(thread_id.as_str()) != dispatch.thread_id.as_deref()
                || Some(turn_id.as_str()) != dispatch.turn_id.as_deref()
                || !valid_cursor(&cursor)
            {
                return Err(MatrixDurableError::Corrupt);
            }
            Ok(Some(cursor))
        }
        None => Ok(None),
    }
}

fn valid_cursor(cursor: &str) -> bool {
    !cursor.is_empty() && cursor.len() <= 4_096 && !cursor.chars().any(char::is_control)
}

pub(super) async fn verify_storage(pool: &SqlitePool) -> Result<(), MatrixDurableError> {
    let invalid: bool = sqlx::query_scalar(
        "SELECT EXISTS(
            SELECT 1 FROM matrix_turn_recovery c
            LEFT JOIN inbox_dispatches d ON d.event_id = c.event_id
            WHERE length(c.event_id) = 0 OR d.event_id IS NULL
               OR d.state NOT IN ('admitted', 'completed')
               OR d.thread_id IS NULL OR d.turn_id IS NULL
               OR d.thread_id != c.thread_id OR d.turn_id != c.turn_id
               OR length(CAST(c.cursor AS BLOB)) = 0
               OR length(CAST(c.cursor AS BLOB)) > 4096
         )",
    )
    .fetch_one(pool)
    .await
    .map_err(unavailable)?;
    if invalid {
        return Err(MatrixDurableError::Corrupt);
    }
    // Bound each read while checking non-ASCII control characters as well.
    // Historical completed/fenced entries are inert and may remain on disk;
    // every live read/write separately requires the current running attempt.
    let mut after = String::new();
    loop {
        let rows: Vec<(String, String)> = sqlx::query_as(
            "SELECT event_id, cursor FROM matrix_turn_recovery
             WHERE event_id > ? ORDER BY event_id LIMIT 64",
        )
        .bind(&after)
        .fetch_all(pool)
        .await
        .map_err(unavailable)?;
        if rows.is_empty() {
            return Ok(());
        }
        for (event_id, cursor) in rows {
            if !valid_cursor(&cursor) {
                return Err(MatrixDurableError::Corrupt);
            }
            after = event_id;
        }
    }
}
