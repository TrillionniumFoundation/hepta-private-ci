//! Durable owner-local progress for bounded persisted turn observation.

use codex_hepta_contracts::Sha256Digest;
use sqlx::Sqlite;
use sqlx::Transaction;

use crate::InboxDispatchRecord;
use crate::InboxDispatchState;
use crate::MatrixDurableError;
use crate::MatrixDurableStore;
use crate::MatrixEventId;

impl MatrixDurableStore {
    /// Read observation progress for this exact, current admitted dispatch.
    /// The cursor is App Server pagination state, never admission authority.
    pub async fn turn_recovery_cursor(
        &self,
        dispatch: &InboxDispatchRecord,
    ) -> Result<Option<String>, MatrixDurableError> {
        let mut tx = self
            .sqlite_pool()
            .begin_with("BEGIN IMMEDIATE")
            .await
            .map_err(|_| MatrixDurableError::Unavailable)?;
        self.require_turn_recovery_dispatch(&mut tx, dispatch)
            .await?;
        let cursor = recovery_cursor(&mut tx, dispatch).await?;
        tx.commit()
            .await
            .map_err(|_| MatrixDurableError::Unavailable)?;
        Ok(cursor.map(|progress| progress.cursor))
    }

    /// Compare-and-set progress without changing the exact dispatch identity.
    /// `next = None` restarts observation after an in-progress or exhausted
    /// scan; terminal projection uses the same reset before durable replay.
    pub async fn advance_turn_recovery_cursor(
        &self,
        dispatch: &InboxDispatchRecord,
        expected: Option<&str>,
        next: Option<&str>,
    ) -> Result<(), MatrixDurableError> {
        for cursor in [expected, next].into_iter().flatten() {
            if cursor.is_empty() || cursor.len() > 4096 || cursor.chars().any(char::is_control) {
                return Err(MatrixDurableError::Invalid);
            }
        }
        let mut tx = self
            .sqlite_pool()
            .begin_with("BEGIN IMMEDIATE")
            .await
            .map_err(|_| MatrixDurableError::Unavailable)?;
        self.require_turn_recovery_dispatch(&mut tx, dispatch)
            .await?;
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
                    None => (cursor_digest(None), 1_i64, 0_i64),
                };
                if distance == power {
                    anchor = cursor_digest(expected);
                    power = power.checked_mul(2).ok_or(MatrixDurableError::Corrupt)?;
                    distance = 0;
                }
                if Some(cursor) == expected || cursor_digest(Some(cursor)) == anchor {
                    return Err(MatrixDurableError::Conflict);
                }
                distance = distance.checked_add(1).ok_or(MatrixDurableError::Corrupt)?;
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
        tx.commit()
            .await
            .map_err(|_| MatrixDurableError::Unavailable)
    }

    async fn require_turn_recovery_dispatch(
        &self,
        tx: &mut Transaction<'_, Sqlite>,
        dispatch: &InboxDispatchRecord,
    ) -> Result<(), MatrixDurableError> {
        if dispatch.state != InboxDispatchState::Admitted
            || dispatch.thread_id.as_deref().is_none_or(str::is_empty)
            || dispatch.turn_id.as_deref().is_none_or(str::is_empty)
        {
            return Err(MatrixDurableError::Invalid);
        }
        let exact: i64 = sqlx::query_scalar(
            "SELECT COUNT(*) FROM matrix_unquarantined_inbox_dispatches_v2 d
             JOIN room_bindings b ON b.room_id = d.room_id
             WHERE d.event_id = ? AND d.state = 'admitted'
               AND d.thread_id = ? AND d.turn_id = ? AND d.client_user_message_id = ? AND d.project_id = ?
               AND d.queued_submission_id IS ?
               AND NOT EXISTS (SELECT 1 FROM matrix_inbox_recovery r
                               WHERE r.event_id = d.event_id AND r.outcome = 'quarantined')
               AND d.room_id = ? AND d.binding_revision = ? AND d.generation = ?
               AND b.owner_agent_id = ? AND b.revision = d.binding_revision
               AND b.generation = d.generation",
        )
        .bind(dispatch.event_id.as_str())
        .bind(dispatch.thread_id.as_deref())
        .bind(dispatch.turn_id.as_deref())
        .bind(&dispatch.client_user_message_id)
        .bind(&dispatch.project_id)
        .bind(dispatch.queued_submission_id.as_deref())
        .bind(dispatch.room_id.as_str())
        .bind(i64::try_from(dispatch.binding_revision).map_err(|_| MatrixDurableError::Invalid)?)
        .bind(i64::try_from(dispatch.generation).map_err(|_| MatrixDurableError::Invalid)?)
        .bind(self.owner_agent_id().as_str())
        .fetch_one(&mut **tx)
        .await
        .map_err(|_| MatrixDurableError::Unavailable)?;
        if exact != 1 {
            return Err(MatrixDurableError::AccessDenied);
        }
        Ok(())
    }
}

pub(crate) async fn clear_turn_recovery_tx(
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
                || cursor.is_empty()
                || cursor.len() > 4096
                || cursor.chars().any(char::is_control)
                || Sha256Digest::parse(anchor.clone()).is_err()
                || power <= 0
                || !u64::try_from(power).is_ok_and(u64::is_power_of_two)
                || distance <= 0
                || distance > power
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
