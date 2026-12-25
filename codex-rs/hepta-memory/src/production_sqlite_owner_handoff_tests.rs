//! Actual resource handoff retains the original generation's recovery fence.

use std::future::Future;
use std::task::Poll;

use codex_hepta_paths::HeptaAgentLayout;
use codex_utils_hia_native::sqlite_error_capture::Artifact;
use codex_utils_hia_native::sqlite_error_capture::Statement;
use pretty_assertions::assert_eq;
use serde::Deserialize;
use sha2::Digest;
use tempfile::TempDir;

use super::cleanup::ExitDisposition;
use super::cleanup::RetainedReason;
use super::protocol::OwnedBind;
use super::retirement::RetirementStage;
use super::*;
use crate::cognitive_store::CognitiveStoreOpenGuard;
use crate::cognitive_test_support::agent_id;
use crate::cognitive_test_support::layout;

#[derive(Deserialize)]
struct ArtifactInput {
    path: PathBuf,
    bytes: u64,
    sha256: String,
}

#[derive(Deserialize)]
struct ArtifactInputs {
    schema: String,
    frozen_c_sha256: String,
    bridge: ArtifactInput,
    sqlite: ArtifactInput,
    policy: ArtifactInput,
}

fn digest(text: &str) -> [u8; 32] {
    assert_eq!(text.len(), 64);
    let mut result = [0; 32];
    for (index, byte) in result.iter_mut().enumerate() {
        *byte = u8::from_str_radix(&text[2 * index..2 * index + 2], /*radix*/ 16)
            .expect("bound artifact SHA");
    }
    result
}

fn settings() -> Settings {
    let receipt = std::env::var_os("HIA_SQLITE_ERROR_CAPTURE_INPUTS")
        .expect("actual admitted durable-session artifacts");
    let expected = std::env::var("HIA_SQLITE_ERROR_CAPTURE_INPUTS_SHA256")
        .expect("bound artifact receipt SHA");
    let bytes = std::fs::read(receipt).expect("complete artifact receipt");
    let actual: [u8; 32] = sha2::Sha256::digest(&bytes).into();
    assert_eq!(actual, digest(&expected));
    let input: ArtifactInputs = serde_json::from_slice(&bytes).expect("durable-session receipt");
    assert_eq!(input.schema, "hepta.sqlite-durable-session-artifacts.v6");
    assert_eq!(
        input.frozen_c_sha256,
        "4bf85cf9ce4a769b6d0332db18353a05f60d86509e5fe95da3dd74324932437b"
    );
    let convert = |value: ArtifactInput| Artifact {
        path: value.path,
        bytes: value.bytes,
        sha256: digest(&value.sha256),
    };
    Settings {
        artifacts: Artifacts {
            bridge: convert(input.bridge),
            sqlite: convert(input.sqlite),
            policy: convert(input.policy),
        },
        owner: NonZeroU64::new(/*n*/ 41).expect("resource correlation"),
        database: NonZeroU64::new(/*n*/ 73).expect("database correlation"),
        queue_capacity: 1,
        thread_name: "hia-sqlite-owner-handoff".to_owned(),
    }
}

async fn original_store(
    directory: &TempDir,
) -> (HeptaAgentLayout, CognitiveStore, Arc<DurableWriterLock>) {
    let owner_layout = layout(directory, &agent_id(/*suffix*/ 228));
    let store = CognitiveStore::open(&owner_layout)
        .await
        .expect("original physical store");
    let guard = DurableWriterLock::acquire(&store, "handoff-lease")
        .expect("actual database and lease locks");
    // Fixture setup only. Retirement itself must never replace a pool slot.
    let mut slots = Vec::new();
    for _ in 0..5 {
        slots.push(store.pool.acquire().await.expect("original pool slot"));
    }
    for mut slot in slots {
        slot.return_to_pool().await;
    }
    (owner_layout, store, guard)
}

#[tokio::test]
async fn actual_handoff_keeps_recovery_fence_after_last_store_drop_until_native_join() {
    let directory = TempDir::new().expect("isolated database");
    let (owner_layout, store, guard) = original_store(&directory).await;
    let before = store
        .recovery_anchor()
        .await
        .expect("original complete cut");
    let retired = RetiredDatabase::retire(&store, guard)
        .await
        .expect("all original close acknowledgements");
    assert!(store.pool.is_closed());
    assert!(!store.commit_gate.commit_allowed());
    drop(store);
    assert!(CognitiveStoreOpenGuard::acquire_exclusive(&owner_layout.cognitive_root()).is_err());

    let worker = Worker::start(settings(), retired)
        .expect("native owner thread")
        .await
        .expect("actual native durable open");
    assert!(worker.startup().opened());
    assert!(CognitiveStoreOpenGuard::acquire_exclusive(&owner_layout.cognitive_root()).is_err());
    assert!(CognitiveStore::open(&owner_layout).await.is_err());
    let observer = worker.join();
    observer.inspect(|joined| {
        let owner = joined.owner.as_ref().expect("native close observation");
        assert_eq!(
            (
                joined.joined,
                owner.disposition,
                owner.counts.close_requests
            ),
            (true, ExitDisposition::Released, 1)
        );
    });
    drop(
        CognitiveStoreOpenGuard::acquire_exclusive(&owner_layout.cognitive_root())
            .expect("only acknowledged native close releases recovery"),
    );
    let reopened = CognitiveStore::open(&owner_layout)
        .await
        .expect("reopen acknowledged native generation");
    assert_eq!(
        reopened.recovery_anchor().await.expect("reopened cut"),
        before
    );
    reopened.close().await;
}

