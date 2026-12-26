//! Delay real store completions without replacing the persisted history or Core state.
use codex_protocol::ThreadId;
use codex_protocol::protocol::EventMsg;
use codex_protocol::protocol::ThreadHistoryMode;
use codex_protocol::protocol::TurnAbortReason;
use codex_protocol::protocol::TurnRecoveryCandidateState;
use codex_rollout::RolloutItem;
use codex_thread_store::AppendThreadItemsParams;
use codex_thread_store::ArchiveThreadParams;
use codex_thread_store::ArchiveThreadsParams;
use codex_thread_store::CreateProjectParams;
use codex_thread_store::CreateThreadParams;
use codex_thread_store::CreateThreadSectionParams;
use codex_thread_store::CreatedProject;
use codex_thread_store::DeleteThreadParams;
use codex_thread_store::DeleteThreadSectionParams;
use codex_thread_store::DeleteThreadsParams;
use codex_thread_store::DeletedProject;
use codex_thread_store::ItemPage;
use codex_thread_store::ListItemsParams;
use codex_thread_store::ListProjectsParams;
use codex_thread_store::ListThreadSectionsParams;
use codex_thread_store::ListThreadsParams;
use codex_thread_store::ListTurnsParams;
use codex_thread_store::LoadThreadHistoryParams;
use codex_thread_store::MoveProjectParams;
use codex_thread_store::MoveThreadToSectionParams;
use codex_thread_store::PersistContext;
use codex_thread_store::PrepareForkParams;
use codex_thread_store::PreparedFork;
use codex_thread_store::ProjectMoveOutcome;
use codex_thread_store::ReadThreadByRolloutPathParams;
use codex_thread_store::ReadThreadParams;
use codex_thread_store::RenameThreadSectionParams;
use codex_thread_store::ResumeThreadParams;
use codex_thread_store::RevertThreadParams;
use codex_thread_store::SearchThreadOccurrencesParams;
use codex_thread_store::SearchThreadsParams;
use codex_thread_store::StoredModelContext;
use codex_thread_store::StoredProject;
use codex_thread_store::StoredProjectsPage;
use codex_thread_store::StoredThread;
use codex_thread_store::StoredThreadHistory;
use codex_thread_store::StoredThreadSection;
use codex_thread_store::StoredThreadSectionsPage;
use codex_thread_store::ThreadMetadataPatch;
use codex_thread_store::ThreadOccurrenceSearchPage;
use codex_thread_store::ThreadPage;
use codex_thread_store::ThreadSearchPage;
use codex_thread_store::ThreadStore;
use codex_thread_store::ThreadStoreFuture;
use codex_thread_store::TurnPage;
use codex_thread_store::UpdateProjectParams;
use codex_thread_store::UpdateThreadMetadataParams;
use codex_thread_store::UpdatedProject;
use std::any::Any;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use tokio::sync::Notify;
use tokio::sync::Semaphore;

pub(super) struct BlockingThreadStore {
    inner: Arc<dyn ThreadStore>,
    target: Mutex<Option<ThreadId>>,
    terminal_seen: AtomicBool,
    interrupted_confirmed: AtomicBool,
    flush_started: Notify,
    flush_release: Semaphore,
    pause_history: AtomicBool,
    history_started: Notify,
    history_release: Semaphore,
}

impl BlockingThreadStore {
    pub(super) fn new(inner: Arc<dyn ThreadStore>) -> Self {
        Self {
            inner,
            target: Mutex::new(None),
            terminal_seen: AtomicBool::new(false),
            interrupted_confirmed: AtomicBool::new(false),
            flush_started: Notify::new(),
            flush_release: Semaphore::new(0),
            pause_history: AtomicBool::new(false),
            history_started: Notify::new(),
            history_release: Semaphore::new(0),
        }
    }

    pub(super) fn arm(&self, thread_id: ThreadId, pause_history: bool) {
        *self.target.lock().expect("test target mutex") = Some(thread_id);
        self.pause_history.store(pause_history, Ordering::SeqCst);
    }

    fn targets(&self, thread_id: &ThreadId) -> bool {
        self.target.lock().expect("test target mutex").as_ref() == Some(thread_id)
    }

    pub(super) async fn wait_for_terminal_flush(&self) {
        self.flush_started.notified().await;
    }

    pub(super) fn release_terminal_flush(&self) {
        self.flush_release.close();
    }

    pub(super) async fn wait_for_history_snapshot(&self) {
        self.history_started.notified().await;
    }

    pub(super) fn release_history_snapshot(&self) {
        self.history_release.close();
    }
}

pub(super) struct ReleaseStoreGates(pub(super) Arc<BlockingThreadStore>);

