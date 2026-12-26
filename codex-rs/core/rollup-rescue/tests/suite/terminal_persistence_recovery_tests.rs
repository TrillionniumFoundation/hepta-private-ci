use codex_core::RecoverTurnRequest;
use codex_core::StartIfIdleSubmission;
use codex_core::TurnInputRequest;
use codex_features::Feature;
use codex_protocol::ThreadId;
use codex_protocol::protocol::EventMsg;
use codex_protocol::protocol::Op;
use codex_protocol::protocol::ThreadHistoryMode;
use codex_protocol::protocol::ThreadSettingsOverrides;
use codex_protocol::protocol::TurnRecoveryCandidateState;
use codex_protocol::user_input::UserInput;
use codex_rollout::RolloutItem;
use codex_rollout::RolloutRecorder;
use codex_thread_store as store;
use core_test_support::responses;
use core_test_support::streaming_sse::StreamingSseChunk;
use core_test_support::streaming_sse::start_streaming_sse_server_with_response_header_gates;
use core_test_support::test_codex::test_codex;
use core_test_support::wait_for_event_match;
use pretty_assertions::assert_eq;
use std::any::Any;
use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::time::Duration;
use tokio::sync::Notify;
use tokio::sync::Semaphore;
use tokio::sync::oneshot;
use tokio::time::timeout;

struct TerminalPersistenceGate {
    interruptions: AtomicUsize,
    entered: Notify,
    release: Semaphore,
    completed_flushes: AtomicUsize,
}

struct TerminalFlushStore {
    inner: Arc<dyn store::ThreadStore>,
    gate: Arc<TerminalPersistenceGate>,
}

// Keep every store operation on the configured persistent implementation. The
// fixture only delays the first interruption's actual flush, never substitutes
// an in-memory writer or constructs a cleanup witness itself.
macro_rules! delegate_store {
    ($(fn $name:ident($($arg:ident: $ty:ty),*) -> $result:ty;)*) => {
        $(fn $name(&self, $($arg: $ty),*) -> $result {
            self.inner.$name($($arg),*)
        })*
    };
}

impl store::ThreadStore for TerminalFlushStore {
    fn as_any(&self) -> &dyn Any {
        self.inner.as_any()
    }

