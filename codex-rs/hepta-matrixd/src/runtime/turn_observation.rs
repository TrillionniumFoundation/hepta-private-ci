//! Observe persisted output only after an exact durable Core admission.
//! One page per event preserves the scheduler's fairness and cooperative budget.

use std::collections::HashSet;

use codex_app_server_protocol::Turn;
use codex_app_server_protocol::TurnItemsView;
use tokio::time::Instant;

use super::*;

const TURN_PAGE_BUDGET: usize = 16;

pub(super) struct TurnObservationBudget {
    deadline: Instant,
    remaining_pages: usize,
}

impl TurnObservationBudget {
    pub(super) fn new(deadline: Instant) -> Self {
        Self {
            deadline,
            remaining_pages: TURN_PAGE_BUDGET,
        }
    }

    pub(super) fn exhausted(&self) -> bool {
        self.remaining_pages == 0
    }

    fn take_page(&mut self) -> bool {
        if self.exhausted() || Instant::now() >= self.deadline {
            return false;
        }
        self.remaining_pages -= 1;
        true
    }
}

impl<B: MatrixRuntimeBridge> MatrixRuntime<B> {
    pub(super) async fn recover_admitted_turn(
        &self,
        dispatch: InboxDispatchRecord,
        now_ms: u64,
        budget: &mut TurnObservationBudget,
    ) -> Result<MatrixDispatchOutcome, MatrixRuntimeError> {
        // The store checks the exact admitted identity and current, visible
        // scope before any remote observation. A cursor grants no authority.
        let cursor = self.store.turn_recovery_cursor(&dispatch).await?;
        if !budget.take_page() {
            return Ok(MatrixDispatchOutcome::Admitted { dispatch });
        }
        let thread_id = dispatch.thread_id.as_deref().ok_or_else(|| {
            MatrixRuntimeError::Protocol("admitted Matrix dispatch has no thread".to_string())
        })?;
        let turn_id = dispatch.turn_id.as_deref().ok_or_else(|| {
            MatrixRuntimeError::Protocol("admitted Matrix dispatch has no turn".to_string())
        })?;
        let page = self
            .bridge
            .list_persisted_turns(thread_id, cursor.as_deref())
            .await?;
        if page.data.len() > crate::PERSISTED_TURN_PAGE_SIZE as usize {
            return Err(MatrixRuntimeError::Protocol(
                "persisted Matrix turn page exceeded its requested bound".to_string(),
            ));
        }
        if let Some(next) = page.next_cursor.as_deref()
            && (next.is_empty()
                || next.len() > 4096
                || next.chars().any(char::is_control)
                || Some(next) == cursor.as_deref())
        {
            return Err(MatrixRuntimeError::Protocol(
                "persisted Matrix turn history returned an invalid or repeated cursor".to_string(),
            ));
        }
        let mut matching = page.data.into_iter().filter(|turn| turn.id == turn_id);
        let turn = matching.next();
        if matching.next().is_some() {
            return Err(MatrixRuntimeError::Protocol(
                "persisted Matrix history repeated the exact turn identity".to_string(),
            ));
        }

        // No RPC holds this gate. Live and recovered final revisions, cursor
        // reset, terminal output and completion share one local serialization.
        let _projection = self
            .telemetry
            .acquire(&self.projection, GateKind::Projection)
            .await?;
        let dispatch = self.current_projection_dispatch(&dispatch).await?;
        if dispatch.state == InboxDispatchState::Completed {
            return Ok(MatrixDispatchOutcome::Completed { dispatch });
        }
        let Some(turn) = turn else {
            self.store
                .advance_turn_recovery_cursor(
                    &dispatch,
                    cursor.as_deref(),
                    page.next_cursor.as_deref(),
                )
                .await?;
            return Ok(MatrixDispatchOutcome::Admitted { dispatch });
        };
        if turn.status == TurnStatus::InProgress {
            self.store
                .advance_turn_recovery_cursor(&dispatch, cursor.as_deref(), None)
                .await?;
            return Ok(MatrixDispatchOutcome::Admitted { dispatch });
        }
        let inbox = self
            .store
            .inbox(&dispatch.event_id)
            .await?
            .ok_or(MatrixRuntimeError::MissingInbox)?;
        validate_terminal_identity(&dispatch, &inbox, &turn)?;

        // Reset before projection. A crash after any final enqueue replays the
        // same logical ids and exact payload revisions on the next scan.
        self.store
            .advance_turn_recovery_cursor(&dispatch, cursor.as_deref(), None)
            .await?;
        let thread_id = dispatch
            .thread_id
            .as_deref()
            .ok_or(MatrixRuntimeError::IdentityConflict)?;
        let turn_id = dispatch
            .turn_id
            .as_deref()
            .ok_or(MatrixRuntimeError::IdentityConflict)?;
        for item in turn.items {
            if let ThreadItem::AgentMessage { id, text, .. } = item
                && !text.is_empty()
            {
                self.enqueue_projection(
                    &dispatch,
                    &ProjectableEvent::Final {
                        thread_id: thread_id.to_string(),
                        turn_id: turn_id.to_string(),
                        item_id: id,
                        text,
                    },
                    now_ms.max(dispatch.updated_at_ms),
                )
                .await?;
            }
        }
        let status = match turn.status {
            TurnStatus::Completed => "completed",
            TurnStatus::Failed => "failed",
            TurnStatus::Interrupted => "interrupted",
            TurnStatus::InProgress => unreachable!("checked before terminal projection"),
        };
        self.enqueue_projection(
            &dispatch,
            &ProjectableEvent::Terminal {
                thread_id: thread_id.to_string(),
                turn_id: turn_id.to_string(),
                status,
            },
            now_ms.max(dispatch.updated_at_ms),
        )
        .await?;
        let admission = admission_from_dispatch(&dispatch, turn_id, now_ms)?;
        let completed = self
            .store
            .complete_inbox_dispatch(&admission, now_ms.max(dispatch.updated_at_ms))
            .await?;
        Ok(MatrixDispatchOutcome::Completed {
            dispatch: completed,
        })
    }

