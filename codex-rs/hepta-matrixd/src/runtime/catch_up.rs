//! Recover persisted completion without impersonating a live App Server event.

use std::collections::HashSet;

use codex_app_server_protocol::TurnItemsView;

use super::*;
use crate::bridge_user_input_payload_sha256;

impl<B: MatrixRuntimeBridge> MatrixRuntime<B> {
    pub(super) async fn catch_up_persisted_turn(
        &self,
        processed: ProcessedInbox,
        attempt: u64,
        now_ms: u64,
        remaining_pages: &mut usize,
    ) -> Result<MatrixDispatchOutcome, MatrixRuntimeError> {
        let Some(context) = processed.catch_up else {
            return Ok(processed.outcome);
        };
        let turn_id = context
            .dispatch
            .turn_id
            .as_deref()
            .ok_or(MatrixRuntimeError::IdentityConflict)?;
        // Admission has already been released. Awaiting this call also ends
        // the bridge's read permit before acquiring Projection below.
        let persisted = async {
            let cursor = self
                .store
                .turn_recovery_cursor(&context.inbox, &context.dispatch, attempt)
                .await?;
            let observation = self
                .bridge
                .read_persisted_turn_window_with_budget(
                    &context.binding,
                    turn_id,
                    cursor.as_deref(),
                    remaining_pages,
                )
                .await?;
            Ok::<_, MatrixRuntimeError>((cursor, observation))
        }
        .await;
        let _projection = self
            .telemetry
            .acquire(&self.projection, GateKind::Projection)
            .await?;
        let current = self
            .store
            .inbox_dispatch(&context.inbox.event_id)
            .await?
            .ok_or(MatrixRuntimeError::IdentityConflict)?;
        if !same_dispatch_identity(&context.dispatch, &current) {
            return Err(MatrixRuntimeError::IdentityConflict);
        }
        if current.state == InboxDispatchState::Completed {
            // Live projection won while history was being read. This is only
            // a historical result; no new output or control action is allowed.
            return Ok(MatrixDispatchOutcome::Completed { dispatch: current });
        }
        if current != context.dispatch
            || self.store.inbox(&context.inbox.event_id).await?.as_ref() != Some(&context.inbox)
        {
            return Err(MatrixRuntimeError::IdentityConflict);
        }
        let room = self
            .store
            .room_binding(&context.inbox.room_id)
            .await?
            .ok_or(MatrixRuntimeError::IdentityConflict)?;
        let thread = self
            .store
            .room_thread(
                &context.inbox.room_id,
                context.inbox.binding_revision,
                context.inbox.generation,
            )
            .await?
            .ok_or(MatrixRuntimeError::IdentityConflict)?;
        if room.owner_agent_id != *self.store.owner_agent_id()
            || room.revision != context.inbox.binding_revision
            || room.generation != context.inbox.generation
            || thread.project_id != context.dispatch.project_id
            || thread.thread_id.as_deref() != Some(context.binding.thread_id.as_str())
            || context.dispatch.thread_id != thread.thread_id
        {
            return Err(MatrixRuntimeError::IdentityConflict);
        }
        let (cursor, observation) = persisted?;
        let turn = match observation {
            MatrixPersistedTurnWindow::Pending { next_cursor } => {
                self.store
                    .advance_turn_recovery_cursor(
                        &context.inbox,
                        &current,
                        attempt,
                        cursor.as_deref(),
                        next_cursor.as_deref(),
                    )
                    .await
                    .store_operation("advance persisted turn observation")?;
                return Ok(processed.outcome);
            }
            MatrixPersistedTurnWindow::Complete(turn) => *turn,
        };
        if turn.id != turn_id || turn.items_view != TurnItemsView::Full {
            return Err(MatrixRuntimeError::IdentityConflict);
        }
        let Some(completed_at) = turn.completed_at.filter(|at| *at > 0) else {
            return Ok(processed.outcome);
        };
        let status = match turn.status {
            TurnStatus::Completed => "completed",
            TurnStatus::Interrupted => "interrupted",
            TurnStatus::Failed => "failed",
            TurnStatus::InProgress => return Ok(processed.outcome),
        };
        let core_completed_at_ms = u64::try_from(completed_at)
            .ok()
            .and_then(|at| at.checked_mul(1_000))
            .filter(|at| *at <= i64::MAX as u64)
            .ok_or(MatrixRuntimeError::IdentityConflict)?;
        let expected_digest = bridge_user_input_payload_sha256(&context.input)?;
        let mut ids = HashSet::new();
        let mut original_inputs = 0;
        for item in &turn.items {
            if item.id().is_empty() || !ids.insert(item.id()) {
                return Err(MatrixRuntimeError::IdentityConflict);
            }
            if let ThreadItem::UserMessage {
                client_id, content, ..
            } = item
                && client_id.as_deref() == Some(context.dispatch.client_user_message_id.as_str())
            {
                original_inputs += 1;
                if bridge_user_input_payload_sha256(content)? != expected_digest {
                    return Err(MatrixRuntimeError::IdentityConflict);
                }
            }
        }
        if original_inputs != 1 {
            return Err(MatrixRuntimeError::IdentityConflict);
        }
        self.store
            .advance_turn_recovery_cursor(
                &context.inbox,
                &current,
                attempt,
                cursor.as_deref(),
                /*next*/ None,
            )
            .await
            .store_operation("reset completed turn observation")?;
        // Local commit time stays monotonic; the separate Core completion
        // timestamp above must come from the real canonical terminal record.
        let at_ms = now_ms.max(current.updated_at_ms).max(core_completed_at_ms);
        for item in turn.items {
            if let ThreadItem::AgentMessage { id, text, .. } = item
                && !text.is_empty()
            {
                self.enqueue_projection_inner(
                    &current,
                    &ProjectableEvent::Final {
                        thread_id: context.binding.thread_id.clone(),
                        turn_id: turn_id.to_string(),
                        item_id: id,
                        text,
                    },
                    at_ms,
                    Some((&context.inbox, attempt)),
                )
                .await?;
            }
        }
        self.enqueue_projection_inner(
            &current,
            &ProjectableEvent::Terminal {
                thread_id: context.binding.thread_id,
                turn_id: turn_id.to_string(),
                status,
            },
            at_ms,
            Some((&context.inbox, attempt)),
        )
        .await?;
        let dispatch = self
            .store
            .complete_recovered_inbox_dispatch(&context.inbox, &current, attempt, at_ms)
            .await
            .store_operation("complete recovered persisted turn")?;
        Ok(MatrixDispatchOutcome::Completed { dispatch })
    }
}

pub(super) fn same_dispatch_identity(
    expected: &InboxDispatchRecord,
    actual: &InboxDispatchRecord,
) -> bool {
    expected.event_id == actual.event_id
        && expected.client_user_message_id == actual.client_user_message_id
        && expected.room_id == actual.room_id
        && expected.binding_revision == actual.binding_revision
        && expected.generation == actual.generation
        && expected.project_id == actual.project_id
        && expected.thread_id == actual.thread_id
        && expected.queued_submission_id == actual.queued_submission_id
        && expected.turn_id == actual.turn_id
        && expected.begun_at_ms == actual.begun_at_ms
}