    delegate_store! {
        fn default_history_mode() -> ThreadHistoryMode;
        fn create_thread(params: store::CreateThreadParams) -> store::ThreadStoreFuture<'_, ()>;
        fn stage_pending_thread_metadata(_thread_id: ThreadId, _patch: store::ThreadMetadataPatch) -> store::ThreadStoreFuture<'_, ()>;
        fn remove_pending_thread_metadata(_thread_id: ThreadId) -> store::ThreadStoreFuture<'_, ()>;
        fn resume_thread(params: store::ResumeThreadParams) -> store::ThreadStoreFuture<'_, ()>;
        fn is_thread_hard_delete_fenced(thread_id: ThreadId) -> store::ThreadStoreFuture<'_, bool>;
        fn supports_durable_hard_delete_fencing() -> bool;
        fn persist_thread(thread_id: ThreadId, context: store::PersistContext) -> store::ThreadStoreFuture<'_, ()>;
        fn shutdown_thread(thread_id: ThreadId) -> store::ThreadStoreFuture<'_, ()>;
        fn discard_thread(thread_id: ThreadId) -> store::ThreadStoreFuture<'_, ()>;
        fn load_history(params: store::LoadThreadHistoryParams) -> store::ThreadStoreFuture<'_, store::StoredThreadHistory>;
        fn load_latest_model_context(_params: store::LoadThreadHistoryParams) -> store::ThreadStoreFuture<'_, store::StoredModelContext>;
        fn prepare_fork(_params: store::PrepareForkParams) -> store::ThreadStoreFuture<'_, store::PreparedFork>;
        fn revert_thread(_params: store::RevertThreadParams) -> store::ThreadStoreFuture<'_, ()>;
        fn read_thread(params: store::ReadThreadParams) -> store::ThreadStoreFuture<'_, store::StoredThread>;
        fn read_thread_by_rollout_path(params: store::ReadThreadByRolloutPathParams) -> store::ThreadStoreFuture<'_, store::StoredThread>;
        fn list_threads(params: store::ListThreadsParams) -> store::ThreadStoreFuture<'_, store::ThreadPage>;
        fn supports_thread_sections() -> bool;
        fn list_thread_sections(_params: store::ListThreadSectionsParams) -> store::ThreadStoreFuture<'_, store::StoredThreadSectionsPage>;
        fn create_thread_section(_params: store::CreateThreadSectionParams) -> store::ThreadStoreFuture<'_, store::StoredThreadSection>;
        fn rename_thread_section(_params: store::RenameThreadSectionParams) -> store::ThreadStoreFuture<'_, Option<store::StoredThreadSection>>;
        fn delete_thread_section(_params: store::DeleteThreadSectionParams) -> store::ThreadStoreFuture<'_, bool>;
        fn supports_projects() -> bool;
        fn list_projects(_params: store::ListProjectsParams) -> store::ThreadStoreFuture<'_, store::StoredProjectsPage>;
        fn read_project(_project_id: String) -> store::ThreadStoreFuture<'_, Option<store::StoredProject>>;
        fn create_project(_params: store::CreateProjectParams) -> store::ThreadStoreFuture<'_, store::CreatedProject>;
        fn update_project(_params: store::UpdateProjectParams) -> store::ThreadStoreFuture<'_, Option<store::UpdatedProject>>;
        fn move_project(_params: store::MoveProjectParams) -> store::ThreadStoreFuture<'_, Option<store::ProjectMoveOutcome>>;
        fn delete_project(_project_id: String) -> store::ThreadStoreFuture<'_, Option<store::DeletedProject>>;
        fn supports_paginated_history_lists() -> bool;
        fn search_threads(_params: store::SearchThreadsParams) -> store::ThreadStoreFuture<'_, store::ThreadSearchPage>;
        fn search_thread_occurrences(_params: store::SearchThreadOccurrencesParams) -> store::ThreadStoreFuture<'_, store::ThreadOccurrenceSearchPage>;
        fn list_turns(_params: store::ListTurnsParams) -> store::ThreadStoreFuture<'_, store::TurnPage>;
        fn list_items(_params: store::ListItemsParams) -> store::ThreadStoreFuture<'_, store::ItemPage>;
        fn update_thread_metadata(params: store::UpdateThreadMetadataParams) -> store::ThreadStoreFuture<'_, Option<store::StoredThread>>;
        fn move_thread_to_section(_params: store::MoveThreadToSectionParams) -> store::ThreadStoreFuture<'_, ()>;
        fn archive_thread(params: store::ArchiveThreadParams) -> store::ThreadStoreFuture<'_, ()>;
        fn archive_threads(params: store::ArchiveThreadsParams) -> store::ThreadStoreFuture<'_, Vec<ThreadId>>;
        fn unarchive_thread(params: store::ArchiveThreadParams) -> store::ThreadStoreFuture<'_, store::StoredThread>;
        fn delete_thread(params: store::DeleteThreadParams) -> store::ThreadStoreFuture<'_, ()>;
        fn delete_threads(params: store::DeleteThreadsParams) -> store::ThreadStoreFuture<'_, ()>;
    }

