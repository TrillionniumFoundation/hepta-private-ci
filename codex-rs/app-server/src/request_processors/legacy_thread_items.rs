use crate::error_code::internal_error;
use crate::error_code::invalid_request;
use codex_app_server_protocol::JSONRPCErrorError;
use codex_app_server_protocol::SortDirection;
use codex_app_server_protocol::ThreadItemEntry;
use codex_app_server_protocol::ThreadItemsListResponse;
use codex_app_server_protocol::Turn;
use serde::Deserialize;
use serde::Serialize;

const CURSOR_VERSION: u8 = 1;
const MAX_CURSOR_BYTES: usize = 2048;

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct LegacyThreadItemsCursor {
    version: u8,
    thread_id: String,
    turn_id: Option<String>,
    anchor_turn_id: String,
    anchor_item_id: String,
    include_anchor: bool,
}

/// Page the same reconstructed legacy items exposed by thread/read and
/// thread/turns/list. The transport response is bounded; legacy rollout replay
/// still reconstructs the complete history for each request.
pub(super) fn paginate_legacy_thread_items(
    thread_id: &str,
    turns: Vec<Turn>,
    turn_id: Option<&str>,
    cursor: Option<&str>,
    page_size: usize,
    sort_direction: SortDirection,
) -> Result<ThreadItemsListResponse, JSONRPCErrorError> {
    let anchor = cursor
        .map(|cursor| parse_cursor(cursor, thread_id, turn_id))
        .transpose()?;
    let mut entries: Vec<_> = turns
        .into_iter()
        .filter(|turn| turn_id.is_none_or(|turn_id| turn.id == turn_id))
        .flat_map(|turn| {
            let turn_id = turn.id;
            turn.items.into_iter().map(move |item| ThreadItemEntry {
                turn_id: turn_id.clone(),
                item,
            })
        })
        .collect();
    if sort_direction == SortDirection::Desc {
        entries.reverse();
    }
    let start = match anchor.as_ref() {
        Some(anchor) => {
            let index = entries
                .iter()
                .position(|entry| {
                    entry.turn_id == anchor.anchor_turn_id
                        && entry.item.id() == anchor.anchor_item_id
                })
                .ok_or_else(|| {
                    invalid_request("invalid cursor: anchor item is no longer present")
                })?;
            index + usize::from(!anchor.include_anchor)
        }
        None => 0,
    };
    let mut remaining = entries.into_iter().skip(start);
    let data: Vec<_> = remaining
        .by_ref()
        .take(page_size.max(/*other*/ 1))
        .collect();
    let has_more = remaining.next().is_some();
    let backwards_cursor = data
        .first()
        .map(|entry| serialize_cursor(thread_id, turn_id, entry, /*include_anchor*/ true))
        .transpose()?;
    let next_cursor = if has_more {
        data.last()
            .map(|entry| serialize_cursor(thread_id, turn_id, entry, /*include_anchor*/ false))
            .transpose()?
    } else {
        None
    };

    Ok(ThreadItemsListResponse {
        data,
        next_cursor,
        backwards_cursor,
    })
}

fn parse_cursor(
    cursor: &str,
    thread_id: &str,
    turn_id: Option<&str>,
) -> Result<LegacyThreadItemsCursor, JSONRPCErrorError> {
    if cursor.len() > MAX_CURSOR_BYTES {
        return Err(invalid_request(
            "invalid cursor: legacy items cursor is too large",
        ));
    }
    let cursor: LegacyThreadItemsCursor = serde_json::from_str(cursor)
        .map_err(|_| invalid_request("invalid cursor: malformed legacy items cursor"))?;
    if cursor.version != CURSOR_VERSION
        || cursor.thread_id != thread_id
        || cursor.turn_id.as_deref() != turn_id
    {
        return Err(invalid_request(
            "invalid cursor: legacy items cursor scope does not match",
        ));
    }
    Ok(cursor)
}

