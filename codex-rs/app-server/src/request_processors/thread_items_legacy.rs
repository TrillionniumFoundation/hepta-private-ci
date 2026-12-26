//! Item pages use the original store. Legacy rollouts share the existing turn
//! reconstruction and live overlay, without creating another history index.
use super::*;
use sha2::Digest;
use sha2::Sha256;

const LEGACY_ITEM_ANCHOR_VERSION: u8 = 1;

#[derive(serde::Serialize, serde::Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct LegacyItemCursor {
    thread_id: ThreadId,
    turn_id: String,
    item_id: String,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    legacy_anchor: Option<LegacyItemAnchor>,
    include_anchor: bool,
}

#[derive(Clone, serde::Serialize, serde::Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct LegacyItemAnchor {
    version: u8,
    index: usize,
    content_sha256: String,
    projection_sha256: String,
}

impl ThreadRequestProcessor {
    pub(super) async fn thread_items_list_response_inner(
        &self,
        params: ThreadItemsListParams,
    ) -> Result<ThreadItemsListResponse, JSONRPCErrorError> {
        let thread_id = ThreadId::from_string(&params.thread_id)
            .map_err(|err| invalid_request(format!("invalid thread id: {err}")))?;
        match self
            .thread_store
            .read_thread(StoreReadThreadParams {
                thread_id,
                include_archived: true,
                include_history: false,
            })
            .await
        {
            Ok(thread) if thread.history_mode == ThreadHistoryMode::Paginated => {}
            Ok(_) => return self.legacy_thread_items_page(thread_id, params).await,
            Err(ThreadStoreError::ThreadNotFound { thread_id: missing })
                if missing == thread_id =>
            {
                return self.legacy_thread_items_page(thread_id, params).await;
            }
            Err(ThreadStoreError::InvalidRequest { message })
                if message == format!("no rollout found for thread id {thread_id}") =>
            {
                return self.legacy_thread_items_page(thread_id, params).await;
            }
            Err(error) => return Err(paginated_history_list_error(error)),
        }
        let page = self
            .thread_store
            .list_items(StoreListItemsParams {
                thread_id,
                turn_id: params.turn_id,
                include_archived: true,
                cursor: params.cursor,
                page_size: params
                    .limit
                    .map(|value| value as usize)
                    .unwrap_or(THREAD_ITEMS_DEFAULT_LIMIT)
                    .clamp(1, THREAD_ITEMS_MAX_LIMIT),
                sort_direction: match params.sort_direction.unwrap_or(SortDirection::Asc) {
                    SortDirection::Asc => StoreSortDirection::Asc,
                    SortDirection::Desc => StoreSortDirection::Desc,
                },
                sort_key: StoreItemSortKey::CreatedAtOrdinal,
                after_updated_at_ordinal: None,
            })
            .await
            .map_err(paginated_history_list_error)?;
        let data = page
            .items
            .into_iter()
            .map(|stored_item| {
                let turn_id = stored_item.turn_id.clone();
                let item = deserialize_stored_thread_item(stored_item)?;
                Ok(ThreadItemEntry { turn_id, item })
            })
            .collect::<Result<Vec<_>, JSONRPCErrorError>>()?;
        Ok(ThreadItemsListResponse {
            data,
            next_cursor: page.next_cursor,
            backwards_cursor: page.backwards_cursor,
        })
    }

    async fn legacy_thread_items_page(
        &self,
        thread_id: ThreadId,
        params: ThreadItemsListParams,
    ) -> Result<ThreadItemsListResponse, JSONRPCErrorError> {
        let items = self
            .load_thread_turns_list_history(thread_id)
            .await
            .map_err(thread_read_view_error)?;
        let loaded = self.thread_manager.get_thread(thread_id).await.ok();
        let running = match loaded.as_ref() {
            Some(thread) => matches!(thread.agent_status().await, AgentStatus::Running),
            None => false,
        };
        let active = if loaded.is_some() {
            let state = self.thread_state_manager.thread_state(thread_id).await;

            state.lock().await.active_turn_snapshot()
        } else {
            None
        };
        let turns = reconstruct_thread_turns_for_turns_list(
            &items,
            self.thread_watch_manager
                .loaded_status_for_thread(&thread_id.to_string())
                .await,
            running,
            active,
        );
        legacy_item_page(thread_id, turns, params)
    }
}