    fn append_items(
        &self,
        params: store::AppendThreadItemsParams,
    ) -> store::ThreadStoreFuture<'_, ()> {
        Box::pin(async move {
            let interruption = params
                .items
                .iter()
                .any(|item| matches!(item, RolloutItem::EventMsg(EventMsg::TurnAborted(_))));
            self.inner.append_items(params).await?;
            if interruption {
                self.gate.interruptions.fetch_add(1, Ordering::AcqRel);
            }
            Ok(())
        })
    }

    fn flush_thread(&self, thread_id: ThreadId) -> store::ThreadStoreFuture<'_, ()> {
        Box::pin(async move {
            if self.gate.interruptions.load(Ordering::Acquire) == 1 {
                self.gate.entered.notify_one();
                // Closing the semaphore releases every flush already waiting and
                // prevents a concurrent later flush from missing the release.
                let _ = self.gate.release.acquire().await;
                self.inner.flush_thread(thread_id).await?;
                self.gate.completed_flushes.fetch_add(1, Ordering::AcqRel);
                Ok(())
            } else {
                self.inner.flush_thread(thread_id).await
            }
        })
    }
}

fn recovery_request(turn_id: &str, expected_epoch: u64) -> RecoverTurnRequest {
    RecoverTurnRequest {
        turn_id: turn_id.into(),
        expected_epoch,
        thread_settings: ThreadSettingsOverrides::default(),
        trace: None,
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn recovery_waits_for_real_terminal_persistence_and_rejects_a_later_epoch()
-> anyhow::Result<()> {
    let (first_release, first_gate) = oneshot::channel();
    let (second_release, second_gate) = oneshot::channel();
    let (server, _completions) = start_streaming_sse_server_with_response_header_gates(
        ["first", "second", "complete"]
            .into_iter()
            .map(|id| {
                vec![StreamingSseChunk {
                    gate: None,
                    body: responses::sse(vec![
                        responses::ev_response_created(id),
                        responses::ev_completed(id),
                    ]),
                }]
            })
            .collect(),
        vec![Some(first_gate), Some(second_gate), None],
    )
    .await;
    let gate = Arc::new(TerminalPersistenceGate {
        interruptions: AtomicUsize::new(0),
        entered: Notify::new(),
        release: Semaphore::new(0),
        completed_flushes: AtomicUsize::new(0),
    });
    let store_gate = Arc::clone(&gate);
    let test = test_codex()
        .with_config(|config| {
            config
                .features
                .enable(Feature::HeptaTurnRecovery)
                .expect("enable recovery for the persistent fixture");
        })
        .with_thread_store_wrapper(move |inner| {
            assert!(inner.as_any().is::<store::LocalThreadStore>());
            Arc::new(TerminalFlushStore {
                inner,
                gate: Arc::clone(&store_gate),
            })
        })
        .build_with_streaming_server(&server)
        .await?;
    let input = "persist this original input exactly once";
    let started = test
        .codex
        .start_turn_if_idle(TurnInputRequest::user_input(vec![UserInput::Text {
            text: input.into(),
            text_elements: Vec::new(),
        }]))
        .await?;
    let StartIfIdleSubmission::Started { turn_id } = started else {
        panic!("persistent fixture turn must start: {started:?}");
    };
    timeout(Duration::from_secs(5), server.wait_for_request_count(1)).await?;
    let rollout_path = test.codex.rollout_path().expect("real local rollout");
    let (items, _, parse_errors) = RolloutRecorder::load_rollout_items(&rollout_path).await?;
    assert_eq!(parse_errors, 0);
    assert!(items.iter().any(|item| matches!(
        item,
        RolloutItem::EventMsg(EventMsg::TurnRecoveryCandidate(marker))
            if marker.turn_id == turn_id && marker.state == TurnRecoveryCandidateState::Ready
    )));

    test.codex.submit(Op::Interrupt).await?;
    timeout(Duration::from_secs(5), gate.entered.notified()).await?;
    assert!(test.codex.pending_turn_cleanup().is_some());
    assert_eq!(gate.completed_flushes.load(Ordering::Acquire), 0);
    assert_eq!(test.codex.recovery_epoch_if_idle(&turn_id).await, None);
    let original = test.codex.recovery_epoch_after_interruption(&turn_id);
    let stale = test.codex.recovery_epoch_after_interruption(&turn_id);
    tokio::pin!(original, stale);
    assert!(
        timeout(Duration::from_millis(30), original.as_mut())
            .await
            .is_err()
    );
    assert!(
        timeout(Duration::from_millis(30), stale.as_mut())
            .await
            .is_err()
    );
    // Full public delivery also waits for this real durability fence. Cancelling
    // the observer must retain the queued terminal event for the next observer.
    assert!(
        timeout(
            Duration::from_millis(30),
            wait_for_event_match(test.codex.as_ref(), |event| {
                matches!(event, EventMsg::TurnAborted(_)).then_some(())
            }),
        )
        .await
        .is_err()
    );
    // The interrupt owns the ordered submission loop until this flush returns.
    // Query the recovery fence directly instead of enqueueing a new turn behind it.
    assert_eq!(server.requests().await.len(), 1);
    gate.release.close();
    let original_epoch = timeout(Duration::from_secs(5), original.as_mut())
        .await?
        .expect("the exact interrupted terminalizer must publish recovery authority");
    assert!(gate.completed_flushes.load(Ordering::Acquire) > 0);
    let interrupted = timeout(
        Duration::from_secs(5),
        wait_for_event_match(test.codex.as_ref(), |event| match event {
            EventMsg::TurnAborted(event) => Some(event.turn_id.clone()),
            _ => None,
        }),
    )
    .await?;
    assert_eq!(interrupted, Some(turn_id.clone()));
    drop(first_release);
    assert_eq!(
        test.codex
            .recover_turn_if_idle(recovery_request(&turn_id, original_epoch))
            .await?,
        StartIfIdleSubmission::Started {
            turn_id: turn_id.clone(),
        }
    );
    timeout(Duration::from_secs(5), server.wait_for_request_count(2)).await?;
    test.codex.submit(Op::Interrupt).await?;
    let interrupted = timeout(
        Duration::from_secs(5),
        wait_for_event_match(test.codex.as_ref(), |event| match event {
            EventMsg::TurnAborted(event) => Some(event.turn_id.clone()),
            _ => None,
        }),
    )
    .await?;
    assert_eq!(interrupted, Some(turn_id.clone()));
    drop(second_release);
    let later_epoch = test
        .codex
        .recovery_epoch_if_idle(&turn_id)
        .await
        .expect("the second interruption has its own completed durable fence");
    assert_ne!(later_epoch, original_epoch);
    // This waiter was first polled under the original terminal fence. Even the
    // same logical turn must not let it sample a newer recovery generation.
    assert_eq!(timeout(Duration::from_secs(5), stale.as_mut()).await?, None);
    assert_eq!(
        test.codex
            .recover_turn_if_idle(recovery_request(&turn_id, later_epoch))
            .await?,
        StartIfIdleSubmission::Started {
            turn_id: turn_id.clone(),
        }
    );
    let completed = timeout(
        Duration::from_secs(5),
        wait_for_event_match(test.codex.as_ref(), |event| match event {
            EventMsg::TurnComplete(event) => Some(event.turn_id.clone()),
            _ => None,
        }),
    )
    .await?;
    assert_eq!(completed, turn_id);
    let requests = server.requests().await;
    assert_eq!(requests.len(), 3);
    for request in requests {
        assert_eq!(String::from_utf8_lossy(&request).matches(input).count(), 1);
    }
    let (items, _, parse_errors) = RolloutRecorder::load_rollout_items(&rollout_path).await?;
    assert_eq!(parse_errors, 0);
    assert_eq!(
        items
            .iter()
            .filter(|item| matches!(item, RolloutItem::EventMsg(EventMsg::UserMessage(event)) if event.message == input))
            .count(),
        1
    );
    assert_eq!(
        items
            .iter()
            .filter(|item| matches!(item, RolloutItem::EventMsg(EventMsg::TurnAborted(event)) if event.turn_id.as_ref() == Some(&turn_id)))
            .count(),
        2
    );
    server.shutdown().await;
    Ok(())
}
