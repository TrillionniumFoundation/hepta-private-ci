//! Bounded continuation of canonical turn discovery across recovery polls.

use super::*;
use crate::MatrixPersistedTurnWindow;

enum ShellWindow {
    Pending {
        next_cursor: Option<String>,
    },
    Found {
        turn: Box<Turn>,
        page_cursor: Option<String>,
        pages_read: usize,
    },
}

impl<T: MatrixAppServerTransport> MatrixAppServerBridge<T> {
    pub(crate) async fn read_persisted_turn_window(
        &self,
        binding: &RoomThreadBinding,
        turn_id: &str,
        cursor: Option<&str>,
    ) -> Result<MatrixPersistedTurnWindow, MatrixBridgeError> {
        let mut remaining_pages = MAX_RECONCILIATION_PAGES * 2;
        self.read_persisted_turn_window_inner(
            binding,
            turn_id,
            cursor,
            MAX_RECONCILIATION_PAGES,
            &mut remaining_pages,
        )
        .await
    }

    pub(crate) async fn read_persisted_turn_window_with_budget(
        &self,
        binding: &RoomThreadBinding,
        turn_id: &str,
        cursor: Option<&str>,
        remaining_pages: &mut usize,
    ) -> Result<MatrixPersistedTurnWindow, MatrixBridgeError> {
        let page_limit = MAX_RECONCILIATION_PAGES.min(*remaining_pages);
        self.read_persisted_turn_window_inner(binding, turn_id, cursor, page_limit, remaining_pages)
            .await
    }

    async fn read_persisted_turn_window_inner(
        &self,
        binding: &RoomThreadBinding,
        turn_id: &str,
        cursor: Option<&str>,
        page_limit: usize,
        remaining_pages: &mut usize,
    ) -> Result<MatrixPersistedTurnWindow, MatrixBridgeError> {
        if binding.project_id.is_empty() || binding.thread_id.is_empty() || turn_id.is_empty() {
            return Err(MatrixBridgeError::Invalid(
                "persisted Matrix turn requires an exact project/thread/turn".to_string(),
            ));
        }
        if let Some(cursor) = cursor {
            validate_cursor(cursor)?;
        }
        if page_limit == 0 {
            return Ok(MatrixPersistedTurnWindow::Pending {
                next_cursor: cursor.map(str::to_owned),
            });
        }
        let _operation = self.operation.acquire().await.map_err(|_| {
            MatrixBridgeError::Protocol("Matrix bridge operation gate closed".to_string())
        })?;
        if !self.read_canonical_thread(binding).await? {
            return Ok(MatrixPersistedTurnWindow::Pending { next_cursor: None });
        }
        let (mut turn, page_cursor, pages_read) = match self
            .find_persisted_turn_window(binding, turn_id, cursor, page_limit, remaining_pages)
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
            ShellWindow::Found {
                turn,
                page_cursor,
                pages_read,
            } => (turn, page_cursor, pages_read),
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
        if *remaining_pages < pages_read {
            // The shell was found at the budget edge. Persist only the cursor
            // for its actual page; a later pass must reread and revalidate it.
            if !self.read_canonical_thread(binding).await? {
                return Err(incomplete(
                    "persisted thread changed during recovery window",
                ));
            }
            return Ok(MatrixPersistedTurnWindow::Pending {
                next_cursor: page_cursor,
            });
        }
        let items = self.read_persisted_items(binding, turn_id).await?;
        if self.read_persisted_items(binding, turn_id).await? != items {
            return Err(incomplete("persisted turn changed during recovery reads"));
        }
        // Recheck from the same bounded window, not from an unbounded prefix.
        // Only the stable shell/items and concrete thread checks authorize data.
        match self
            .find_persisted_turn_window(binding, turn_id, cursor, page_limit, remaining_pages)
            .await?
        {
            ShellWindow::Found {
                turn: rechecked, ..
            } if rechecked.as_ref() == turn.as_ref() => {}
            ShellWindow::Found { .. } | ShellWindow::Pending { .. } => {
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
        page_limit: usize,
        remaining_pages: &mut usize,
    ) -> Result<ShellWindow, MatrixBridgeError> {
        let mut cursor = initial.map(str::to_owned);
        let mut cursors = HashSet::new();
        if let Some(initial) = initial {
            cursors.insert(initial.to_string());
        }
        let mut turns = HashSet::new();
        for page_index in 0..page_limit {
            if *remaining_pages == 0 {
                break;
            }
            *remaining_pages -= 1;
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
                return Ok(ShellWindow::Found {
                    turn,
                    page_cursor: cursor,
                    pages_read: page_index + 1,
                });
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