fn legacy_item_page(
    thread_id: ThreadId,
    turns: Vec<Turn>,
    params: ThreadItemsListParams,
) -> Result<ThreadItemsListResponse, JSONRPCErrorError> {
    // Like legacy turn pages this replays the original rollout, including
    // rollback/compaction, but only the requested item page crosses RPC.
    let mut entries = Vec::new();
    for turn in turns {
        let mut projection = Sha256::new();
        let mut projected_items = Vec::with_capacity(turn.items.len());
        let mut legacy_index = 0;
        for item in turn.items {
            let legacy_anchor = if matches!(
                &item,
                ThreadItem::UserMessage { .. }
                    | ThreadItem::AgentMessage { .. }
                    | ThreadItem::Reasoning { .. }
                    | ThreadItem::ContextCompaction { .. }
                    | ThreadItem::EnteredReviewMode { .. }
                    | ThreadItem::ExitedReviewMode { .. }
            ) {
                let mut content = serde_json::to_value(&item).map_err(|err| {
                    internal_error(format!("failed to identify legacy item: {err}"))
                })?;
                content["id"] = serde_json::Value::Null;
                let content = serde_json::to_vec(&content).map_err(|err| {
                    internal_error(format!("failed to identify legacy item: {err}"))
                })?;
                let digest = Sha256::digest(content);
                projection.update(digest);
                let identity = LegacyItemAnchor {
                    version: LEGACY_ITEM_ANCHOR_VERSION,
                    index: legacy_index,
                    content_sha256: format!("{digest:x}"),
                    projection_sha256: String::new(),
                };
                legacy_index += 1;
                Some(identity)
            } else {
                None
            };
            projected_items.push((
                legacy_anchor,
                ThreadItemEntry {
                    turn_id: turn.id.clone(),
                    item,
                },
            ));
        }
        let projection_sha256 = format!("{:x}", projection.finalize());
        for (mut identity, entry) in projected_items {
            if let Some(identity) = identity.as_mut() {
                identity.projection_sha256 = projection_sha256.clone();
            }
            entries.push((entries.len(), (identity, entry)));
        }
    }
    let anchor: Option<LegacyItemCursor> = params
        .cursor
        .as_ref()
        .map(|cursor| {
            if cursor.len() > 2048 {
                return Err(invalid_request("invalid item cursor"));
            }
            serde_json::from_str(cursor).map_err(|_| invalid_request("invalid item cursor"))
        })
        .transpose()?;
    if anchor
        .as_ref()
        .is_some_and(|anchor| anchor.thread_id != thread_id)
    {
        return Err(invalid_request("item cursor belongs to another thread"));
    }
    let anchor_index = anchor
        .as_ref()
        .map(|anchor| {
            let missing = || invalid_request("invalid cursor: anchor item is no longer present");
            let Some(expected) = anchor.legacy_anchor.as_ref() else {
                // Preserve the original ID-only cursor compatibility path.
                return entries
                    .iter()
                    .position(|(_, (_, entry))| {
                        entry.turn_id == anchor.turn_id && entry.item.id() == anchor.item_id
                    })
                    .ok_or_else(missing);
            };
            if expected.version != LEGACY_ITEM_ANCHOR_VERSION {
                return Err(invalid_request("invalid item cursor version"));
            }
            let mut matches = entries.iter().filter(|(_, (identity, entry))| {
                entry.turn_id == anchor.turn_id
                    && identity.as_ref().is_some_and(|actual| {
                        // Transient events can split live reasoning that replay merges.
                        // Ordinals are usable only for the same semantic projection;
                        // after a change, accept only a unique unchanged item.
                        expected.content_sha256 == actual.content_sha256
                            && (expected.projection_sha256 != actual.projection_sha256
                                || expected.index == actual.index)
                    })
            });
            let position = matches.next().map(|(index, _)| *index);
            if matches.next().is_some() {
                return Err(invalid_request("invalid cursor: anchor item is ambiguous"));
            }
            position.ok_or_else(missing)
        })
        .transpose()?;
    let direction = params.sort_direction.unwrap_or(SortDirection::Asc);
    entries.retain(|(index, (_, entry))| {
        params
            .turn_id
            .as_ref()
            .is_none_or(|turn| turn == &entry.turn_id)
            && match (anchor.as_ref(), anchor_index, direction) {
                (Some(anchor), Some(position), SortDirection::Asc) => {
                    *index > position || (anchor.include_anchor && *index == position)
                }
                (Some(anchor), Some(position), SortDirection::Desc) => {
                    *index < position || (anchor.include_anchor && *index == position)
                }
                _ => true,
            }
    });
    if direction == SortDirection::Desc {
        entries.reverse();
    }
    let size = params
        .limit
        .map(|value| value as usize)
        .unwrap_or(THREAD_ITEMS_DEFAULT_LIMIT)
        .clamp(1, THREAD_ITEMS_MAX_LIMIT);
    let has_more = entries.len() > size;
    entries.truncate(size);
    let encode = |identity: &Option<LegacyItemAnchor>, entry: &ThreadItemEntry, include_anchor| {
        serde_json::to_string(&LegacyItemCursor {
            thread_id,
            turn_id: entry.turn_id.clone(),
            item_id: entry.item.id().to_string(),
            legacy_anchor: identity.clone(),
            include_anchor,
        })
        .map_err(|err| internal_error(format!("failed to serialize item cursor: {err}")))
    };
    let backwards_cursor = entries
        .first()
        .map(|(_, (item_index, entry))| {
            encode(item_index, entry, /*include_anchor*/ true)
        })
        .transpose()?;
    let next_cursor = if has_more {
        entries
            .last()
            .map(|(_, (item_index, entry))| {
                encode(item_index, entry, /*include_anchor*/ false)
            })
            .transpose()?
    } else {
        None
    };
    Ok(ThreadItemsListResponse {
        data: entries.into_iter().map(|(_, (_, entry))| entry).collect(),
        next_cursor,
        backwards_cursor,
    })
}

#[cfg(test)]
#[path = "thread_items_legacy_tests.rs"]
mod tests;
