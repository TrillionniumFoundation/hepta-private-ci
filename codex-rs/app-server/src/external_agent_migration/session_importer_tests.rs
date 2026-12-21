use super::*;

use std::future::Future;
use std::pin::Pin;
use std::time::Duration;

use codex_protocol::protocol::SessionSource;
use codex_protocol::protocol::UserMessageEvent;
use codex_thread_store::ArchiveThreadParams;
use codex_thread_store::DeleteThreadParams;
use codex_thread_store::ListThreadsParams;
use codex_thread_store::LoadThreadHistoryParams;
use codex_thread_store::LocalThreadStore;
use codex_thread_store::LocalThreadStoreConfig;
use codex_thread_store::ReadThreadByRolloutPathParams;
use codex_thread_store::ReadThreadParams;
use codex_thread_store::ResumeThreadParams;
use codex_thread_store::StoredThread;
use codex_thread_store::StoredThreadHistory;
use codex_thread_store::ThreadPage;
use codex_thread_store::ThreadStoreError;
use codex_thread_store::ThreadStoreFuture;
use codex_thread_store::ThreadStoreResult;
use codex_utils_absolute_path::AbsolutePathBuf;
use pretty_assertions::assert_eq;
use tempfile::TempDir;
use tokio::sync::Mutex;
use tokio::sync::Notify;
use tokio::time::timeout;

const WAIT_TIMEOUT: Duration = Duration::from_secs(/*secs*/ 10);
const OPERATION_ERROR: &str = "controlled ordinary session import failure";

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Operation {
    Create,
    Append,
    Metadata,
    Persist,
    Shutdown,
    Discard,
}

#[derive(Clone, Copy)]
enum Action {
    Wait,
    Fail,
}

struct OperationGate {
    operation: Operation,
    action: Action,
    entered: Notify,
    release: Notify,
}

impl OperationGate {
    fn new(operation: Operation, action: Action) -> Self {
        Self {
            operation,
            action,
            entered: Notify::new(),
            release: Notify::new(),
        }
    }

    async fn wait_until_entered<F>(&self, import: Pin<&mut F>) -> anyhow::Result<()>
    where
        F: Future<Output = Result<ThreadId, SessionImportStepFailure>>,
    {
        tokio::select! {
            result = import => {
                match result {
                    Ok(thread_id) => anyhow::bail!("import {thread_id} completed before the controlled wait"),
                    Err(failure) => anyhow::bail!(
                        "import failed before the controlled wait: {}: {}",
                        failure.sub_error_type,
                        failure.message,
                    ),
                }
            }
            entered = timeout(WAIT_TIMEOUT, self.entered.notified()) => {
                entered?;
                Ok(())
            }
        }
    }
}

struct ControlledStore {
    inner: LocalThreadStore,
    gates: Vec<Arc<OperationGate>>,
    operations: Mutex<Vec<Operation>>,
    discard_completed: Notify,
}

impl ControlledStore {
    async fn before(&self, operation: Operation) -> ThreadStoreResult<()> {
        self.operations.lock().await.push(operation);
        for gate in &self.gates {
            if gate.operation == operation {
                gate.entered.notify_one();
                match gate.action {
                    Action::Wait => gate.release.notified().await,
                    Action::Fail => {
                        return Err(ThreadStoreError::Internal {
                            message: OPERATION_ERROR.to_string(),
                        });
                    }
                }
            }
        }
        Ok(())
    }
}

impl ThreadStore for ControlledStore {
    fn as_any(&self) -> &dyn std::any::Any {
        self
    }

    fn default_history_mode(&self) -> ThreadHistoryMode {
        ThreadStore::default_history_mode(&self.inner)
    }

