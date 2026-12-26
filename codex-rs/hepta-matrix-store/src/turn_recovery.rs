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
        Ok(cursor.map(|progress| progress.cursor))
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
        let progress = recovery_cursor(&mut tx, dispatch).await?;
        if progress.as_ref().map(|progress| progress.cursor.as_str()) != expected {
            return Err(MatrixDurableError::Conflict);
        }
        match next {
            Some(cursor) => {
                // Persist Brent's checkpoint with the cursor, using constant
                // space even for hostile streams of distinct opaque tokens.
                // A deterministic cursor cycle is eventually rejected across
                // yields/restarts; a single nonconsecutive repeat need not be.
                let (mut anchor, mut power, mut distance) = match &progress {
                    Some(progress) => (
                        progress.cycle_anchor_sha256.clone(),
                        progress.cycle_power,
                        progress.cycle_distance,
                    ),
                    None => (cursor_digest(/*cursor*/ None), 1_i64, 0_i64),
                };
                if distance == power {
                    anchor = cursor_digest(expected);
                    power = power
                        .checked_mul(/*rhs*/ 2)
                        .ok_or(MatrixDurableError::Corrupt)?;
                    distance = 0;
                }
                if Some(cursor) == expected || cursor_digest(Some(cursor)) == anchor {
                    return Err(MatrixDurableError::Conflict);
                }
                distance = distance
                    .checked_add(/*rhs*/ 1)
                    .ok_or(MatrixDurableError::Corrupt)?;
                sqlx::query(
                    "INSERT INTO matrix_turn_recovery
                     (event_id, thread_id, turn_id, cursor, cycle_anchor_sha256, cycle_power, cycle_distance)
                     VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT(event_id) DO UPDATE SET
                     cursor = excluded.cursor, cycle_anchor_sha256 = excluded.cycle_anchor_sha256,
                     cycle_power = excluded.cycle_power, cycle_distance = excluded.cycle_distance",
                )
                .bind(dispatch.event_id.as_str())
                .bind(dispatch.thread_id.as_deref())
                .bind(dispatch.turn_id.as_deref())
                .bind(cursor)
                .bind(anchor)
                .bind(power)
                .bind(distance)
                .execute(&mut *tx)
                .await
                .map_err(|_| MatrixDurableError::Unavailable)?;
            }
            None => {
                clear_turn_recovery_tx(&mut tx, &dispatch.event_id).await?;
            }
        }
        tx.commit().await.map_err(unavailable)
    }
}

pub(super) async fn clear_turn_recovery_tx(
    tx: &mut Transaction<'_, Sqlite>,
    event_id: &MatrixEventId,
) -> Result<(), MatrixDurableError> {
    sqlx::query("DELETE FROM matrix_turn_recovery WHERE event_id = ?")
        .bind(event_id.as_str())
        .execute(&mut **tx)
        .await
        .map_err(|_| MatrixDurableError::Unavailable)?;
    Ok(())
}

struct RecoveryCursor {
    cursor: String,
    cycle_anchor_sha256: String,
    cycle_power: i64,
    cycle_distance: i64,
}

async fn recovery_cursor(
    tx: &mut Transaction<'_, Sqlite>,
    dispatch: &InboxDispatchRecord,
) -> Result<Option<RecoveryCursor>, MatrixDurableError> {
    let row: Option<(String, String, String, String, i64, i64)> = sqlx::query_as(
        "SELECT thread_id, turn_id, cursor, cycle_anchor_sha256, cycle_power, cycle_distance
         FROM matrix_turn_recovery WHERE event_id = ?",
    )
    .bind(dispatch.event_id.as_str())
    .fetch_optional(&mut **tx)
    .await
    .map_err(|_| MatrixDurableError::Unavailable)?;
    match row {
        Some((thread_id, turn_id, cursor, anchor, power, distance)) => {
            if Some(thread_id.as_str()) != dispatch.thread_id.as_deref()
                || Some(turn_id.as_str()) != dispatch.turn_id.as_deref()
                || !valid_cursor(&cursor)
                || !valid_cycle_checkpoint(&anchor, power, distance)
            {
                return Err(MatrixDurableError::Corrupt);
            }
            Ok(Some(RecoveryCursor {
                cursor,
                cycle_anchor_sha256: anchor,
                cycle_power: power,
                cycle_distance: distance,
            }))
        }
        None => Ok(None),
    }
}

fn cursor_digest(cursor: Option<&str>) -> String {
    let mut bytes = b"hepta.matrix.turn_recovery.cursor.v1\0".to_vec();
    bytes.push(u8::from(cursor.is_some()));
    if let Some(cursor) = cursor {
        bytes.extend_from_slice(cursor.as_bytes());
    }
    Sha256Digest::for_bytes(&bytes).as_str().to_string()
}

fn valid_cursor(cursor: &str) -> bool {
    !cursor.is_empty() && cursor.len() <= 4_096 && !cursor.chars().any(char::is_control)
}

fn valid_cycle_checkpoint(anchor: &str, power: i64, distance: i64) -> bool {
    Sha256Digest::parse(anchor.to_owned()).is_ok()
        && power > 0
        && u64::try_from(power).is_ok_and(u64::is_power_of_two)
        && distance > 0
        && distance <= power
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
        let rows: Vec<(String, String, String, i64, i64)> = sqlx::query_as(
            "SELECT event_id, cursor, cycle_anchor_sha256, cycle_power, cycle_distance
             FROM matrix_turn_recovery
             WHERE event_id > ? ORDER BY event_id LIMIT 64",
        )
        .bind(&after)
        .fetch_all(pool)
        .await
        .map_err(unavailable)?;
        if rows.is_empty() {
            return Ok(());
        }
        for (event_id, cursor, anchor, power, distance) in rows {
            if !valid_cursor(&cursor) || !valid_cycle_checkpoint(&anchor, power, distance) {
                return Err(MatrixDurableError::Corrupt);
            }
            after = event_id;
        }
    }
}
