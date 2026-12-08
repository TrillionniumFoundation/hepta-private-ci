//! Exact dispatch completion and observation cleanup share one transaction.

use super::*;

impl MatrixDurableStore {
    pub async fn complete_inbox_dispatch(
        &self,
        draft: &InboxAdmissionDraft,
        completed_at_ms: u64,
    ) -> Result<InboxDispatchRecord, MatrixDurableError> {
        let mut transaction = self.pool.begin().await.map_err(unavailable)?;
        let existing = inbox_dispatch_by_event_tx(&mut transaction, &draft.event_id)
            .await?
            .ok_or(MatrixDurableError::Conflict)?;
        if existing.client_user_message_id != draft.client_user_message_id
            || existing.project_id != draft.project_id
            || existing.thread_id.as_deref() != Some(&draft.thread_id)
            || existing.queued_submission_id != draft.queued_submission_id
            || existing.turn_id.as_deref() != Some(&draft.turn_id)
        {
            return Err(MatrixDurableError::Conflict);
        }
        if existing.state == InboxDispatchState::Completed {
            crate::turn_recovery::clear_turn_recovery_tx(&mut transaction, &draft.event_id).await?;
            transaction.commit().await.map_err(unavailable)?;
            return Ok(existing);
        }
        crate::quarantine::require_scope_live_tx(
            &mut transaction,
            &existing.room_id,
            existing.binding_revision,
            existing.generation,
        )
        .await?;
        if existing.state != InboxDispatchState::Admitted
            || completed_at_ms < existing.updated_at_ms
        {
            return Err(MatrixDurableError::Conflict);
        }
        let inbox = inbox_by_event_tx(&mut transaction, &draft.event_id)
            .await?
            .ok_or(MatrixDurableError::Corrupt)?;
        if inbox.state != InboxState::Pending {
            return Err(MatrixDurableError::Corrupt);
        }
        let dispatch_updated = sqlx::query(
            "UPDATE inbox_dispatches
             SET state = 'completed', updated_at_ms = ?, completed_at_ms = ?
             WHERE event_id = ? AND state = 'admitted'",
        )
        .bind(to_i64(completed_at_ms)?)
        .bind(to_i64(completed_at_ms)?)
        .bind(draft.event_id.as_str())
        .execute(&mut *transaction)
        .await
        .map_err(unavailable)?;
        if dispatch_updated.rows_affected() != 1 {
            return Err(MatrixDurableError::Conflict);
        }
        let inbox_updated = sqlx::query(
            "UPDATE inbox_events SET state = 'processed', processed_at_ms = ?
             WHERE event_id = ? AND state = 'pending'",
        )
        .bind(to_i64(completed_at_ms)?)
        .bind(draft.event_id.as_str())
        .execute(&mut *transaction)
        .await
        .map_err(unavailable)?;
        if inbox_updated.rows_affected() != 1 {
            return Err(MatrixDurableError::Conflict);
        }
        crate::turn_recovery::clear_turn_recovery_tx(&mut transaction, &draft.event_id).await?;
        self.append_change(
            &mut transaction,
            ChangeKind::InboxProcessed,
            Some(&existing.room_id),
            Some(&draft.event_id),
            /*txn_id*/ None,
            completed_at_ms,
        )
        .await?;
        let record = InboxDispatchRecord {
            state: InboxDispatchState::Completed,
            updated_at_ms: completed_at_ms,
            completed_at_ms: Some(completed_at_ms),
            ..existing
        };
        transaction.commit().await.map_err(unavailable)?;
        Ok(record)
    }
}
