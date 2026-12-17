//! Observe only already admitted turns; persisted history cannot admit work.

use std::collections::HashSet;

use codex_app_server_protocol::ThreadItem;
use codex_app_server_protocol::TurnItemsView;
use codex_app_server_protocol::TurnStatus;

use super::*;

impl<B: MatrixRuntimeBridge> MatrixRuntime<B> {
    /// Called with the admission permit held. Even a Begun event that Core
    /// reports as persisted must pass the current ReconcileOnly identity path
    /// before history is used. This never creates a second submission.
    pub(super) async fn reconcile_admitted_for_history(
        &self,
        outcome: MatrixDispatchOutcome,
        now_ms: u64,
    ) -> Result<MatrixDispatchOutcome, MatrixRuntimeError> {
        let MatrixDispatchOutcome::Admitted { dispatch } = outcome else {
            return Ok(outcome);
        };
        let inbox = self
            .store
            .inbox(&dispatch.event_id)
            .await?
            .ok_or(MatrixRuntimeError::MissingInbox)?;
        let reconciled = self
            .process_inbox_locked(
                &inbox,
                MatrixRecoveryPurpose::Projection,
                now_ms.max(dispatch.updated_at_ms),
            )
            .await?;
        match &reconciled {
            MatrixDispatchOutcome::Admitted { dispatch: current }
            | MatrixDispatchOutcome::Completed { dispatch: current }
                if same_history_identity(&dispatch, current) =>
            {
                Ok(reconciled)
            }
            MatrixDispatchOutcome::Quarantined { event_id } if event_id == &dispatch.event_id => {
                Ok(reconciled)
            }
            _ => Err(MatrixRuntimeError::IdentityConflict),
        }
    }

    /// Admission is released before entering this projection-only section.
    /// Re-read the exact dispatch because live projection may have completed
    /// it while this caller waited. Every durable write retains store guards.
    pub(super) async fn observe_reconciled_outcome(
        &self,
        outcome: MatrixDispatchOutcome,
        now_ms: u64,
        remaining_pages: &mut usize,
    ) -> Result<MatrixDispatchOutcome, MatrixRuntimeError> {
        let MatrixDispatchOutcome::Admitted { dispatch } = outcome else {
            return Ok(outcome);
        };
        if *remaining_pages == 0 {
            return Ok(MatrixDispatchOutcome::Admitted { dispatch });
        }
        let _projection = self
            .telemetry
            .acquire(&self.projection, GateKind::Projection)
            .await?;
        let current = self
            .store
            .inbox_dispatch(&dispatch.event_id)
            .await?
            .ok_or(MatrixRuntimeError::MissingInbox)?;
        if !same_history_identity(&dispatch, &current) {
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
            return Ok(MatrixDispatchOutcome::Quarantined {
                event_id: current.event_id,
            });
        }
        match current.state {
            InboxDispatchState::Completed => {
                Ok(MatrixDispatchOutcome::Completed { dispatch: current })
            }
            InboxDispatchState::Admitted => {
                self.recover_admitted_turn(current, now_ms, remaining_pages)
                    .await
            }
            _ => Err(MatrixRuntimeError::IdentityConflict),
        }
    }

