use super::make_session_and_context_with_auth_and_config_and_rx;
use crate::config::RolloutBudgetConfig;
use crate::tasks::CompactTask;
use crate::tasks::SessionTask;
use codex_features::Feature;
use codex_login::CodexAuth;
use codex_protocol::items::TurnItem;
use codex_protocol::protocol::Event;
use codex_protocol::protocol::EventMsg;
use codex_protocol::protocol::WarningEvent;
use core_test_support::responses::ev_completed_with_tokens;
use core_test_support::responses::mount_sse_once;
use core_test_support::responses::sse;
use core_test_support::responses::start_mock_server;
use core_test_support::skip_if_no_network;
use pretty_assertions::assert_eq;
use serde_json::json;
use std::future::Future;
use std::future::poll_fn;
use std::sync::Arc;
use std::task::Poll;
use std::time::Duration;
use tokio::time::timeout;
use tokio_util::sync::CancellationToken;

#[tokio::test]
async fn completed_usage_is_charged_before_cancellable_raw_event_delivery() {
    skip_if_no_network!();

    let server = start_mock_server().await;
    let response = mount_sse_once(
        &server,
        sse(vec![
            json!({
                "type": "response.output_item.done",
                "item": {"type": "compaction", "encrypted_content": "summary"}
            }),
            ev_completed_with_tokens("cancel-after-completed", /*total_tokens*/ 30),
        ]),
    )
    .await;
    let (mut session, turn, _original_rx) =
        make_session_and_context_with_auth_and_config_and_rx(
            CodexAuth::from_api_key("Test API Key"),
            Vec::new(),
            |config| {
                config.model_provider.base_url = Some(format!("{}/v1", server.uri()));
                config.model_provider.supports_websockets = false;
                config.model_provider.stream_max_retries = Some(0);
                config
                    .features
                    .enable(Feature::RemoteCompactionV2)
                    .expect("remote v2 feature");
            },
        )
        .await;
    assert!(!turn.config.features.enabled(Feature::TokenBudget));
    let (tx, rx) = async_channel::bounded(/*cap*/ 1);
    Arc::get_mut(&mut session)
        .expect("fixture has no other Session owner")
        .tx_event = tx.clone();
    let budget = session.services.agent_control.rollout_budget();
    budget.configure(RolloutBudgetConfig {
        limit_tokens: 100,
        reminder_at_remaining_tokens: vec![75, 50, 25],
        sampling_token_weight: 1.0,
        prefill_token_weight: 1.0,
    });
    let history_before = session
        .clone_history()
        .await
        .raw_items()
        .cloned()
        .collect::<Vec<_>>();
    let mut task = Box::pin(Arc::new(CompactTask).run(
        Arc::clone(&session),
        turn,
        Vec::new(),
        CancellationToken::new(),
    ));

    // Poll the real task ourselves, so it cannot run between observing its
    // ItemStarted and filling the one-slot delivery channel.
    timeout(Duration::from_secs(/*secs*/ 5), async {
        loop {
            tokio::select! {
                result = &mut task => panic!("compaction ended before its item: {result:?}"),
                event = rx.recv() => {
                    if matches!(
                        event.expect("session event channel").msg,
                        EventMsg::ItemStarted(event)
                            if matches!(event.item, TurnItem::ContextCompaction(_))
                    ) {
                        break;
                    }
                }
            }
        }
    })
    .await
    .expect("compaction item starts");
    let sentinel = Event {
        id: "delivery-blocker".to_string(),
        msg: EventMsg::Warning(WarningEvent {
            message: "bounded test delivery blocker".to_string(),
        }),
    };
    tx.try_send(sentinel.clone()).expect("channel is empty");

    timeout(
        Duration::from_secs(/*secs*/ 5),
        poll_fn(|cx| {
            assert!(task.as_mut().poll(cx).is_pending());
            let remaining = budget
                .pending_reminder(session.thread_id(), "cancel-observer")
                .expect("configured budget")
                .remaining_tokens;
            if remaining == 70 {
                Poll::Ready(())
            } else {
                assert_eq!(remaining, 100);
                Poll::Pending
            }
        }),
    )
    .await
    .expect("observed completion is charged while event delivery is blocked");
    drop(task);
    assert_eq!(
        serde_json::to_value(rx.try_recv().expect("sentinel remains queued"))
            .expect("serialize received event"),
        serde_json::to_value(&sentinel).expect("serialize sentinel")
    );
    assert!(matches!(rx.try_recv(), Err(async_channel::TryRecvError::Empty)));
    assert_eq!(
        budget
            .pending_reminder(session.thread_id(), "cancel-observer")
            .expect("configured budget")
            .remaining_tokens,
        70
    );
    assert_eq!(
        session.clone_history().await.raw_items().cloned().collect::<Vec<_>>(),
        history_before
    );
    assert_eq!(response.requests().len(), 1);
}
