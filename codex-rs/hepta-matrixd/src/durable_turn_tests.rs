use std::collections::VecDeque;
use std::sync::Mutex;

use codex_app_server_protocol::ThreadItem;
use codex_app_server_protocol::ThreadItemEntry;
use pretty_assertions::assert_eq;

use super::*;

#[derive(Default)]
struct Replies {
    threads: VecDeque<BridgeHistoryThread>,
    turns: VecDeque<ThreadTurnsListResponse>,
    items: VecDeque<ThreadItemsListResponse>,
    thread_requests: Vec<String>,
    turn_requests: Vec<ThreadTurnsListParams>,
    item_requests: Vec<ThreadItemsListParams>,
}

#[derive(Clone, Default)]
struct HistoryTransport(Arc<Mutex<Replies>>);

impl MatrixAppServerTransport for HistoryTransport {
    fn create_project(&self, _request: BridgeProjectCreate) -> BridgeFuture<'_, BridgeProject> {
        Box::pin(async { panic!("history must not create a project") })
    }

    fn list_threads(
        &self,
        _request: BridgeThreadList,
    ) -> BridgeFuture<'_, BridgePage<BridgeThread>> {
        Box::pin(async { panic!("history must not rediscover a different thread") })
    }

    fn start_thread(&self, _request: BridgeThreadStart) -> BridgeFuture<'_, BridgeThread> {
        Box::pin(async { panic!("history must not start a thread") })
    }

    fn reconcile_queue(
        &self,
        _request: BridgeQueueReconcile,
    ) -> BridgeFuture<'_, BridgeQueueReconcileResponse> {
        Box::pin(async { panic!("history must not perform another admission") })
    }

    fn read_thread(&self, thread_id: String) -> BridgeFuture<'_, BridgeHistoryThread> {
        Box::pin(async move {
            let mut replies = self.0.lock().expect("replies");
            replies.thread_requests.push(thread_id);
            Ok(replies
                .threads
                .pop_front()
                .expect("scripted thread response"))
        })
    }

    fn list_turns(
        &self,
        request: ThreadTurnsListParams,
    ) -> BridgeFuture<'_, ThreadTurnsListResponse> {
        Box::pin(async move {
            let mut replies = self.0.lock().expect("replies");
            replies.turn_requests.push(request);
            Ok(replies.turns.pop_front().expect("scripted turn page"))
        })
    }

    fn list_items(
        &self,
        request: ThreadItemsListParams,
    ) -> BridgeFuture<'_, ThreadItemsListResponse> {
        Box::pin(async move {
            let mut replies = self.0.lock().expect("replies");
            replies.item_requests.push(request);
            Ok(replies.items.pop_front().expect("scripted item page"))
        })
    }
}

fn config() -> MatrixBridgeConfig {
    MatrixBridgeConfig {
        agent_id: AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").expect("agent"),
        workspace_root: AbsolutePathBuf::from_absolute_path(
            std::env::temp_dir().join("matrix-canonical-tests"),
        )
        .expect("absolute workspace"),
        page_size: 2,
    }
}

fn binding() -> RoomThreadBinding {
    RoomThreadBinding {
        project_id: "concrete-project".to_string(),
        thread_id: "canonical-thread".to_string(),
        recovered: true,
    }
}

fn history_thread() -> BridgeHistoryThread {
    BridgeHistoryThread {
        thread: BridgeThread {
            id: binding().thread_id,
            project_id: Some(binding().project_id),
            cwd: config().workspace_root,
            ephemeral: false,
            thread_source: Some(BRIDGE_THREAD_SOURCE.to_string()),
        },
        history_mode: ThreadHistoryMode::Paginated,
    }
}

fn shell() -> Turn {
    Turn {
        id: "persisted-turn".to_string(),
        items: vec![],
        items_view: TurnItemsView::NotLoaded,
        status: TurnStatus::Completed,
        error: None,
        started_at: Some(1),
        completed_at: Some(2),
        duration_ms: Some(1_000),
    }
}

fn item(id: &str, text: &str) -> ThreadItemEntry {
    ThreadItemEntry {
        turn_id: shell().id,
        item: ThreadItem::AgentMessage {
            id: id.to_string(),
            text: text.to_string(),
            phase: None,
            memory_citation: None,
            delivery: None,
        },
    }
}

fn turn_page(data: Vec<Turn>, next: Option<&str>) -> ThreadTurnsListResponse {
    ThreadTurnsListResponse {
        data,
        next_cursor: next.map(str::to_string),
        backwards_cursor: None,
    }
}

fn item_page(data: Vec<ThreadItemEntry>, next: Option<&str>) -> ThreadItemsListResponse {
    ThreadItemsListResponse {
        data,
        next_cursor: next.map(str::to_string),
        backwards_cursor: None,
    }
}