#[tokio::test]
async fn actual_retirement_drains_acquisition_and_refuses_new_guarded_writes() {
    let directory = TempDir::new().expect("isolated database");
    let (owner_layout, store, guard) = original_store(&directory).await;
    let before = store
        .recovery_anchor()
        .await
        .expect("original complete cut");
    let mut slots = Vec::new();
    for _ in 0..5 {
        slots.push(store.pool.acquire().await.expect("hold every actual slot"));
    }
    let mut acquisition = Box::pin(store.begin_write_transaction());
    std::future::poll_fn(|context| {
        assert!(acquisition.as_mut().poll(context).is_pending());
        Poll::Ready(())
    })
    .await;
    let retirement = RetiredDatabase::retire(&store, guard);
    let observer = retirement.observer();
    let mut retirement = Box::pin(retirement);
    std::future::poll_fn(|context| {
        assert!(retirement.as_mut().poll(context).is_pending());
        Poll::Ready(())
    })
    .await;
    observer.inspect(|progress| {
        assert_eq!(
            (
                progress.stage,
                progress.captured,
                progress.pool_close_started
            ),
            (RetirementStage::DrainingOwnedTasks, 0, false)
        );
    });
    let mut late = Box::pin(store.begin_write_transaction());
    let rejected = std::future::poll_fn(|context| {
        Poll::Ready(matches!(
            late.as_mut().poll(context),
            Poll::Ready(Err(crate::CognitiveStoreError::Unavailable(ref text)))
                if text == "cognitive pool is not admitted for guarded writes"
        ))
    })
    .await;
    drop(late);
    // Cancellation leaves the real acquisition task owning any late BEGIN.
    drop(acquisition);
    for mut slot in slots {
        slot.return_to_pool().await;
    }
    let retired = retirement
        .await
        .expect("drained acquisition then complete closes");
    drop(store);
    assert!(CognitiveStoreOpenGuard::acquire_exclusive(&owner_layout.cognitive_root()).is_err());
    drop(retired);
    assert!(
        rejected,
        "retirement must stop new guarded writes immediately"
    );
    let reopened = CognitiveStore::open(&owner_layout)
        .await
        .expect("closed SQLx generation without a native successor");
    assert_eq!(
        reopened.recovery_anchor().await.expect("reopened cut"),
        before
    );
    reopened.close().await;
}

#[tokio::test]
async fn actual_unpolled_retirement_retains_recovery_fence_after_last_store_drop() {
    let directory = TempDir::new().expect("isolated database");
    let (owner_layout, store, guard) = original_store(&directory).await;
    drop(RetiredDatabase::retire(&store, guard));
    // Independent pool cleanup cannot acknowledge the cancelled handoff.
    store.pool.close().await;
    drop(store);
    assert!(CognitiveStoreOpenGuard::acquire_exclusive(&owner_layout.cognitive_root()).is_err());
    assert!(CognitiveStore::open(&owner_layout).await.is_err());
}

#[tokio::test]
async fn actual_native_unknown_retains_recovery_fence_after_disposal_and_join() {
    let directory = TempDir::new().expect("isolated database");
    let (owner_layout, store, guard) = original_store(&directory).await;
    sqlx::raw_sql("CREATE TRIGGER handoff_force_rollback BEFORE INSERT ON cognitive_local_events BEGIN SELECT RAISE(ROLLBACK, 'native handoff rollback'); END;")
        .execute(&store.pool).await.expect("actual SQLite rollback trigger");
    let retired = RetiredDatabase::retire(&store, guard)
        .await
        .expect("acknowledged old owner retirement");
    drop(store);
    let mut worker = Worker::start(settings(), retired)
        .expect("native owner thread")
        .await
        .expect("actual native durable open");
    let mut transaction = worker.begin().await.expect("native transaction");
    let zero = "0".repeat(64);
    let bindings = vec![
        OwnedBind::Text("handoff-lease".to_owned()),
        OwnedBind::Integer(1),
        OwnedBind::Text("handoff-event".to_owned()),
        OwnedBind::Text("handoff-occurrence".to_owned()),
        OwnedBind::Text(agent_id(/*suffix*/ 228).as_str().to_owned()),
        OwnedBind::Integer(1),
        OwnedBind::Text("handoff-fence".to_owned()),
        OwnedBind::Text("reconcile_committed".to_owned()),
        OwnedBind::Text("{}".to_owned()),
        OwnedBind::Text(zero.clone()),
        OwnedBind::Text(zero.clone()),
        OwnedBind::Text(zero),
        OwnedBind::Integer(100),
    ];
    transaction
        .prepare(Statement::InsertEvent, bindings)
        .await
        .expect("actual INSERT prepare");
    let unknown = transaction
        .step()
        .await
        .expect("actual rollback observation");
    let unknown = unknown
        .effect()
        .and_then(|effect| effect.result.as_ref())
        .expect("complete unknown state");
    assert_eq!((unknown.acknowledgement_event, unknown.state[7]), (25, 5));
    let disposed = transaction
        .dispose_quarantine()
        .await
        .expect("physical disposal");
    let disposed = disposed
        .effect()
        .and_then(|effect| effect.result.as_ref())
        .expect("complete disposed state");
    assert_eq!(
        (
            disposed.acknowledgement_event,
            disposed.state[7],
            disposed.connection_slot_live,
            disposed.statement_slot_live
        ),
        (26, 5, 0, 0)
    );
    drop(transaction);
    let observer = worker.join();
    observer.inspect(|joined| {
        assert!(joined.joined);
        assert_eq!(
            joined.owner.as_ref().expect("retained owner").disposition,
            ExitDisposition::Retained(RetainedReason::UnresolvedTransaction)
        );
    });
    assert!(CognitiveStoreOpenGuard::acquire_exclusive(&owner_layout.cognitive_root()).is_err());
    assert!(CognitiveStore::open(&owner_layout).await.is_err());
}