    fn create_thread(&self, params: CreateThreadParams) -> ThreadStoreFuture<'_, ()> {
        Box::pin(async move {
            self.before(Operation::Create).await?;
            self.inner.create_thread(params).await
        })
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
            self.before(Operation::Append).await?;
            self.inner.append_items(params).await
        })
    }

    fn persist_thread(
        &self,
        thread_id: ThreadId,
        context: PersistContext,
    ) -> ThreadStoreFuture<'_, ()> {
        Box::pin(async move {
            self.before(Operation::Persist).await?;
            self.inner.persist_thread(thread_id, context).await
        })
    }

    fn flush_thread(&self, thread_id: ThreadId) -> ThreadStoreFuture<'_, ()> {
        self.inner.flush_thread(thread_id)
    }

    fn shutdown_thread(&self, thread_id: ThreadId) -> ThreadStoreFuture<'_, ()> {
        Box::pin(async move {
            self.before(Operation::Shutdown).await?;
            self.inner.shutdown_thread(thread_id).await
        })
    }

    fn discard_thread(&self, thread_id: ThreadId) -> ThreadStoreFuture<'_, ()> {
        Box::pin(async move {
            self.before(Operation::Discard).await?;
            let result = self.inner.discard_thread(thread_id).await;
            if result.is_ok() {
                self.discard_completed.notify_one();
            }
            result
        })
    }

    fn load_history(
        &self,
        params: LoadThreadHistoryParams,
    ) -> ThreadStoreFuture<'_, StoredThreadHistory> {
        self.inner.load_history(params)
    }

    fn read_thread(&self, params: ReadThreadParams) -> ThreadStoreFuture<'_, StoredThread> {
        self.inner.read_thread(params)
    }

    fn read_thread_by_rollout_path(
        &self,
        params: ReadThreadByRolloutPathParams,
    ) -> ThreadStoreFuture<'_, StoredThread> {
        ThreadStore::read_thread_by_rollout_path(&self.inner, params)
    }

    fn list_threads(&self, params: ListThreadsParams) -> ThreadStoreFuture<'_, ThreadPage> {
        self.inner.list_threads(params)
    }

    fn update_thread_metadata(
        &self,
        params: UpdateThreadMetadataParams,
    ) -> ThreadStoreFuture<'_, Option<StoredThread>> {
        Box::pin(async move {
            self.before(Operation::Metadata).await?;
            self.inner.update_thread_metadata(params).await
        })
    }

    fn archive_thread(&self, params: ArchiveThreadParams) -> ThreadStoreFuture<'_, ()> {
        self.inner.archive_thread(params)
    }

    fn unarchive_thread(&self, params: ArchiveThreadParams) -> ThreadStoreFuture<'_, StoredThread> {
        self.inner.unarchive_thread(params)
    }

    fn delete_thread(&self, params: DeleteThreadParams) -> ThreadStoreFuture<'_, ()> {
        self.inner.delete_thread(params)
    }
}

fn fixture(
    gates: Vec<Arc<OperationGate>>,
) -> anyhow::Result<(TempDir, Arc<ControlledStore>, CreateThreadParams)> {
    let home = tempfile::tempdir()?;
    let thread_id = ThreadId::default();
    let params = CreateThreadParams {
        session_id: thread_id.into(),
        thread_id,
        extra_config: None,
        forked_from_id: None,
        parent_thread_id: None,
        source: SessionSource::Exec,
        thread_source: None,
        originator: "session-import-writer-test".to_string(),
        base_instructions: BaseInstructions::default(),
        dynamic_tools: Vec::new(),
        selected_capability_roots: Vec::new(),
        multi_agent_version: Some(MultiAgentVersion::V1),
        history_mode: ThreadHistoryMode::Legacy,
        history_base: None,
        subagent_history_start_ordinal: None,
        initial_window_id: uuid::Uuid::now_v7().to_string(),
        metadata: ThreadPersistenceMetadata {
            cwd: Some(home.path().to_path_buf()),
            model_provider: "test-provider".to_string(),
            memory_mode: ThreadMemoryMode::Enabled,
        },
    };
    let inner = LocalThreadStore::new(
        LocalThreadStoreConfig {
            codex_home: home.path().to_path_buf(),
            sqlite: codex_state::SqliteConfig::new_for_testing(AbsolutePathBuf::try_from(
                home.path().to_path_buf(),
            )?),
            default_model_provider_id: "test-provider".to_string(),
        },
        /*state_db*/ None,
    );
    Ok((
        home,
        Arc::new(ControlledStore {
            inner,
            gates,
            operations: Mutex::new(Vec::new()),
            discard_completed: Notify::new(),
        }),
        params,
    ))
}