fn scripted(replies: Replies) -> (MatrixAppServerBridge<HistoryTransport>, HistoryTransport) {
    let transport = HistoryTransport(Arc::new(Mutex::new(replies)));
    (
        MatrixAppServerBridge::new(config(), transport.clone()).expect("bridge"),
        transport,
    )
}

fn stable_replies() -> Replies {
    Replies {
        threads: VecDeque::from([history_thread(), history_thread()]),
        turns: VecDeque::from([
            turn_page(vec![shell()], None),
            turn_page(vec![shell()], None),
        ]),
        items: VecDeque::from([
            item_page(vec![item("canonical-message", "answer")], None),
            item_page(vec![item("canonical-message", "answer")], None),
        ]),
        ..Replies::default()
    }
}

#[tokio::test]
async fn paginated_history_preserves_canonical_ids_time_and_opaque_cursors() -> anyhow::Result<()> {
    let mut replies = stable_replies();
    let mut newer = shell();
    newer.id = "newer-unrelated-turn".to_string();
    replies.turns = VecDeque::from([
        turn_page(vec![newer.clone()], Some("turn opaque / token")),
        turn_page(vec![shell()], None),
        turn_page(vec![newer], Some("turn opaque / token")),
        turn_page(vec![shell()], None),
    ]);
    replies.items = VecDeque::from([
        item_page(
            vec![item("canonical-first", "first")],
            Some("items opaque + token"),
        ),
        item_page(vec![item("canonical-last", "last")], None),
        item_page(
            vec![item("canonical-first", "first")],
            Some("items opaque + token"),
        ),
        item_page(vec![item("canonical-last", "last")], None),
    ]);
    let (bridge, transport) = scripted(replies);
    let actual = bridge
        .read_persisted_turn(&binding(), "persisted-turn")
        .await?
        .expect("completed turn");
    let mut expected = shell();
    expected.items_view = TurnItemsView::Full;
    expected.items = vec![
        item("canonical-first", "first").item,
        item("canonical-last", "last").item,
    ];
    assert_eq!(actual, expected);
    let replies = transport.0.lock().expect("replies");
    assert_eq!(
        replies.thread_requests,
        vec!["canonical-thread", "canonical-thread"]
    );
    assert_eq!(
        replies
            .turn_requests
            .iter()
            .map(|request| request.cursor.as_deref())
            .collect::<Vec<_>>(),
        vec![
            None,
            Some("turn opaque / token"),
            None,
            Some("turn opaque / token")
        ]
    );
    assert_eq!(
        replies
            .item_requests
            .iter()
            .map(|request| request.cursor.as_deref())
            .collect::<Vec<_>>(),
        vec![
            None,
            Some("items opaque + token"),
            None,
            Some("items opaque + token")
        ]
    );
    assert!(
        replies
            .turn_requests
            .iter()
            .all(|request| request.thread_id == "canonical-thread"
                && request.items_view == Some(TurnItemsView::NotLoaded)
                && request.limit == Some(2)
                && request.sort_direction == Some(SortDirection::Desc))
    );
    assert!(
        replies
            .item_requests
            .iter()
            .all(|request| request.thread_id == "canonical-thread"
                && request.turn_id.as_deref() == Some("persisted-turn")
                && request.limit == Some(2)
                && request.sort_direction == Some(SortDirection::Asc))
    );
    Ok(())
}

#[tokio::test]
async fn legacy_or_nonterminal_history_never_supplies_canonical_completion() -> anyhow::Result<()> {
    for mode in 0..3 {
        let mut replies = stable_replies();
        match mode {
            0 => replies.threads[0].history_mode = ThreadHistoryMode::Legacy,
            1 => replies.turns[0].data[0].status = TurnStatus::InProgress,
            2 => {
                replies.turns[0].data[0].status = TurnStatus::Interrupted;
                replies.turns[0].data[0].completed_at = None;
            }
            _ => unreachable!(),
        }
        let (bridge, transport) = scripted(replies);
        assert_eq!(
            bridge
                .read_persisted_turn(&binding(), "persisted-turn")
                .await?,
            None
        );
        assert!(
            transport
                .0
                .lock()
                .expect("replies")
                .item_requests
                .is_empty()
        );
    }
    Ok(())
}

