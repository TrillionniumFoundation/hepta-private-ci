//! Read-only observation and admission RPCs on the existing Agentd session.

use std::time::Duration;

use codex_app_server_protocol::ClientRequest;
use codex_app_server_protocol::ProjectCreateParams;
use codex_app_server_protocol::ProjectCreateResponse;
use codex_app_server_protocol::ProjectRoot;
use codex_app_server_protocol::SortDirection;
use codex_app_server_protocol::ThreadHistoryMode;
use codex_app_server_protocol::ThreadListCwdFilter;
use codex_app_server_protocol::ThreadListParams;
use codex_app_server_protocol::ThreadListResponse;
use codex_app_server_protocol::ThreadQueueReconcileResponse;
use codex_app_server_protocol::ThreadSortKey;
use codex_app_server_protocol::ThreadSource;
use codex_app_server_protocol::ThreadStartParams;
use codex_app_server_protocol::ThreadStartResponse;
use codex_app_server_protocol::ThreadTurnsListParams;
use codex_app_server_protocol::ThreadTurnsListResponse;
use codex_app_server_protocol::Turn;
use codex_app_server_protocol::TurnItemsView;

use super::*;

impl MatrixAppServerTransport for RemoteMatrixAppServerTransport {
    fn list_persisted_turns<'a>(
        &'a self,
        thread_id: &'a str,
        cursor: Option<&'a str>,
    ) -> BridgeFuture<'a, BridgePage<Turn>> {
        Box::pin(async move {
            let response: ThreadTurnsListResponse = tokio::time::timeout(
                Duration::from_secs(5),
                self.request(ClientRequest::ThreadTurnsList {
                    request_id: self.request_id(),
                    params: ThreadTurnsListParams {
                        thread_id: thread_id.to_string(),
                        cursor: cursor.map(str::to_owned),
                        limit: Some(PERSISTED_TURN_PAGE_SIZE),
                        sort_direction: Some(SortDirection::Desc),
                        items_view: Some(TurnItemsView::Full),
                    },
                }),
            )
            .await
            .map_err(|_| {
                MatrixBridgeError::AppServer(
                    "persisted Matrix turn observation timed out".to_string(),
                )
            })??;
            Ok(BridgePage {
                data: response.data,
                next_cursor: response.next_cursor,
            })
        })
    }

    fn create_project(&self, request: BridgeProjectCreate) -> BridgeFuture<'_, BridgeProject> {
        Box::pin(async move {
            let response: ProjectCreateResponse = self
                .request(ClientRequest::ProjectCreate {
                    request_id: self.request_id(),
                    params: ProjectCreateParams {
                        name: request.name,
                        roots: request
                            .roots
                            .into_iter()
                            .map(|path| ProjectRoot { path })
                            .collect(),
                        metadata: Some(request.metadata),
                        idempotency_key: request.idempotency_key,
                    },
                })
                .await?;
            Ok(BridgeProject {
                id: response.project.id,
                roots: response
                    .project
                    .roots
                    .into_iter()
                    .map(|root| root.path)
                    .collect(),
                metadata: response.project.metadata,
            })
        })
    }

    fn list_threads(
        &self,
        request: BridgeThreadList,
    ) -> BridgeFuture<'_, BridgePage<BridgeThread>> {
        Box::pin(async move {
            let response: ThreadListResponse = self
                .request(ClientRequest::ThreadList {
                    request_id: self.request_id(),
                    params: ThreadListParams {
                        cursor: request.cursor,
                        limit: Some(request.limit),
                        sort_key: Some(ThreadSortKey::CreatedAt),
                        sort_direction: Some(SortDirection::Asc),
                        model_providers: None,
                        source_kinds: None,
                        archived: Some(false),
                        section_id: None,
                        project_id: Some(Some(request.project_id)),
                        cwd: Some(ThreadListCwdFilter::One(
                            request.cwd.as_path().to_string_lossy().into_owned(),
                        )),
                        use_state_db_only: false,
                        search_term: None,
                        parent_thread_id: None,
                        ancestor_thread_id: None,
                    },
                })
                .await?;
            Ok(BridgePage {
                data: response.data.into_iter().map(bridge_thread).collect(),
                next_cursor: response.next_cursor,
            })
        })
    }

    fn start_thread(&self, request: BridgeThreadStart) -> BridgeFuture<'_, BridgeThread> {
        Box::pin(async move {
            let cwd = request.cwd.as_path().to_string_lossy().into_owned();
            let response: ThreadStartResponse = self
                .request(ClientRequest::ThreadStart {
                    request_id: self.request_id(),
                    params: ThreadStartParams {
                        cwd: Some(cwd),
                        runtime_workspace_roots: Some(vec![request.cwd]),
                        ephemeral: Some(false),
                        history_mode: Some(ThreadHistoryMode::Paginated),
                        thread_source: Some(ThreadSource::Feature(
                            BRIDGE_THREAD_SOURCE.to_string(),
                        )),
                        project_id: Some(request.project_id),
                        ..Default::default()
                    },
                })
                .await?;
            Ok(bridge_thread(response.thread))
        })
    }

    fn reconcile_queue(
        &self,
        request: BridgeQueueReconcile,
    ) -> BridgeFuture<'_, BridgeQueueReconcileResponse> {
        Box::pin(async move {
            let response: ThreadQueueReconcileResponse = self
                .request(ClientRequest::ThreadQueueReconcile {
                    request_id: self.request_id(),
                    params: bridge_queue_reconcile_params(request),
                })
                .await?;
            bridge_queue_reconcile_response(response)
        })
    }
}