    pub(super) async fn recover_admitted_turn(
        &self,
        dispatch: InboxDispatchRecord,
        now_ms: u64,
        remaining_pages: &mut usize,
    ) -> Result<MatrixDispatchOutcome, MatrixRuntimeError> {
        if self
            .store
            .is_scope_quarantined(
                &dispatch.room_id,
                dispatch.binding_revision,
                dispatch.generation,
            )
            .await?
        {
            return Ok(MatrixDispatchOutcome::Quarantined {
                event_id: dispatch.event_id,
            });
        }
        if *remaining_pages == 0 {
            return Ok(MatrixDispatchOutcome::Admitted { dispatch });
        }
        let thread_id = dispatch.thread_id.as_deref().ok_or_else(|| {
            MatrixRuntimeError::Protocol("admitted Matrix dispatch has no thread".to_string())
        })?;
        let turn_id = dispatch.turn_id.as_deref().ok_or_else(|| {
            MatrixRuntimeError::Protocol("admitted Matrix dispatch has no turn".to_string())
        })?;
        let mut cursor = self.store.turn_recovery_cursor(&dispatch).await?;
        let mut seen_cursors = HashSet::new();
        if let Some(cursor) = &cursor {
            seen_cursors.insert(cursor.clone());
        }
        while *remaining_pages > 0 {
            *remaining_pages -= 1;
            let page = self
                .bridge
                .list_persisted_turns(thread_id, cursor.as_deref())
                .await?;
            if page.data.len() > crate::PERSISTED_TURN_PAGE_SIZE as usize {
                return Err(MatrixRuntimeError::Protocol(
                    "persisted Matrix turn page exceeded its requested bound".to_string(),
                ));
            }
            let mut matching = page.data.into_iter().filter(|turn| turn.id == turn_id);
            if let Some(turn) = matching.next() {
                if matching.next().is_some() {
                    return Err(MatrixRuntimeError::Protocol(
                        "persisted Matrix history repeated the exact turn identity".to_string(),
                    ));
                }
                if turn.status == TurnStatus::InProgress {
                    self.store
                        .advance_turn_recovery_cursor(
                            &dispatch,
                            cursor.as_deref(),
                            /*next*/ None,
                        )
                        .await?;
                    return Ok(MatrixDispatchOutcome::Admitted { dispatch });
                }
                let inbox = self
                    .store
                    .inbox(&dispatch.event_id)
                    .await?
                    .ok_or(MatrixRuntimeError::MissingInbox)?;
                let expected_input = supported_text_input(&inbox).map_err(|_| {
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
                let exact_input = exact_user_items.next().ok_or_else(|| {
                    MatrixRuntimeError::Protocol(
                        "persisted Matrix terminal turn lacks full exact client/input identity"
                            .to_string(),
                    )
                })?;
                if turn.items_view != TurnItemsView::Full
                    || exact_user_items.next().is_some()
                    || crate::bridge_user_input_payload_sha256(exact_input)?
                        != crate::bridge_user_input_payload_sha256(&expected_input)?
                {
                    return Err(MatrixRuntimeError::Protocol(
                        "persisted Matrix terminal turn lacks full exact client/input identity"
                            .to_string(),
                    ));
                }
                let mut item_ids = HashSet::new();
                for item in &turn.items {
                    if let ThreadItem::AgentMessage { id, .. } = item
                        && (id.is_empty() || !item_ids.insert(id))
                    {
                        return Err(MatrixRuntimeError::Protocol(
                            "persisted Matrix terminal turn has ambiguous agent item identities"
                                .to_string(),
                        ));
                    }
                }
                // Reset before projection. A crash after any final enqueue
                // replays the same durable ids and exact payload revisions.
                self.store
                    .advance_turn_recovery_cursor(&dispatch, cursor.as_deref(), /*next*/ None)
                    .await?;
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
                            now_ms,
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
                    now_ms,
                )
                .await?;
                let admission = admission_from_dispatch(&dispatch, turn_id, now_ms)?;
                let completed = self
                    .store
                    .complete_inbox_dispatch(&admission, now_ms.max(dispatch.updated_at_ms))
                    .await?;
                return Ok(MatrixDispatchOutcome::Completed {
                    dispatch: completed,
                });
            }
            if let Some(next) = &page.next_cursor
                && !seen_cursors.insert(next.clone())
            {
                return Err(MatrixRuntimeError::Protocol(
                    "persisted Matrix turn history returned a repeated cursor".to_string(),
                ));
            }
            self.store
                .advance_turn_recovery_cursor(
                    &dispatch,
                    cursor.as_deref(),
                    page.next_cursor.as_deref(),
                )
                .await?;
            cursor = page.next_cursor;
            if cursor.is_none() {
                break;
            }
        }
        // Each page checkpoint survives restart, so turns older than one
        // bounded observation window remain reachable on the next poll.
        Ok(MatrixDispatchOutcome::Admitted { dispatch })
    }
}

fn same_history_identity(left: &InboxDispatchRecord, right: &InboxDispatchRecord) -> bool {
    left.event_id == right.event_id
        && left.client_user_message_id == right.client_user_message_id
        && left.room_id == right.room_id
        && left.binding_revision == right.binding_revision
        && left.generation == right.generation
        && left.project_id == right.project_id
        && left.thread_id == right.thread_id
        && left.queued_submission_id == right.queued_submission_id
        && left.turn_id == right.turn_id
}
