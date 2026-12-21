use super::*;

use std::future::Future;
use std::pin::Pin;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::time::Duration;

use codex_protocol::models::BaseInstructions;
use codex_protocol::protocol::EventMsg;
use codex_protocol::protocol::SessionSource;
use codex_protocol::protocol::UserMessageEvent;
use codex_utils_absolute_path::test_support::PathExt;
use pretty_assertions::assert_eq;
use tempfile::TempDir;
use tokio::sync::Notify;
use tokio::time::timeout;

use crate::ArchiveThreadParams;
use crate::DeleteThreadParams;
use crate::ListThreadsParams;
use crate::LocalThreadStoreConfig;
use crate::ReadThreadByRolloutPathParams;
use crate::ThreadPage;
use crate::ThreadPersistenceMetadata;
use crate::ThreadStoreFuture;

const WAIT_TIMEOUT: Duration = Duration::from_secs(/*secs*/ 10);
const OPERATION_ERROR: &str = "controlled initialization operation failed";

#[derive(Clone, Copy, PartialEq, Eq)]
enum Operation {
    Append,
    LoadHistory,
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

    async fn wait_until_entered<F>(&self, initialization: Pin<&mut F>) -> anyhow::Result<()>
    where
        F: Future<Output = ThreadStoreResult<LiveThread>>,
    {
        tokio::select! {
            result = initialization => {
                result?;
                anyhow::bail!("initialization completed before the controlled wait")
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
    gate: Option<Arc<OperationGate>>,
    discard_calls: AtomicUsize,
    discard_completed: Notify,
}

impl ControlledStore {
    async fn before(&self, operation: Operation) -> ThreadStoreResult<()> {
        if let Some(gate) = &self.gate
            && gate.operation == operation
        {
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
        ThreadStore::create_thread(&self.inner, params)
    }

    fn resume_thread(&self, params: ResumeThreadParams) -> ThreadStoreFuture<'_, ()> {
        ThreadStore::resume_thread(&self.inner, params)
    }

    fn is_thread_hard_delete_fenced(&self, thread_id: ThreadId) -> ThreadStoreFuture<'_, bool> {
        ThreadStore::is_thread_hard_delete_fenced(&self.inner, thread_id)
    }

    fn supports_durable_hard_delete_fencing(&self) -> bool {
        ThreadStore::supports_durable_hard_delete_fencing(&self.inner)
    }

    fn append_items(&self, params: AppendThreadItemsParams) -> ThreadStoreFuture<'_, ()> {
        Box::pin(async move {
            self.before(Operation::Append).await?;
            ThreadStore::append_items(&self.inner, params).await
        })
    }

    fn persist_thread(
        &self,
        thread_id: ThreadId,
        context: PersistContext,
    ) -> ThreadStoreFuture<'_, ()> {
        ThreadStore::persist_thread(&self.inner, thread_id, context)
    }

    fn flush_thread(&self, thread_id: ThreadId) -> ThreadStoreFuture<'_, ()> {
        ThreadStore::flush_thread(&self.inner, thread_id)
    }

    fn shutdown_thread(&self, thread_id: ThreadId) -> ThreadStoreFuture<'_, ()> {
        ThreadStore::shutdown_thread(&self.inner, thread_id)
    }

    fn discard_thread(&self, thread_id: ThreadId) -> ThreadStoreFuture<'_, ()> {
        Box::pin(async move {
            self.discard_calls.fetch_add(/*val*/ 1, Ordering::SeqCst);
            let result = ThreadStore::discard_thread(&self.inner, thread_id).await;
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
        Box::pin(async move {
            self.before(Operation::LoadHistory).await?;
            ThreadStore::load_history(&self.inner, params).await
        })
    }

    fn read_thread(&self, params: ReadThreadParams) -> ThreadStoreFuture<'_, StoredThread> {
        ThreadStore::read_thread(&self.inner, params)
    }

    fn read_thread_by_rollout_path(
        &self,
        params: ReadThreadByRolloutPathParams,
    ) -> ThreadStoreFuture<'_, StoredThread> {
        ThreadStore::read_thread_by_rollout_path(&self.inner, params)
    }

    fn list_threads(&self, params: ListThreadsParams) -> ThreadStoreFuture<'_, ThreadPage> {
        ThreadStore::list_threads(&self.inner, params)
    }

    fn update_thread_metadata(
        &self,
        params: UpdateThreadMetadataParams,
    ) -> ThreadStoreFuture<'_, Option<StoredThread>> {
        ThreadStore::update_thread_metadata(&self.inner, params)
    }

    fn archive_thread(&self, params: ArchiveThreadParams) -> ThreadStoreFuture<'_, ()> {
        ThreadStore::archive_thread(&self.inner, params)
    }

    fn unarchive_thread(&self, params: ArchiveThreadParams) -> ThreadStoreFuture<'_, StoredThread> {
        ThreadStore::unarchive_thread(&self.inner, params)
    }

    fn delete_thread(&self, params: DeleteThreadParams) -> ThreadStoreFuture<'_, ()> {
        ThreadStore::delete_thread(&self.inner, params)
    }
}

