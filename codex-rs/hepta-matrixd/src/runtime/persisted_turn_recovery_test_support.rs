//! A normal paginated transport fixture; completion still comes from the real
//! MatrixAppServerBridge history reader and the durable runtime projection.

use codex_app_server_protocol::SortDirection;
use codex_app_server_protocol::ThreadHistoryMode;
use codex_app_server_protocol::ThreadItemEntry;
use codex_app_server_protocol::ThreadItemsListParams;
use codex_app_server_protocol::ThreadItemsListResponse;
use codex_app_server_protocol::ThreadTurnsListParams;
use codex_app_server_protocol::ThreadTurnsListResponse;
use codex_utils_absolute_path::AbsolutePathBuf;
use pretty_assertions::assert_eq;

use super::*;
use crate::BridgeFuture;
use crate::BridgeHistoryThread;
use crate::BridgePage;
use crate::BridgeProject;
use crate::BridgeProjectCreate;
use crate::BridgeQueueReconcile;
use crate::BridgeQueueReconcileResponse;
use crate::BridgeThread;
use crate::BridgeThreadList;
use crate::BridgeThreadStart;
use crate::MatrixAppServerBridge;
use crate::MatrixAppServerTransport;
use crate::MatrixBridgeConfig;

#[derive(Clone)]
struct HistoryTransport {
    turns: Arc<Vec<Turn>>,
    summary_shell: bool,
    repeat_cursor: bool,
    workspace_root: AbsolutePathBuf,
    requests: Arc<StdMutex<Vec<(String, Option<String>)>>>,
}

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
            assert_eq!(thread_id, "thread-matrix-room");
            Ok(BridgeHistoryThread {
                thread: BridgeThread {
                    id: thread_id,
                    project_id: Some("app-server-project-runtime-room".to_string()),
                    cwd: self.workspace_root.clone(),
                    ephemeral: false,
                    thread_source: Some(crate::BRIDGE_THREAD_SOURCE.to_string()),
                },
                history_mode: ThreadHistoryMode::Paginated,
            })
        })
    }

    fn list_turns(
        &self,
        request: ThreadTurnsListParams,
    ) -> BridgeFuture<'_, ThreadTurnsListResponse> {
        Box::pin(async move {
            assert_eq!(request.thread_id, "thread-matrix-room");
            assert_eq!(request.limit, Some(2));
            assert_eq!(request.items_view, Some(TurnItemsView::NotLoaded));
            assert_eq!(request.sort_direction, Some(SortDirection::Desc));
            let offset = match request.cursor.as_deref() {
                None => 0,
                Some(cursor) => cursor
                    .strip_prefix("history:")
                    .and_then(|value| value.parse::<usize>().ok())
                    .ok_or_else(|| {
                        MatrixBridgeError::Protocol("invalid fixture cursor".to_string())
                    })?,
            };
            self.requests
                .lock()
                .unwrap_or_else(std::sync::PoisonError::into_inner)
                .push((request.thread_id, request.cursor));
            let data = self
                .turns
                .iter()
                .skip(offset)
                .take(/*n*/ 2)
                .cloned()
                .map(|mut turn| {
                    turn.items.clear();
                    turn.items_view = if self.summary_shell {
                        TurnItemsView::Summary
                    } else {
                        TurnItemsView::NotLoaded
                    };
                    turn
                })
                .collect::<Vec<_>>();
            let next = offset + data.len();
            Ok(ThreadTurnsListResponse {
                data,
                next_cursor: if self.repeat_cursor {
                    Some("history:0".to_string())
                } else {
                    (next < self.turns.len()).then(|| format!("history:{next}"))
                },
                backwards_cursor: None,
            })
        })
    }

    fn list_items(
        &self,
        request: ThreadItemsListParams,
    ) -> BridgeFuture<'_, ThreadItemsListResponse> {
        Box::pin(async move {
            assert_eq!(request.thread_id, "thread-matrix-room");
            assert_eq!(request.limit, Some(2));
            assert_eq!(request.sort_direction, Some(SortDirection::Asc));
            assert_eq!(request.cursor, None);
            let turn_id = request
                .turn_id
                .ok_or_else(|| MatrixBridgeError::Protocol("missing fixture turn".to_string()))?;
            let turn = self
                .turns
                .iter()
                .find(|turn| turn.id == turn_id)
                .ok_or_else(|| MatrixBridgeError::Protocol("unknown fixture turn".to_string()))?;
            assert_eq!(turn.items.len(), 2);
            Ok(ThreadItemsListResponse {
                data: turn
                    .items
                    .iter()
                    .cloned()
                    .map(|item| ThreadItemEntry {
                        turn_id: turn_id.clone(),
                        item,
                    })
                    .collect(),
                next_cursor: None,
                backwards_cursor: None,
            })
        })
    }
}