#[tokio::test]
async fn history_thread_identity_is_checked_before_and_after_pagination() -> anyhow::Result<()> {
    for mutation in 0..6 {
        let mut replies = stable_replies();
        let index = usize::from(mutation == 5);
        let thread = &mut replies.threads[index].thread;
        match mutation {
            0 => thread.id = "different-thread".to_string(),
            1 | 5 => thread.project_id = Some("different-project".to_string()),
            2 => {
                thread.cwd = AbsolutePathBuf::from_absolute_path(
                    std::env::temp_dir().join("wrong-matrix-workspace"),
                )?
            }
            3 => thread.ephemeral = true,
            4 => thread.thread_source = Some("different-feature".to_string()),
            _ => unreachable!(),
        }
        let (bridge, _) = scripted(replies);
        assert!(matches!(
            bridge
                .read_persisted_turn(&binding(), "persisted-turn")
                .await,
            Err(MatrixBridgeError::Protocol(_))
        ));
    }
    Ok(())
}

#[tokio::test]
async fn changed_items_or_terminal_shell_leave_multi_rpc_read_unresolved() -> anyhow::Result<()> {
    for change_items in [true, false] {
        let mut replies = stable_replies();
        if change_items {
            replies.items[1] = item_page(
                vec![item("canonical-message", "changed while reading")],
                None,
            );
        } else {
            replies.turns[1].data[0].completed_at = Some(3);
        }
        let (bridge, _) = scripted(replies);
        assert!(matches!(
            bridge
                .read_persisted_turn(&binding(), "persisted-turn")
                .await,
            Err(MatrixBridgeError::IncompleteHistory(_))
        ));
    }
    Ok(())
}

#[tokio::test]
async fn duplicate_wrong_turn_and_incomplete_item_pages_are_rejected() -> anyhow::Result<()> {
    for mutation in 0..5 {
        let mut replies = stable_replies();
        match mutation {
            0 => replies.items[0]
                .data
                .push(item("canonical-message", "duplicate id")),
            1 => replies.items[0].data[0].turn_id = "other-turn".to_string(),
            2 => {
                replies.items[0].next_cursor = Some("repeat".to_string());
                replies.items[1] = item_page(vec![], Some("repeat"));
            }
            3 => {
                replies.items[0].data = vec![
                    item("one", "one"),
                    item("two", "two"),
                    item("three", "three"),
                ]
            }
            4 => replies.items[0].next_cursor = Some(String::new()),
            _ => unreachable!(),
        }
        let (bridge, _) = scripted(replies);
        assert!(matches!(
            bridge
                .read_persisted_turn(&binding(), "persisted-turn")
                .await,
            Err(MatrixBridgeError::IncompleteHistory(_) | MatrixBridgeError::Protocol(_))
        ));
    }
    Ok(())
}

#[tokio::test]
async fn missing_turn_and_page_bound_never_authorize_resubmission() -> anyhow::Result<()> {
    let mut missing = stable_replies();
    missing.turns = VecDeque::from([turn_page(vec![], None)]);
    let (bridge, transport) = scripted(missing);
    assert_eq!(
        bridge
            .read_persisted_turn(&binding(), "persisted-turn")
            .await?,
        None
    );
    assert!(
        transport
            .0
            .lock()
            .expect("replies")
            .item_requests
            .is_empty()
    );

    for item_bound in [false, true] {
        let mut replies = stable_replies();
        if item_bound {
            replies.items = (0..MAX_RECONCILIATION_PAGES)
                .map(|index| item_page(vec![], Some(&format!("items-{index}"))))
                .collect();
        } else {
            replies.turns = (0..MAX_RECONCILIATION_PAGES)
                .map(|index| turn_page(vec![], Some(&format!("turns-{index}"))))
                .collect();
        }
        let (bridge, transport) = scripted(replies);
        assert!(matches!(
            bridge
                .read_persisted_turn(&binding(), "persisted-turn")
                .await,
            Err(MatrixBridgeError::IncompleteHistory(_))
        ));
        let replies = transport.0.lock().expect("replies");
        assert_eq!(
            if item_bound {
                replies.item_requests.len()
            } else {
                replies.turn_requests.len()
            },
            MAX_RECONCILIATION_PAGES
        );
    }
    Ok(())
}

#[tokio::test]
async fn repeated_or_duplicate_turn_pages_do_not_prove_absence() -> anyhow::Result<()> {
    for duplicate_turn in [true, false] {
        let mut replies = stable_replies();
        let mut unrelated = shell();
        unrelated.id = "unrelated-turn".to_string();
        replies.turns = if duplicate_turn {
            VecDeque::from([
                turn_page(vec![unrelated.clone()], Some("next")),
                turn_page(vec![unrelated], None),
            ])
        } else {
            VecDeque::from([
                turn_page(vec![], Some("repeat")),
                turn_page(vec![], Some("repeat")),
            ])
        };
        let (bridge, _) = scripted(replies);
        assert!(matches!(
            bridge
                .read_persisted_turn(&binding(), "persisted-turn")
                .await,
            Err(MatrixBridgeError::IncompleteHistory(_))
        ));
    }
    Ok(())
}

#[path = "durable_turn_window_tests.rs"]
mod window_tests;
