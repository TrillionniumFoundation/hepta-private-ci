use super::user_message_request;
use codex_core::NotSubmittedReason;
use codex_core::StartIfIdleSubmission;
use codex_core::config::Config;
use codex_extension_api::ExtensionFuture;
use codex_extension_api::ExtensionRegistryBuilder;
use codex_extension_api::ThreadIdleCause;
use codex_extension_api::ThreadIdleInput;
use codex_extension_api::ThreadLifecycleContributor;
use codex_protocol::protocol::EventMsg;
use core_test_support::responses;
use core_test_support::test_codex::test_codex;
use core_test_support::wait_for_event;
use pretty_assertions::assert_eq;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use std::time::Duration;
use tokio::sync::Notify;
use tokio::time::timeout;

struct FirstCompletionGate {
    entered: Arc<Notify>,
    release: Arc<Notify>,
    completed_once: AtomicBool,
}

impl ThreadLifecycleContributor<Config> for FirstCompletionGate {
    fn on_thread_idle<'a>(&'a self, input: ThreadIdleInput<'a>) -> ExtensionFuture<'a, ()> {
        Box::pin(async move {
            if input.cause == ThreadIdleCause::Completed
                && !self.completed_once.swap(true, Ordering::SeqCst)
            {
                self.entered.notify_one();
                self.release.notified().await;
            }
        })
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn ordinary_start_if_idle_returns_not_idle_during_terminalization() -> anyhow::Result<()> {
    const FIRST_INPUT: &str = "first ordinary input";
    const DECLINED_INPUT: &str = "declined during normal completion";
    const NEXT_INPUT: &str = "next ordinary input after completion";

    let server = responses::start_mock_server().await;
    let first_response = responses::mount_sse_once(
        &server,
        responses::sse(vec![
            responses::ev_response_created("ordinary-first"),
            responses::ev_assistant_message("ordinary-first-message", "first response"),
            responses::ev_completed("ordinary-first"),
        ]),
    )
    .await;
    let entered = Arc::new(Notify::new());
    let release = Arc::new(Notify::new());
    let mut extensions = ExtensionRegistryBuilder::<Config>::new();
    extensions.thread_lifecycle_contributor(Arc::new(FirstCompletionGate {
        entered: Arc::clone(&entered),
        release: Arc::clone(&release),
        completed_once: AtomicBool::new(false),
    }));
    let test = test_codex()
        .with_extensions(Arc::new(extensions.build()))
        .build_with_auto_env(&server)
        .await?;
    let codex = &test.codex;
    let first = codex
        .start_turn_if_idle(user_message_request(FIRST_INPUT))
        .await?;
    let StartIfIdleSubmission::Started { turn_id } = first else {
        panic!("the first ordinary submission must start: {first:?}");
    };
    timeout(Duration::from_secs(10), entered.notified())
        .await
        .expect("normal completion must reach the lifecycle callback");
    let completion = codex.pending_normal_turn_finish_completion(&turn_id);
    let observed_finish_owner = completion.is_some();
    let declined = timeout(
        Duration::from_secs(10),
        codex.start_turn_if_idle(user_message_request(DECLINED_INPUT)),
    )
    .await;

    // Release and observe the real finish owner even if the submission returned
    // an error, so a failing assertion cannot leave this fixture blocked.
    release.notify_one();
    if let Some(completion) = completion {
        timeout(Duration::from_secs(10), completion)
            .await
            .expect("the normal finish owner must retire after its callback");
    }
    wait_for_event(
        codex,
        |event| matches!(event, EventMsg::TurnComplete(completed) if completed.turn_id == turn_id),
    )
    .await;
    assert!(observed_finish_owner);
    assert_eq!(
        declined
            .expect("the ordinary idle check must return within its budget")
            .expect("ordinary StartIfIdle must return a typed non-submission"),
        StartIfIdleSubmission::NotSubmitted {
            reason: NotSubmittedReason::NotIdle,
        }
    );
    assert_eq!(first_response.requests().len(), 1);

    let next_response = responses::mount_sse_once(
        &server,
        responses::sse(vec![
            responses::ev_response_created("ordinary-next"),
            responses::ev_assistant_message("ordinary-next-message", "next response"),
            responses::ev_completed("ordinary-next"),
        ]),
    )
    .await;
    let next = codex
        .start_turn_if_idle(user_message_request(NEXT_INPUT))
        .await?;
    assert!(matches!(next, StartIfIdleSubmission::Started { .. }));
    wait_for_event(codex, |event| matches!(event, EventMsg::TurnComplete(_))).await;

    let request = next_response.single_request();
    let input = serde_json::to_string(&request.input())?;
    assert!(input.contains(FIRST_INPUT));
    assert!(input.contains(NEXT_INPUT));
    assert!(!input.contains(DECLINED_INPUT));
    let all_requests = server.received_requests().await.expect("request recording");
    assert_eq!(
        all_requests
            .iter()
            .filter(|request| request.url.path() == "/v1/responses")
            .count(),
        2
    );
    test.shutdown_and_wait().await?;
    Ok(())
}
