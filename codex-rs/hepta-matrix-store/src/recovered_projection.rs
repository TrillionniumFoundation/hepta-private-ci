//! Additional source/attempt checks for persisted-turn output. The existing
//! live projection and FinalUse sender keep their original entry points.

use super::*;

pub(super) struct RecoveredProjection<'a> {
    inbox: &'a InboxRecord,
    dispatch: &'a InboxDispatchRecord,
    attempt: u64,
}

impl<'a> RecoveredProjection<'a> {
    pub(super) fn new(
        inbox: &'a InboxRecord,
        dispatch: &'a InboxDispatchRecord,
        attempt: u64,
    ) -> Self {
        Self {
            inbox,
            dispatch,
            attempt,
        }
    }
}

impl MatrixDurableStore {
    /// Append one idempotent prefix under the same running recovery attempt.
    /// This does not claim that all output items form one transaction.
    pub async fn enqueue_recovered_outbox(
        &self,
        inbox: &InboxRecord,
        dispatch: &InboxDispatchRecord,
        attempt: u64,
        draft: &OutboxDraft,
    ) -> Result<OutboxDisposition, MatrixDurableError> {
        if draft.room_id != dispatch.room_id
            || draft.binding_revision != dispatch.binding_revision
            || draft.generation != dispatch.generation
            || !matches!(draft.kind, OutboxKind::Final | OutboxKind::Terminal)
        {
            return Err(MatrixDurableError::Conflict);
        }
        self.enqueue_outbox_inner(
            draft,
            Some(RecoveredProjection {
                inbox,
                dispatch,
                attempt,
            }),
        )
        .await
    }

    /// Settle only this admitted input and its exact active control turn. A
    /// completed historical dispatch can return idempotently but authorizes no
    /// additional outbox entry or control mutation.
    pub async fn complete_recovered_inbox_dispatch(
        &self,
        inbox: &InboxRecord,
        dispatch: &InboxDispatchRecord,
        attempt: u64,
        completed_at_ms: u64,
    ) -> Result<InboxDispatchRecord, MatrixDurableError> {
        let draft = InboxAdmissionDraft {
            event_id: dispatch.event_id.clone(),
            client_user_message_id: dispatch.client_user_message_id.clone(),
            project_id: dispatch.project_id.clone(),
            thread_id: dispatch
                .thread_id
                .clone()
                .ok_or(MatrixDurableError::Conflict)?,
            queued_submission_id: dispatch.queued_submission_id.clone(),
            turn_id: dispatch
                .turn_id
                .clone()
                .ok_or(MatrixDurableError::Conflict)?,
            admitted_at_ms: dispatch.updated_at_ms,
        };
        self.complete_inbox_dispatch_inner(
            &draft,
            completed_at_ms,
            Some(RecoveredProjection {
                inbox,
                dispatch,
                attempt,
            }),
        )
        .await
    }
}

pub(super) async fn require_current(
    transaction: &mut Transaction<'_, Sqlite>,
    owner: &AgentId,
    recovery: &RecoveredProjection<'_>,
) -> Result<(), MatrixDurableError> {
    let expected = recovery.dispatch;
    if recovery.attempt == 0
        || expected.state != InboxDispatchState::Admitted
        || recovery.inbox.state != InboxState::Pending
        || expected.event_id != recovery.inbox.event_id
        || expected.room_id != recovery.inbox.room_id
        || expected.binding_revision != recovery.inbox.binding_revision
        || expected.generation != recovery.inbox.generation
    {
        return Err(MatrixDurableError::Conflict);
    }
    let running: bool = sqlx::query_scalar(
        "SELECT EXISTS(SELECT 1 FROM matrix_inbox_recovery
         WHERE event_id = ? AND attempts = ? AND outcome = 'running')",
    )
    .bind(expected.event_id.as_str())
    .bind(to_i64(recovery.attempt)?)
    .fetch_one(&mut **transaction)
    .await
    .map_err(unavailable)?;
    if !running
        || inbox_by_event_tx(transaction, &expected.event_id)
            .await?
            .as_ref()
            != Some(recovery.inbox)
        || inbox_dispatch_by_event_tx(transaction, &expected.event_id)
            .await?
            .as_ref()
            != Some(expected)
    {
        return Err(MatrixDurableError::Conflict);
    }
    require_current_binding(
        transaction,
        owner,
        &expected.room_id,
        expected.binding_revision,
        expected.generation,
    )
    .await?;
    let thread = room_thread_tx(
        transaction,
        &expected.room_id,
        expected.binding_revision,
        expected.generation,
    )
    .await?
    .ok_or(MatrixDurableError::Conflict)?;
    if expected.thread_id.is_none()
        || expected.turn_id.is_none()
        || thread.project_id != expected.project_id
        || thread.thread_id != expected.thread_id
    {
        return Err(MatrixDurableError::Conflict);
    }
    Ok(())
}