fn serialize_cursor(
    thread_id: &str,
    turn_id: Option<&str>,
    entry: &ThreadItemEntry,
    include_anchor: bool,
) -> Result<String, JSONRPCErrorError> {
    let cursor = serde_json::to_string(&LegacyThreadItemsCursor {
        version: CURSOR_VERSION,
        thread_id: thread_id.to_string(),
        turn_id: turn_id.map(str::to_string),
        anchor_turn_id: entry.turn_id.clone(),
        anchor_item_id: entry.item.id().to_string(),
        include_anchor,
    })
    .map_err(|err| internal_error(format!("failed to serialize thread items cursor: {err}")))?;
    if cursor.len() > MAX_CURSOR_BYTES {
        return Err(internal_error(
            "legacy thread items cursor exceeds supported size",
        ));
    }
    Ok(cursor)
}

#[cfg(test)]
mod tests {
    use super::*;
    use codex_app_server_protocol::ThreadItem;
    use codex_app_server_protocol::TurnItemsView;
    use codex_app_server_protocol::TurnStatus;
    use codex_app_server_protocol::UserInput;
    use pretty_assertions::assert_eq;

    fn user_item(id: &str) -> ThreadItem {
        ThreadItem::UserMessage {
            id: id.to_string(),
            client_id: Some(format!("client-{id}")),
            content: vec![UserInput::Text {
                text: format!("input-{id}"),
                text_elements: Vec::new(),
            }],
        }
    }

    fn turn(id: &str, items: &[&str]) -> Turn {
        Turn {
            id: id.to_string(),
            items: items.iter().map(|id| user_item(id)).collect(),
            items_view: TurnItemsView::Full,
            status: TurnStatus::Completed,
            error: None,
            started_at: None,
            completed_at: None,
            duration_ms: None,
        }
    }

    fn history() -> Vec<Turn> {
        vec![turn("turn-a", &["a", "b"]), turn("turn-b", &["c"])]
    }

    fn item_ids(page: &ThreadItemsListResponse) -> Vec<&str> {
        page.data.iter().map(|entry| entry.item.id()).collect()
    }

    #[test]
    fn pages_ascending_and_preserves_original_user_fields() {
        let first = paginate_legacy_thread_items(
            "thread",
            history(),
            /*turn_id*/ None,
            /*cursor*/ None,
            /*page_size*/ 2,
            SortDirection::Asc,
        )
        .unwrap();
        assert_eq!(item_ids(&first), vec!["a", "b"]);
        assert_eq!(first.data[0].turn_id, "turn-a");
        assert_eq!(first.data[0].item, user_item("a"));
        assert_eq!(first.data[1].item, user_item("b"));
        let second = paginate_legacy_thread_items(
            "thread",
            history(),
            /*turn_id*/ None,
            first.next_cursor.as_deref(),
            /*page_size*/ 2,
            SortDirection::Asc,
        )
        .unwrap();
        assert_eq!(item_ids(&second), vec!["c"]);
        assert_eq!(second.data[0].turn_id, "turn-b");
        assert_eq!(second.data[0].item, user_item("c"));
        assert!(second.next_cursor.is_none());
    }

    #[test]
    fn pages_descending_and_reverses_from_inclusive_backwards_anchor() {
        let first = paginate_legacy_thread_items(
            "thread",
            history(),
            /*turn_id*/ None,
            /*cursor*/ None,
            /*page_size*/ 2,
            SortDirection::Desc,
        )
        .unwrap();
        assert_eq!(item_ids(&first), vec!["c", "b"]);
        let older = paginate_legacy_thread_items(
            "thread",
            history(),
            /*turn_id*/ None,
            first.next_cursor.as_deref(),
            /*page_size*/ 2,
            SortDirection::Desc,
        )
        .unwrap();
        assert_eq!(item_ids(&older), vec!["a"]);
        assert!(older.next_cursor.is_none());
        let newer = paginate_legacy_thread_items(
            "thread",
            vec![turn("turn-a", &["a", "b"]), turn("turn-b", &["c", "d"])],
            /*turn_id*/ None,
            first.backwards_cursor.as_deref(),
            /*page_size*/ 2,
            SortDirection::Asc,
        )
        .unwrap();
        assert_eq!(item_ids(&newer), vec!["c", "d"]);
    }