    /// Re-read after the shared projection gate; a page or association may
    /// have raced a live terminal, rebinding, or redaction quarantine.
    pub(super) async fn current_projection_dispatch(
        &self,
        expected: &InboxDispatchRecord,
    ) -> Result<InboxDispatchRecord, MatrixRuntimeError> {
        let current = self
            .store
            .inbox_dispatch(&expected.event_id)
            .await?
            .ok_or(MatrixRuntimeError::MissingInbox)?;
        if current.event_id != expected.event_id
            || current.client_user_message_id != expected.client_user_message_id
            || current.project_id != expected.project_id
            || current.room_id != expected.room_id
            || current.binding_revision != expected.binding_revision
            || current.generation != expected.generation
            || current.thread_id != expected.thread_id
            || current.turn_id != expected.turn_id
            || current.queued_submission_id != expected.queued_submission_id
        {
            return Err(MatrixRuntimeError::IdentityConflict);
        }
        if self
            .store
            .is_scope_quarantined(
                &current.room_id,
                current.binding_revision,
                current.generation,
            )
            .await?
        {
            return Err(MatrixDurableError::AccessDenied.into());
        }
        Ok(current)
    }
}

fn validate_terminal_identity(
    dispatch: &InboxDispatchRecord,
    inbox: &InboxRecord,
    turn: &Turn,
) -> Result<(), MatrixRuntimeError> {
    let expected_input = supported_text_input(inbox).map_err(|_| {
        MatrixRuntimeError::Protocol(
            "admitted Matrix turn no longer has its exact input".to_string(),
        )
    })?;
    let mut exact_user_items = turn.items.iter().filter_map(|item| match item {
        ThreadItem::UserMessage {
            client_id: Some(client_id),
            content,
            ..
        } if client_id == &dispatch.client_user_message_id => Some(content),
        _ => None,
    });
    let exact_input = exact_user_items.next();
    if turn.items_view != TurnItemsView::Full
        || exact_input.is_none()
        || exact_user_items.next().is_some()
        || crate::bridge_user_input_payload_sha256(exact_input.expect("checked user item"))?
            != crate::bridge_user_input_payload_sha256(&expected_input)?
    {
        return Err(MatrixRuntimeError::Protocol(
            "persisted Matrix terminal turn lacks full exact client/input identity".to_string(),
        ));
    }
    let mut item_ids = HashSet::new();
    for item in &turn.items {
        if let ThreadItem::AgentMessage { id, .. } = item
            && (id.is_empty() || !item_ids.insert(id))
        {
            return Err(MatrixRuntimeError::Protocol(
                "persisted Matrix terminal turn has ambiguous agent item identities".to_string(),
            ));
        }
    }
    Ok(())
}