fn imported_items() -> Vec<RolloutItem> {
    vec![RolloutItem::EventMsg(EventMsg::UserMessage(
        UserMessageEvent {
            client_id: None,
            message: "ordinary imported user message".to_string(),
            images: None,
            local_images: Vec::new(),
            text_elements: Vec::new(),
            ..Default::default()
        },
    ))]
}

fn metadata() -> ThreadMetadataPatch {
    ThreadMetadataPatch {
        title: Some("Ordinary imported session".to_string()),
        preview: Some("ordinary imported user message".to_string()),
        first_user_message: Some("ordinary imported user message".to_string()),
        memory_mode: Some(ThreadMemoryMode::Enabled),
        ..Default::default()
    }
}

async fn history(
    store: &ControlledStore,
    thread_id: ThreadId,
) -> anyhow::Result<serde_json::Value> {
    Ok(serde_json::to_value(
        store
            .inner
            .load_history(LoadThreadHistoryParams {
                thread_id,
                include_archived: true,
            })
            .await?,
    )?)
}

async fn reopen_writer(store: &ControlledStore, params: &CreateThreadParams) -> anyhow::Result<()> {
    store
        .inner
        .resume_thread(ResumeThreadParams {
            thread_id: params.thread_id,
            rollout_path: None,
            history: None,
            include_archived: true,
            metadata: params.metadata.clone(),
        })
        .await?;
    store.inner.shutdown_thread(params.thread_id).await?;
    Ok(())
}

#[tokio::test]
async fn imported_session_completes_in_order_without_discarding_history() -> anyhow::Result<()> {
    let (_home, store, params) = fixture(Vec::new())?;
    let result = persist_imported_session_to_store(
        store.clone(),
        params.clone(),
        imported_items(),
        metadata(),
    )
    .await
    .map_err(|failure| anyhow::anyhow!("{}: {}", failure.sub_error_type, failure.message))?;
    assert_eq!(result, params.thread_id);
    assert_eq!(
        *store.operations.lock().await,
        vec![
            Operation::Create,
            Operation::Append,
            Operation::Metadata,
            Operation::Persist,
            Operation::Shutdown
        ],
    );
    let persisted = store
        .inner
        .load_history(LoadThreadHistoryParams {
            thread_id: params.thread_id,
            include_archived: true,
        })
        .await?;
    assert!(matches!(
        persisted.items.first(),
        Some(RolloutItem::SessionMeta(_))
    ));
    assert_eq!(
        serde_json::to_value(&persisted.items[1..])?,
        serde_json::to_value(imported_items())?,
    );
    reopen_writer(&store, &params).await?;
    Ok(())
}

#[tokio::test]
async fn ordinary_post_create_errors_preserve_the_error_and_discard_once() -> anyhow::Result<()> {
    for (operation, sub_error_type, message_prefix) in [
        (
            Operation::Append,
            "failed_to_append_thread_items",
            "failed to import session",
        ),
        (
            Operation::Metadata,
            "failed_to_update_thread_metadata",
            "failed to update imported session",
        ),
        (
            Operation::Persist,
            "failed_to_persist_thread",
            "failed to persist imported session",
        ),
        (
            Operation::Shutdown,
            "failed_to_shutdown_thread",
            "failed to shutdown imported session",
        ),
    ] {
        let gate = Arc::new(OperationGate::new(operation, Action::Fail));
        let (_home, store, params) = fixture(vec![gate])?;
        let result = persist_imported_session_to_store(
            store.clone(),
            params.clone(),
            imported_items(),
            metadata(),
        )
        .await;
        let failure = match result {
            Ok(thread_id) => anyhow::bail!("controlled failure unexpectedly imported {thread_id}"),
            Err(failure) => failure,
        };
        assert_eq!(
            (failure.sub_error_type, failure.message),
            (
                sub_error_type.to_string(),
                format!("{message_prefix}: thread-store internal error: {OPERATION_ERROR}")
            ),
        );
        let mut expected = vec![Operation::Create, Operation::Append];
        if operation != Operation::Append {
            expected.push(Operation::Metadata);
        }
        if matches!(operation, Operation::Persist | Operation::Shutdown) {
            expected.push(Operation::Persist);
        }
        if operation == Operation::Shutdown {
            expected.push(Operation::Shutdown);
        }
        expected.push(Operation::Discard);
        assert_eq!(*store.operations.lock().await, expected);
        if operation == Operation::Append {
            store.inner.create_thread(params.clone()).await?;
            store.inner.discard_thread(params.thread_id).await?;
        } else {
            // The completed append is already durable; discard must not delete it.
            let before = history(&store, params.thread_id).await?;
            reopen_writer(&store, &params).await?;
            assert_eq!(history(&store, params.thread_id).await?, before);
        }
    }
    Ok(())
}