#[derive(Clone)]
pub(super) struct HistoryBridge {
    inner: FakeRuntimeBridge,
    history: Arc<MatrixAppServerBridge<HistoryTransport>>,
    requests: Arc<StdMutex<Vec<(String, Option<String>)>>>,
    admission_modes: Arc<StdMutex<Vec<MatrixAdmissionMode>>>,
    lose_core_after_first: bool,
}

impl HistoryBridge {
    pub(super) fn new(
        inner: FakeRuntimeBridge,
        turns: Vec<Turn>,
        workspace_root: AbsolutePathBuf,
    ) -> Result<Self, MatrixBridgeError> {
        let requests = Arc::new(StdMutex::new(Vec::new()));
        let transport = HistoryTransport {
            turns: Arc::new(turns),
            summary_shell: false,
            repeat_cursor: false,
            workspace_root: workspace_root.clone(),
            requests: requests.clone(),
        };
        let history = MatrixAppServerBridge::new(
            MatrixBridgeConfig {
                agent_id: agent_id(),
                workspace_root,
                page_size: 2,
            },
            transport,
        )?;
        Ok(Self {
            inner,
            history: Arc::new(history),
            requests,
            admission_modes: Arc::new(StdMutex::new(Vec::new())),
            lose_core_after_first: false,
        })
    }

    pub(super) fn requests(&self) -> Vec<(String, Option<String>)> {
        self.requests
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .clone()
    }
}

impl MatrixRuntimeBridge for HistoryBridge {
    fn read_persisted_turn_window_with_budget<'a>(
        &'a self,
        binding: &'a RoomThreadBinding,
        turn_id: &'a str,
        cursor: Option<&'a str>,
        remaining_pages: &'a mut usize,
    ) -> MatrixRuntimeFuture<'a, MatrixPersistedTurnWindow> {
        Box::pin(async move {
            self.history
                .read_persisted_turn_window_with_budget(binding, turn_id, cursor, remaining_pages)
                .await
        })
    }

    fn ensure_room_thread<'a>(
        &'a self,
        room: &'a MatrixRoomId,
        expected: Option<&'a str>,
    ) -> MatrixRuntimeFuture<'a, RoomThreadBinding> {
        self.inner.ensure_room_thread(room, expected)
    }

    fn submit_matrix_event_on_binding<'a>(
        &'a self,
        room: &'a MatrixRoomId,
        event: &'a MatrixEventId,
        input: Vec<UserInput>,
        binding: &'a RoomThreadBinding,
        mode: MatrixAdmissionMode,
    ) -> MatrixRuntimeFuture<'a, MatrixSubmission> {
        Box::pin(async move {
            let first = {
                let mut modes = self
                    .admission_modes
                    .lock()
                    .unwrap_or_else(std::sync::PoisonError::into_inner);
                modes.push(mode);
                modes.len() == 1
            };
            let submission = self
                .inner
                .submit_matrix_event_on_binding(room, event, input, binding, mode)
                .await?;
            if first && self.lose_core_after_first {
                self.inner
                    .lose_core_record(&submission.client_user_message_id);
            }
            Ok(submission)
        })
    }

    fn read_persisted_turn<'a>(
        &'a self,
        binding: &'a RoomThreadBinding,
        turn_id: &'a str,
    ) -> MatrixRuntimeFuture<'a, Option<Turn>> {
        Box::pin(async move { self.history.read_persisted_turn(binding, turn_id).await })
    }

    fn read_persisted_turn_window<'a>(
        &'a self,
        binding: &'a RoomThreadBinding,
        turn_id: &'a str,
        cursor: Option<&'a str>,
    ) -> MatrixRuntimeFuture<'a, MatrixPersistedTurnWindow> {
        Box::pin(async move {
            self.history
                .read_persisted_turn_window(binding, turn_id, cursor)
                .await
        })
    }
}

#[path = "persisted_turn_original_contract_tests.rs"]
mod original_contract_tests;
