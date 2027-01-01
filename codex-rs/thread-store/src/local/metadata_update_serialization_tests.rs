use std::path::Path;
use std::sync::Arc;
use std::sync::Weak;
use std::time::Duration;

use codex_protocol::ThreadId;
use codex_protocol::protocol::SessionSource;
use codex_protocol::protocol::TokenUsage;
use codex_state::StateRuntime;
use codex_state::ThreadMetadataBuilder;
use futures::poll;
use pretty_assertions::assert_eq;
use tempfile::TempDir;
use tokio::sync::Mutex;
use tokio::sync::oneshot;
use uuid::Uuid;

use super::super::LocalThreadStore;
use super::super::MetadataReadPause;
use super::super::test_support::test_config;
use super::super::test_support::write_session_file;
use crate::ThreadMetadataPatch;
use crate::ThreadStore;
use crate::ThreadStoreError;
use crate::UpdateThreadMetadataParams;

#[tokio::test(flavor = "current_thread")]
async fn disjoint_patches_share_one_gate_through_the_actual_backend_read() {
    let (home, store, runtime, thread_id) = fixture().await;
    let (reached, observed) = oneshot::channel();
    let (resume, released) = oneshot::channel();
    *store.metadata_read_pause.lock().await = Some(MetadataReadPause {
        thread_id,
        reached,
        resume: released,
    });
    let first_store = store.clone();
    let first = tokio::spawn(async move {
        first_store
            .update_thread_metadata(UpdateThreadMetadataParams {
                thread_id,
                patch: ThreadMetadataPatch {
                    model: Some("new-model".to_string()),
                    ..Default::default()
                },
                include_archived: false,
            })
            .await
    });
    tokio::time::timeout(Duration::from_secs(/*secs*/ 5), observed)
        .await
        .expect("first update reaches its real SQLite read")
        .expect("first update signals the read");
    // The real read completed, but its upsert has not run. This assertion fails if the
    // production guard is removed while retaining the same test-only pause fixture.
    assert!(
        active_gate(&store, thread_id)
            .expect("the actual update retains its gate")
            .try_lock_owned()
            .is_err()
    );

    let second_store = store.clone();
    let mut second = second_store.update_thread_metadata(UpdateThreadMetadataParams {
        thread_id,
        patch: ThreadMetadataPatch {
            token_usage: Some(TokenUsage {
                total_tokens: 100,
                ..Default::default()
            }),
            ..Default::default()
        },
        include_archived: false,
    });
    assert!(poll!(second.as_mut()).is_pending());

    // A different thread still progresses while the first thread's read is paused.
    let other_id = seed_thread(home.path(), runtime.as_ref()).await;
    tokio::time::timeout(
        Duration::from_secs(/*secs*/ 5),
        store.update_thread_metadata(UpdateThreadMetadataParams {
            thread_id: other_id,
            patch: ThreadMetadataPatch {
                model: Some("other-model".to_string()),
                ..Default::default()
            },
            include_archived: false,
        }),
    )
    .await
    .expect("metadata ownership is per thread")
    .expect("update the other thread")
    .expect("local store returns the other thread");

    resume.send(()).expect("release the first update");
    tokio::time::timeout(Duration::from_secs(/*secs*/ 5), async {
        first
            .await
            .expect("first task completes")
            .expect("first update succeeds")
            .expect("local store returns the first thread");
        second
            .await
            .expect("second update succeeds")
            .expect("local store returns the second thread");
    })
    .await
    .expect("both same-thread updates finish");
    let metadata = runtime
        .get_thread(thread_id)
        .await
        .expect("read merged metadata")
        .expect("metadata still exists");
    assert_eq!(
        (metadata.model.as_deref(), metadata.tokens_used),
        (Some("new-model"), 100)
    );
}