    #[test]
    fn turn_filter_has_independent_cursor_scope() {
        let first = paginate_legacy_thread_items(
            "thread",
            history(),
            Some("turn-a"),
            /*cursor*/ None,
            /*page_size*/ 1,
            SortDirection::Asc,
        )
        .unwrap();
        assert_eq!(item_ids(&first), vec!["a"]);
        let second = paginate_legacy_thread_items(
            "thread",
            history(),
            Some("turn-a"),
            first.next_cursor.as_deref(),
            /*page_size*/ 1,
            SortDirection::Asc,
        )
        .unwrap();
        assert_eq!(item_ids(&second), vec!["b"]);
        assert!(second.next_cursor.is_none());
        for filter in [None, Some("turn-b")] {
            let error = paginate_legacy_thread_items(
                "thread",
                history(),
                filter,
                first.next_cursor.as_deref(),
                /*page_size*/ 1,
                SortDirection::Asc,
            )
            .unwrap_err();
            assert_eq!(
                error.message,
                "invalid cursor: legacy items cursor scope does not match"
            );
        }
    }

    #[test]
    fn rejects_cross_thread_unknown_version_and_malformed_cursors() {
        let first = paginate_legacy_thread_items(
            "thread",
            history(),
            /*turn_id*/ None,
            /*cursor*/ None,
            /*page_size*/ 1,
            SortDirection::Asc,
        )
        .unwrap();
        let cursor = first.next_cursor.unwrap();
        let error = paginate_legacy_thread_items(
            "other-thread",
            history(),
            /*turn_id*/ None,
            Some(&cursor),
            /*page_size*/ 1,
            SortDirection::Asc,
        )
        .unwrap_err();
        assert_eq!(
            error.message,
            "invalid cursor: legacy items cursor scope does not match"
        );
        let mut unknown: serde_json::Value = serde_json::from_str(&cursor).unwrap();
        unknown["version"] = serde_json::json!(2);
        let error = paginate_legacy_thread_items(
            "thread",
            history(),
            /*turn_id*/ None,
            Some(&unknown.to_string()),
            /*page_size*/ 1,
            SortDirection::Asc,
        )
        .unwrap_err();
        assert_eq!(
            error.message,
            "invalid cursor: legacy items cursor scope does not match"
        );
        let error = paginate_legacy_thread_items(
            "thread",
            Vec::new(),
            /*turn_id*/ None,
            Some("{}"),
            /*page_size*/ 1,
            SortDirection::Asc,
        )
        .unwrap_err();
        assert_eq!(
            error.message,
            "invalid cursor: malformed legacy items cursor"
        );
        let oversized = "x".repeat(MAX_CURSOR_BYTES + 1);
        let error = paginate_legacy_thread_items(
            "thread",
            history(),
            /*turn_id*/ None,
            Some(&oversized),
            /*page_size*/ 1,
            SortDirection::Asc,
        )
        .unwrap_err();
        assert_eq!(
            error.message,
            "invalid cursor: legacy items cursor is too large"
        );
    }

    #[test]
    fn missing_anchor_after_rollback_fails_even_for_empty_history() {
        let first = paginate_legacy_thread_items(
            "thread",
            history(),
            /*turn_id*/ None,
            /*cursor*/ None,
            /*page_size*/ 1,
            SortDirection::Desc,
        )
        .unwrap();
        for remaining in [vec![turn("turn-a", &["a", "b"])], Vec::new()] {
            let error = paginate_legacy_thread_items(
                "thread",
                remaining,
                /*turn_id*/ None,
                first.backwards_cursor.as_deref(),
                /*page_size*/ 1,
                SortDirection::Asc,
            )
            .unwrap_err();
            assert_eq!(
                error.message,
                "invalid cursor: anchor item is no longer present"
            );
        }
    }

    #[test]
    fn absent_turn_filter_returns_empty_page_without_cursors() {
        let empty = paginate_legacy_thread_items(
            "thread",
            history(),
            Some("absent"),
            /*cursor*/ None,
            /*page_size*/ 1,
            SortDirection::Asc,
        )
        .unwrap();
        assert!(empty.data.is_empty());
        assert!(empty.next_cursor.is_none());
        assert!(empty.backwards_cursor.is_none());
    }
}
