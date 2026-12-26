//! Bounded continuation of canonical turn discovery across recovery polls.

use super::*;
use crate::MatrixPersistedTurnWindow;

enum ShellWindow {
    Pending { next_cursor: Option<String> },
    Found(Box<Turn>),
}

impl<T: MatrixAppServerTransport> MatrixAppServerBridge<T> {
    pub(crate) async fn read_persisted_turn_window(
        &self,
        binding: &RoomThreadBinding,
        turn_id: &str,
        cursor: Option<&str>,
    ) -> Result<MatrixPersistedTurnWindow, MatrixBridgeError> {
        if binding.project_id.is_empty() || binding.thread_id.is_empty() || turn_id.is_empty() {
            return Err(MatrixBridgeError::Invalid(
                "persisted Matrix turn requires an exact project/thread/turn".to_string(),
            ));
        }
        if let Some(cursor) = cursor {
            validate_cursor(cursor)?;
        }
        let _operation = self.operation.acquire().await.map_err(|_| {
            MatrixBridgeError::Protocol("Matrix bridge operation gate closed".to_string())
        })?;
        if !self.read_canonical_thread(binding).await? {
            return Ok(MatrixPersistedTurnWindow::Pending { next_cursor: None });
        }
        let mut turn = match self
            .find_persisted_turn_window(binding, turn_id, cursor)
            .await?
        {
            ShellWindow::Pending { next_cursor } => {
                if !self.read_canonical_thread(binding).await? {
                    return Err(incomplete(
                        "persisted thread changed during recovery window",
                    ));
                }
                return Ok(MatrixPersistedTurnWindow::Pending { next_cursor });
            }
            ShellWindow::Found(turn) => turn,
        };
        // Finding a shell is not completion, including synthesized interruption.
        if turn.status == TurnStatus::InProgress || turn.completed_at.is_none_or(|at| at <= 0) {
            if !self.read_canonical_thread(binding).await? {
                return Err(incomplete(
                    "persisted thread changed during recovery window",
                ));
            }
            return Ok(MatrixPersistedTurnWindow::Pending { next_cursor: None });
        }
        let items = self.read_persisted_items(binding, turn_id).await?;
        if self.read_persisted_items(binding, turn_id).await? != items {
            return Err(incomplete("persisted turn changed during recovery reads"));
        }
        // Recheck from the same bounded window, not from an unbounded prefix.
        // Only the stable shell/items and concrete thread checks authorize data.
        match self
            .find_persisted_turn_window(binding, turn_id, cursor)
            .await?
        {
            ShellWindow::Found(rechecked) if rechecked.as_ref() == turn.as_ref() => {}
            ShellWindow::Found(_) | ShellWindow::Pending { .. } => {
                return Err(incomplete("persisted turn changed during recovery reads"));
            }
        }
        if !self.read_canonical_thread(binding).await? {
            return Err(incomplete("persisted turn changed during recovery reads"));
        }
        turn.items = items;
        turn.items_view = TurnItemsView::Full;
        Ok(MatrixPersistedTurnWindow::Complete(turn))
    }

    async fn find_persisted_turn_window(
        &self,
        binding: &RoomThreadBinding,
        turn_id: &str,
        initial: Option<&str>,
    ) -> Result<ShellWindow, MatrixBridgeError> {
        let mut cursor = initial.map(str::to_owned);
        let mut cursors = HashSet::new();
        if let Some(initial) = initial {
            cursors.insert(initial.to_string());
        }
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
                    found = Some(Box::new(turn));
                }
            }
            if let Some(next) = &page.next_cursor {
                validate_cursor(next)?;
                advance_cursor(&mut cursors, next)?;
            }
            if let Some(turn) = found {
                return Ok(ShellWindow::Found(turn));
            }
            let Some(next) = page.next_cursor else {
                return Ok(ShellWindow::Pending { next_cursor: None });
            };
            cursor = Some(next);
        }
        Ok(ShellWindow::Pending {
            next_cursor: cursor,
        })
    }
}

fn validate_cursor(cursor: &str) -> Result<(), MatrixBridgeError> {
    if cursor.is_empty() || cursor.len() > 4_096 || cursor.chars().any(char::is_control) {
        return Err(incomplete(
            "persisted history returned an invalid opaque cursor",
        ));
    }
    Ok(())
}