fn fixture(
    gate: Option<Arc<OperationGate>>,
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
        originator: "initialization-lifecycle-test".to_string(),
        base_instructions: BaseInstructions::default(),
        dynamic_tools: Vec::new(),
        selected_capability_roots: Vec::new(),
        multi_agent_version: None,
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
            sqlite: codex_state::SqliteConfig::new_for_testing(home.path().abs()),
            default_model_provider_id: "test-provider".to_string(),
        },
        /*state_db*/ None,
    );
    Ok((
        home,
        Arc::new(ControlledStore {
            inner,
            gate,
            discard_calls: AtomicUsize::new(/*v*/ 0),
            discard_completed: Notify::new(),
        }),
        params,
    ))
}

fn inherited_items() -> Vec<RolloutItem> {
    vec![RolloutItem::EventMsg(EventMsg::UserMessage(
        UserMessageEvent {
            client_id: None,
            message: "ordinary inherited context".to_string(),
            images: None,
            local_images: Vec::new(),
            text_elements: Vec::new(),
            ..Default::default()
        },
    ))]
}

fn resume_params(params: &CreateThreadParams) -> ResumeThreadParams {
    ResumeThreadParams {
        thread_id: params.thread_id,
        rollout_path: None,
        history: None,
        include_archived: true,
        metadata: params.metadata.clone(),
    }
}

async fn seed_history(
    store: &ControlledStore,
    params: &CreateThreadParams,
) -> anyhow::Result<StoredThreadHistory> {
    store.inner.create_thread(params.clone()).await?;
    store
        .inner
        .append_items(AppendThreadItemsParams {
            thread_id: params.thread_id,
            items: inherited_items(),
        })
        .await?;
    store
        .inner
        .persist_thread(params.thread_id, PersistContext::Standard)
        .await?;
    store.inner.shutdown_thread(params.thread_id).await?;
    Ok(store
        .inner
        .load_history(LoadThreadHistoryParams {
            thread_id: params.thread_id,
            include_archived: true,
        })
        .await?)
}

#[tokio::test]
async fn inherited_initialization_commits_without_discarding_the_writer() -> anyhow::Result<()> {
    let (_home, store, params) = fixture(/*gate*/ None)?;
    let items = inherited_items();
    let live =
        LiveThread::create_with_inherited_model_context(store.clone(), params.clone(), &items)
            .await?;
    live.persist(PersistContext::Standard).await?;
    let history = live.load_history(/*include_archived*/ true).await?;
    let Some(RolloutItem::SessionMeta(meta)) = history.items.first() else {
        anyhow::bail!("initialization must preserve the session metadata");
    };
    assert_eq!(meta.meta.subagent_history_start_ordinal, Some(2));
    assert_eq!(
        serde_json::to_value(&history.items[1..])?,
        serde_json::to_value(&items)?,
    );
    live.shutdown().await?;
    drop(live);
    // A queued erroneous Drop cleanup would still own an additional store Arc.
    assert_eq!(
        (
            Arc::strong_count(&store),
            store.discard_calls.load(Ordering::SeqCst)
        ),
        (1, 0),
    );
    Ok(())
}