impl Drop for ReleaseStoreGates {
    fn drop(&mut self) {
        self.0.release_terminal_flush();
        self.0.release_history_snapshot();
    }
}

impl ThreadStore for BlockingThreadStore {
    fn as_any(&self) -> &dyn Any {
        self.inner.as_any()
    }

    fn default_history_mode(&self) -> ThreadHistoryMode {
        self.inner.default_history_mode()
    }

    fn create_thread(&self, params: CreateThreadParams) -> ThreadStoreFuture<'_, ()> {
        self.inner.create_thread(params)
    }

    fn stage_pending_thread_metadata(
        &self,
        thread_id: ThreadId,
        patch: ThreadMetadataPatch,
    ) -> ThreadStoreFuture<'_, ()> {
        self.inner.stage_pending_thread_metadata(thread_id, patch)
    }

    fn remove_pending_thread_metadata(&self, thread_id: ThreadId) -> ThreadStoreFuture<'_, ()> {
        self.inner.remove_pending_thread_metadata(thread_id)
    }

    fn resume_thread(&self, params: ResumeThreadParams) -> ThreadStoreFuture<'_, ()> {
        self.inner.resume_thread(params)
    }

    fn is_thread_hard_delete_fenced(&self, thread_id: ThreadId) -> ThreadStoreFuture<'_, bool> {
        self.inner.is_thread_hard_delete_fenced(thread_id)
    }

    fn supports_durable_hard_delete_fencing(&self) -> bool {
        self.inner.supports_durable_hard_delete_fencing()
    }

    fn append_items(&self, params: AppendThreadItemsParams) -> ThreadStoreFuture<'_, ()> {
        Box::pin(async move {
            let target = self.targets(&params.thread_id);
            let interrupted = target
                && params.items.iter().any(|item| {
                    matches!(item, RolloutItem::EventMsg(EventMsg::TurnAborted(event))
                    if matches!(&event.reason, TurnAbortReason::Interrupted))
                });
            let confirmed = target
                && params.items.iter().any(|item| {
                    matches!(item, RolloutItem::EventMsg(EventMsg::TurnRecoveryCandidate(event))
                    if matches!(&event.state, TurnRecoveryCandidateState::InterruptedConfirmed))
                });
            self.inner.append_items(params).await?;
            if interrupted {
                self.terminal_seen.store(true, Ordering::SeqCst);
            }
            if confirmed {
                self.interrupted_confirmed.store(true, Ordering::SeqCst);
            }
            Ok(())
        })
    }

    fn persist_thread(
        &self,
        thread_id: ThreadId,
        context: PersistContext,
    ) -> ThreadStoreFuture<'_, ()> {
        self.inner.persist_thread(thread_id, context)
    }

    fn flush_thread(&self, thread_id: ThreadId) -> ThreadStoreFuture<'_, ()> {
        Box::pin(async move {
            if self.targets(&thread_id)
                && self.terminal_seen.load(Ordering::SeqCst)
                && !self.flush_release.is_closed()
            {
                self.flush_started.notify_one();
                // Close, rather than a single permit, releases every real flusher.
                drop(self.flush_release.acquire().await);
            }
            self.inner.flush_thread(thread_id).await
        })
    }

    fn shutdown_thread(&self, thread_id: ThreadId) -> ThreadStoreFuture<'_, ()> {
        self.inner.shutdown_thread(thread_id)
    }

    fn discard_thread(&self, thread_id: ThreadId) -> ThreadStoreFuture<'_, ()> {
        self.inner.discard_thread(thread_id)
    }

    fn load_history(
        &self,
        params: LoadThreadHistoryParams,
    ) -> ThreadStoreFuture<'_, StoredThreadHistory> {
        Box::pin(async move {
            let hold = self.targets(&params.thread_id)
                && self.interrupted_confirmed.load(Ordering::SeqCst)
                && self.pause_history.swap(false, Ordering::SeqCst);
            let history = self.inner.load_history(params).await?;
            if hold {
                // This is the actual read result captured before another real turn.
                self.history_started.notify_one();
                drop(self.history_release.acquire().await);
            }
            Ok(history)
        })
    }

    fn load_latest_model_context(
        &self,
        params: LoadThreadHistoryParams,
    ) -> ThreadStoreFuture<'_, StoredModelContext> {
        self.inner.load_latest_model_context(params)
    }

    fn prepare_fork(&self, params: PrepareForkParams) -> ThreadStoreFuture<'_, PreparedFork> {
        self.inner.prepare_fork(params)
    }

    fn revert_thread(&self, params: RevertThreadParams) -> ThreadStoreFuture<'_, ()> {
        self.inner.revert_thread(params)
    }

    fn read_thread(&self, params: ReadThreadParams) -> ThreadStoreFuture<'_, StoredThread> {
        self.inner.read_thread(params)
    }

    fn read_thread_by_rollout_path(
        &self,
        params: ReadThreadByRolloutPathParams,
    ) -> ThreadStoreFuture<'_, StoredThread> {
        self.inner.read_thread_by_rollout_path(params)
    }

    fn list_threads(&self, params: ListThreadsParams) -> ThreadStoreFuture<'_, ThreadPage> {
        self.inner.list_threads(params)
    }

    fn supports_thread_sections(&self) -> bool {
        self.inner.supports_thread_sections()
    }

    fn list_thread_sections(
        &self,
        params: ListThreadSectionsParams,
    ) -> ThreadStoreFuture<'_, StoredThreadSectionsPage> {
        self.inner.list_thread_sections(params)
    }

    fn create_thread_section(
        &self,
        params: CreateThreadSectionParams,
    ) -> ThreadStoreFuture<'_, StoredThreadSection> {
        self.inner.create_thread_section(params)
    }

    fn rename_thread_section(
        &self,
        params: RenameThreadSectionParams,
    ) -> ThreadStoreFuture<'_, Option<StoredThreadSection>> {
        self.inner.rename_thread_section(params)
    }

    fn delete_thread_section(
        &self,
        params: DeleteThreadSectionParams,
    ) -> ThreadStoreFuture<'_, bool> {
        self.inner.delete_thread_section(params)
    }

    fn supports_projects(&self) -> bool {
        self.inner.supports_projects()
    }

    fn list_projects(
        &self,
        params: ListProjectsParams,
    ) -> ThreadStoreFuture<'_, StoredProjectsPage> {
        self.inner.list_projects(params)
    }

    fn read_project(&self, project_id: String) -> ThreadStoreFuture<'_, Option<StoredProject>> {
        self.inner.read_project(project_id)
    }

    fn create_project(&self, params: CreateProjectParams) -> ThreadStoreFuture<'_, CreatedProject> {
        self.inner.create_project(params)
    }

    fn update_project(
        &self,
        params: UpdateProjectParams,
    ) -> ThreadStoreFuture<'_, Option<UpdatedProject>> {
        self.inner.update_project(params)
    }

    fn move_project(
        &self,
        params: MoveProjectParams,
    ) -> ThreadStoreFuture<'_, Option<ProjectMoveOutcome>> {
        self.inner.move_project(params)
    }

    fn delete_project(&self, project_id: String) -> ThreadStoreFuture<'_, Option<DeletedProject>> {
        self.inner.delete_project(project_id)
    }

    fn supports_paginated_history_lists(&self) -> bool {
        self.inner.supports_paginated_history_lists()
    }

    fn search_threads(
        &self,
        params: SearchThreadsParams,
    ) -> ThreadStoreFuture<'_, ThreadSearchPage> {
        self.inner.search_threads(params)
    }

    fn search_thread_occurrences(
        &self,
        params: SearchThreadOccurrencesParams,
    ) -> ThreadStoreFuture<'_, ThreadOccurrenceSearchPage> {
        self.inner.search_thread_occurrences(params)
    }

    fn list_turns(&self, params: ListTurnsParams) -> ThreadStoreFuture<'_, TurnPage> {
        self.inner.list_turns(params)
    }

    fn list_items(&self, params: ListItemsParams) -> ThreadStoreFuture<'_, ItemPage> {
        self.inner.list_items(params)
    }

    fn update_thread_metadata(
        &self,
        params: UpdateThreadMetadataParams,
    ) -> ThreadStoreFuture<'_, Option<StoredThread>> {
        self.inner.update_thread_metadata(params)
    }

    fn move_thread_to_section(
        &self,
        params: MoveThreadToSectionParams,
    ) -> ThreadStoreFuture<'_, ()> {
        self.inner.move_thread_to_section(params)
    }

    fn archive_thread(&self, params: ArchiveThreadParams) -> ThreadStoreFuture<'_, ()> {
        self.inner.archive_thread(params)
    }

    fn archive_threads(
        &self,
        params: ArchiveThreadsParams,
    ) -> ThreadStoreFuture<'_, Vec<ThreadId>> {
        self.inner.archive_threads(params)
    }

    fn unarchive_thread(&self, params: ArchiveThreadParams) -> ThreadStoreFuture<'_, StoredThread> {
        self.inner.unarchive_thread(params)
    }

    fn delete_thread(&self, params: DeleteThreadParams) -> ThreadStoreFuture<'_, ()> {
        self.inner.delete_thread(params)
    }

    fn delete_threads(&self, params: DeleteThreadsParams) -> ThreadStoreFuture<'_, ()> {
        self.inner.delete_threads(params)
    }
}