#[tokio::test(flavor = "current_thread")]
async fn cancelling_after_the_read_releases_the_gate_for_a_waiting_patch() {
    let (_home, store, runtime, thread_id) = fixture().await;
    let (reached, observed) = oneshot::channel();
    let (resume, released) = oneshot::channel();
    *store.metadata_read_pause.lock().await = Some(MetadataReadPause {
        thread_id,
        reached,
        resume: released,
    });
    let first_store = store.clone();
    let first = tokio::spawn(async move {
        first_store
            .update_thread_metadata(UpdateThreadMetadataParams {
                thread_id,
                patch: ThreadMetadataPatch {
                    model: Some("cancelled-model".to_string()),
                    ..Default::default()
                },
                include_archived: false,
            })
            .await
    });
    tokio::time::timeout(Duration::from_secs(/*secs*/ 5), observed)
        .await
        .expect("first update reaches its real SQLite read")
        .expect("first update signals the read");
    assert!(
        active_gate(&store, thread_id)
            .expect("the actual update retains its gate")
            .try_lock_owned()
            .is_err()
    );
    let mut waiting = store.update_thread_metadata(UpdateThreadMetadataParams {
        thread_id,
        patch: ThreadMetadataPatch {
            token_usage: Some(TokenUsage {
                total_tokens: 100,
                ..Default::default()
            }),
            ..Default::default()
        },
        include_archived: false,
    });
    assert!(poll!(waiting.as_mut()).is_pending());

    first.abort();
    let error = tokio::time::timeout(Duration::from_secs(/*secs*/ 5), first)
        .await
        .expect("cancellation is observed")
        .expect_err("the paused update was cancelled");
    assert!(error.is_cancelled());
    assert!(resume.send(()).is_err());
    tokio::time::timeout(Duration::from_secs(/*secs*/ 5), waiting)
        .await
        .expect("waiting patch acquires the released gate")
        .expect("waiting patch succeeds")
        .expect("local store returns the thread");
    let metadata = runtime
        .get_thread(thread_id)
        .await
        .expect("read metadata after cancellation")
        .expect("metadata still exists");
    assert_eq!(
        (metadata.model.as_deref(), metadata.tokens_used),
        (Some("old-model"), 100)
    );
}

#[tokio::test]
async fn original_project_error_releases_metadata_ownership() {
    let home = TempDir::new().expect("temp dir");
    let store = LocalThreadStore::new(test_config(home.path()), /*state_db*/ None);
    let thread_id = ThreadId::new();
    let error = store
        .update_thread_metadata(UpdateThreadMetadataParams {
            thread_id,
            patch: ThreadMetadataPatch {
                project_id: Some(Some("project".to_string())),
                ..Default::default()
            },
            include_archived: false,
        })
        .await
        .expect_err("projects still require SQLite");
    assert!(matches!(
        error,
        ThreadStoreError::Unsupported {
            operation: "projects"
        }
    ));
    let guard = tokio::time::timeout(
        Duration::from_secs(/*secs*/ 5),
        store.metadata_update_locks.lock(thread_id),
    )
    .await
    .expect("the original error releases metadata ownership");
    drop(guard);
}

async fn fixture() -> (TempDir, LocalThreadStore, Arc<StateRuntime>, ThreadId) {
    let home = TempDir::new().expect("temp dir");
    let config = test_config(home.path());
    let runtime = StateRuntime::init(
        config.sqlite.clone(),
        config.default_model_provider_id.clone(),
    )
    .await
    .expect("state db initializes");
    let store = LocalThreadStore::new(config, Some(runtime.clone()));
    let thread_id = seed_thread(home.path(), runtime.as_ref()).await;
    (home, store, runtime, thread_id)
}

async fn seed_thread(home: &Path, runtime: &StateRuntime) -> ThreadId {
    let thread_id = ThreadId::new();
    let uuid = Uuid::parse_str(&thread_id.to_string()).expect("thread id is a UUID");
    let rollout_path =
        write_session_file(home, "2025-01-03T12-00-00", uuid).expect("session file");
    let mut builder = ThreadMetadataBuilder::new(
        thread_id,
        rollout_path,
        codex_utils_time::Timestamp::now(),
        SessionSource::Cli,
    );
    builder.cwd = home.to_path_buf();
    let mut metadata = builder.build("test-provider");
    metadata.model = Some("old-model".to_string());
    runtime
        .upsert_thread(&metadata)
        .await
        .expect("seed existing thread metadata");
    thread_id
}

fn active_gate(store: &LocalThreadStore, thread_id: ThreadId) -> Option<Arc<Mutex<()>>> {
    store
        .metadata_update_locks
        .by_thread
        .try_lock()
        .expect("registry is not held while an operation awaits")
        .get(&thread_id)
        .and_then(Weak::upgrade)
}
