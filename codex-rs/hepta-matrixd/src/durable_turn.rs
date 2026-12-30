//! Canonical persisted output reads, separate from live App Server events and
//! from the atomic queue reconciliation that authorizes an admitted turn.

use codex_app_server_protocol::ThreadItemsListParams;
use codex_app_server_protocol::ThreadTurnsListParams;
use codex_app_server_protocol::Turn;
use codex_app_server_protocol::TurnItemsView;
use codex_app_server_protocol::TurnStatus;

use super::*;

#[path = "durable_turn_window.rs"]
mod window;

impl<T: MatrixAppServerTransport> MatrixAppServerBridge<T> {
    pub(crate) async fn read_persisted_turn(
        &self,
        binding: &RoomThreadBinding,
        turn_id: &str,
    ) -> Result<Option<Turn>, MatrixBridgeError> {
        if binding.project_id.is_empty() || binding.thread_id.is_empty() || turn_id.is_empty() {
            return Err(MatrixBridgeError::Invalid(
                "persisted Matrix turn requires an exact project/thread/turn".to_string(),
            ));
        }
        let _operation = self.operation.acquire().await.map_err(|_| {
            MatrixBridgeError::Protocol("Matrix bridge operation gate closed".to_string())
        })?;
        if !self.read_canonical_thread(binding).await? {
            return Ok(None);
        }
        let Some(mut turn) = self.find_persisted_turn(binding, turn_id).await? else {
            return Ok(None);
        };
        // An unloaded in-progress turn can be presented as Interrupted. The
        // actual persisted terminal timestamp is required independently.
        if turn.status == TurnStatus::InProgress || turn.completed_at.is_none_or(|at| at <= 0) {
            return Ok(None);
        }
        let items = self.read_persisted_items(binding, turn_id).await?;
        // These RPCs are not a snapshot transaction. Recheck the complete item
        // sequence and terminal shell before accepting a stable observation.
        // A changed or incomplete read remains unresolved, never a new input.
        if self.read_persisted_items(binding, turn_id).await? != items
            || self.find_persisted_turn(binding, turn_id).await?.as_ref() != Some(&turn)
            || !self.read_canonical_thread(binding).await?
        {
            return Err(incomplete("persisted turn changed during recovery reads"));
        }
        turn.items = items;
        turn.items_view = TurnItemsView::Full;
        Ok(Some(turn))
    }

    async fn read_canonical_thread(
        &self,
        binding: &RoomThreadBinding,
    ) -> Result<bool, MatrixBridgeError> {
        let history = self
            .transport
            .read_thread(binding.thread_id.clone())
            .await?;
        validate_thread(
            &history.thread,
            &binding.project_id,
            &self.config.workspace_root,
        )?;
        if history.thread.id != binding.thread_id {
            return Err(MatrixBridgeError::Protocol(
                "persisted history returned a different thread".to_string(),
            ));
        }
        // Legacy history synthesizes item-N identifiers. Those cannot stand in
        // for the canonical live item identities used by the durable outbox.
        Ok(history.history_mode == ThreadHistoryMode::Paginated)
    }

    async fn find_persisted_turn(
        &self,
        binding: &RoomThreadBinding,
        turn_id: &str,
    ) -> Result<Option<Turn>, MatrixBridgeError> {
        let mut cursor = None;
        let mut cursors = HashSet::new();
        let mut turns = HashSet::new();
        for _ in 0..MAX_RECONCILIATION_PAGES {
            let page = self
                .transport
                .list_turns(ThreadTurnsListParams {
                    thread_id: binding.thread_id.clone(),
                    cursor: cursor.clone(),
                    limit: Some(self.config.page_size),
                    sort_direction: Some(SortDirection::Desc),
                    items_view: Some(TurnItemsView::NotLoaded),
                })
                .await?;
            if page.data.len() > self.config.page_size as usize {
                return Err(incomplete("turn history exceeded the requested page size"));
            }
            let mut found = None;
            for turn in page.data {
                if turn.id.is_empty()
                    || !turns.insert(turn.id.clone())
                    || turn.items_view != TurnItemsView::NotLoaded
                    || !turn.items.is_empty()
                {
                    return Err(incomplete(
                        "turn history has duplicate identities or a non-empty shell",
                    ));
                }
                if turn.id == turn_id {
                    found = Some(turn);
                }
            }
            if let Some(next) = &page.next_cursor {
                advance_cursor(&mut cursors, next)?;
            }
            if found.is_some() {
                return Ok(found);
            }
            let Some(next) = page.next_cursor else {
                return Ok(None);
            };
            cursor = Some(next);
        }
        Err(incomplete(
            "turn history exceeded the reconciliation page bound",
        ))
    }

    async fn read_persisted_items(
        &self,
        binding: &RoomThreadBinding,
        turn_id: &str,
    ) -> Result<Vec<codex_app_server_protocol::ThreadItem>, MatrixBridgeError> {
        let mut cursor = None;
        let mut cursors = HashSet::new();
        let mut ids = HashSet::new();
        let mut items = Vec::new();
        for _ in 0..MAX_RECONCILIATION_PAGES {
            let page = self
                .transport
                .list_items(ThreadItemsListParams {
                    thread_id: binding.thread_id.clone(),
                    turn_id: Some(turn_id.to_string()),
                    cursor: cursor.clone(),
                    limit: Some(self.config.page_size),
                    sort_direction: Some(SortDirection::Asc),
                })
                .await?;
            if page.data.len() > self.config.page_size as usize {
                return Err(incomplete("item history exceeded the requested page size"));
            }
            for entry in page.data {
                if entry.turn_id != turn_id {
                    return Err(MatrixBridgeError::Protocol(
                        "persisted item belongs to a different turn".to_string(),
                    ));
                }
                let id = entry.item.id();
                if id.is_empty() || !ids.insert(id.to_string()) {
                    return Err(incomplete("item history has duplicate or empty identities"));
                }
                items.push(entry.item);
            }
            let Some(next) = page.next_cursor else {
                return Ok(items);
            };
            advance_cursor(&mut cursors, &next)?;
            cursor = Some(next);
        }
        Err(incomplete(
            "item history exceeded the reconciliation page bound",
        ))
    }
}

fn advance_cursor(cursors: &mut HashSet<String>, next: &str) -> Result<(), MatrixBridgeError> {
    if next.is_empty() || !cursors.insert(next.to_string()) {
        return Err(incomplete(
            "persisted history repeated an opaque pagination cursor",
        ));
    }
    Ok(())
}

fn incomplete(reason: &str) -> MatrixBridgeError {
    MatrixBridgeError::IncompleteHistory(reason.to_string())
}

#[cfg(test)]
#[path = "durable_turn_tests.rs"]
mod tests;