#[tokio::test]
async fn cancelling_post_create_waits_releases_the_writer_and_preserves_history()
-> anyhow::Result<()> {
    for operation in [Operation::Metadata, Operation::Persist, Operation::Shutdown] {
        let gate = Arc::new(OperationGate::new(operation, Action::Wait));
        let (_home, store, params) = fixture(vec![gate.clone()])?;
        let mut import = Box::pin(persist_imported_session_to_store(
            store.clone(),
            params.clone(),
            imported_items(),
            metadata(),
        ));
        gate.wait_until_entered(import.as_mut()).await?;
        let before = history(&store, params.thread_id).await?;
        drop(import);
        // This is the backend completion signal, not merely the Drop cleanup request.
        timeout(WAIT_TIMEOUT, store.discard_completed.notified()).await?;
        assert_eq!(
            store
                .operations
                .lock()
                .await
                .iter()
                .filter(|operation| **operation == Operation::Discard)
                .count(),
            1,
        );
        assert_eq!(history(&store, params.thread_id).await?, before);
        reopen_writer(&store, &params).await?;
    }
    Ok(())
}

#[tokio::test]
async fn cancelling_error_cleanup_keeps_the_single_discard_owner_alive() -> anyhow::Result<()> {
    let failure = Arc::new(OperationGate::new(Operation::Metadata, Action::Fail));
    let cleanup = Arc::new(OperationGate::new(Operation::Discard, Action::Wait));
    let (_home, store, params) = fixture(vec![failure, cleanup.clone()])?;
    let mut import = Box::pin(persist_imported_session_to_store(
        store.clone(),
        params.clone(),
        imported_items(),
        metadata(),
    ));
    cleanup.wait_until_entered(import.as_mut()).await?;
    let before = history(&store, params.thread_id).await?;
    drop(import);
    cleanup.release.notify_one();
    timeout(WAIT_TIMEOUT, store.discard_completed.notified()).await?;
    assert_eq!(
        *store.operations.lock().await,
        vec![
            Operation::Create,
            Operation::Append,
            Operation::Metadata,
            Operation::Discard
        ],
    );
    assert_eq!(history(&store, params.thread_id).await?, before);
    reopen_writer(&store, &params).await?;
    Ok(())
}

#[tokio::test]
async fn create_error_does_not_discard_an_unacquired_writer() -> anyhow::Result<()> {
    let gate = Arc::new(OperationGate::new(Operation::Create, Action::Fail));
    let (_home, store, params) = fixture(vec![gate])?;
    let result = persist_imported_session_to_store(
        store.clone(),
        params.clone(),
        imported_items(),
        metadata(),
    )
    .await;
    let failure = match result {
        Ok(thread_id) => anyhow::bail!("controlled failure unexpectedly imported {thread_id}"),
        Err(failure) => failure,
    };
    assert_eq!(
        (failure.sub_error_type, failure.message),
        (
            "failed_to_create_thread".to_string(),
            format!("failed to import session: thread-store internal error: {OPERATION_ERROR}")
        ),
    );
    assert_eq!(*store.operations.lock().await, vec![Operation::Create]);
    store.inner.create_thread(params.clone()).await?;
    store.inner.discard_thread(params.thread_id).await?;
    Ok(())
}