#[tokio::test]
async fn resume_initialization_keeps_the_existing_history_and_writer() -> anyhow::Result<()> {
    let (_home, store, params) = fixture(/*gate*/ None)?;
    let before = seed_history(&store, &params).await?;
    let live = LiveThread::resume(
        store.clone(),
        ThreadHistoryMode::Legacy,
        resume_params(&params),
    )
    .await?;
    assert_eq!(
        serde_json::to_value(live.load_history(/*include_archived*/ true).await?)?,
        serde_json::to_value(before)?,
    );
    live.shutdown().await?;
    drop(live);
    assert_eq!(
        (
            Arc::strong_count(&store),
            store.discard_calls.load(Ordering::SeqCst)
        ),
        (1, 0),
    );
    Ok(())
}

#[tokio::test]
async fn cancelling_inherited_append_releases_the_initialized_writer() -> anyhow::Result<()> {
    let gate = Arc::new(OperationGate::new(Operation::Append, Action::Wait));
    let (_home, store, params) = fixture(Some(gate.clone()))?;
    let items = inherited_items();
    let mut initialization = Box::pin(LiveThread::create_with_inherited_model_context(
        store.clone(),
        params.clone(),
        &items,
    ));
    gate.wait_until_entered(initialization.as_mut()).await?;
    drop(initialization);
    // Cancellation alone is not completion: this signal follows the real backend discard.
    timeout(WAIT_TIMEOUT, store.discard_completed.notified()).await?;
    assert_eq!(store.discard_calls.load(Ordering::SeqCst), 1);
    store.inner.create_thread(params.clone()).await?;
    store.inner.discard_thread(params.thread_id).await?;
    Ok(())
}

#[tokio::test]
async fn cancelling_resume_history_load_preserves_history_and_releases_writer() -> anyhow::Result<()>
{
    let gate = Arc::new(OperationGate::new(Operation::LoadHistory, Action::Wait));
    let (_home, store, params) = fixture(Some(gate.clone()))?;
    let before = seed_history(&store, &params).await?;
    let mut initialization = Box::pin(LiveThread::resume(
        store.clone(),
        ThreadHistoryMode::Legacy,
        resume_params(&params),
    ));
    gate.wait_until_entered(initialization.as_mut()).await?;
    drop(initialization);
    timeout(WAIT_TIMEOUT, store.discard_completed.notified()).await?;
    assert_eq!(store.discard_calls.load(Ordering::SeqCst), 1);
    let after = store
        .inner
        .load_history(LoadThreadHistoryParams {
            thread_id: params.thread_id,
            include_archived: true,
        })
        .await?;
    assert_eq!(serde_json::to_value(after)?, serde_json::to_value(before)?);
    store.inner.resume_thread(resume_params(&params)).await?;
    store.inner.shutdown_thread(params.thread_id).await?;
    Ok(())
}

#[tokio::test]
async fn inherited_append_error_is_preserved_with_exactly_one_discard() -> anyhow::Result<()> {
    let gate = Arc::new(OperationGate::new(Operation::Append, Action::Fail));
    let (_home, store, params) = fixture(Some(gate))?;
    let result =
        LiveThread::create_with_inherited_model_context(store.clone(), params, &inherited_items())
            .await;
    assert!(matches!(
        result,
        Err(ThreadStoreError::Internal { message }) if message == OPERATION_ERROR
    ));
    assert_eq!(
        (
            Arc::strong_count(&store),
            store.discard_calls.load(Ordering::SeqCst)
        ),
        (1, 1),
    );
    Ok(())
}

#[tokio::test]
async fn resume_history_error_is_preserved_with_exactly_one_discard() -> anyhow::Result<()> {
    let gate = Arc::new(OperationGate::new(Operation::LoadHistory, Action::Fail));
    let (_home, store, params) = fixture(Some(gate))?;
    let before = seed_history(&store, &params).await?;
    let result = LiveThread::resume(
        store.clone(),
        ThreadHistoryMode::Legacy,
        resume_params(&params),
    )
    .await;
    assert!(matches!(
        result,
        Err(ThreadStoreError::Internal { message }) if message == OPERATION_ERROR
    ));
    assert_eq!(
        (
            Arc::strong_count(&store),
            store.discard_calls.load(Ordering::SeqCst)
        ),
        (1, 1),
    );
    let after = store
        .inner
        .load_history(LoadThreadHistoryParams {
            thread_id: params.thread_id,
            include_archived: true,
        })
        .await?;
    assert_eq!(serde_json::to_value(after)?, serde_json::to_value(before)?);
    Ok(())
}
