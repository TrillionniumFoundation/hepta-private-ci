use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::time::Duration;

use codex_config::types::Personality;
use codex_core::NotSubmittedReason;
use codex_core::StartIfIdleSubmission;
use codex_core::TurnInputRequest;
use codex_core::config::Config;
use codex_extension_api::ExtensionFuture;
use codex_extension_api::ExtensionRegistryBuilder;
use codex_extension_api::ThreadIdleInput;
use codex_extension_api::ThreadLifecycleContributor;
use codex_features::Feature;
use codex_protocol::error::CodexErrorDetails;
use codex_protocol::protocol::EventMsg;
use codex_protocol::protocol::Op;
use codex_protocol::protocol::ThreadSettingsOverrides;
use codex_protocol::turn_input::TurnInput;
use codex_protocol::user_input::UserInput;
use core_test_support::responses;
use core_test_support::test_codex::test_codex;
use core_test_support::wait_for_event_match;
use pretty_assertions::assert_eq;
use tokio::sync::Notify;

#[derive(Default)]
struct FirstIdleGate {
    entered: Notify,
    release: Notify,
    calls: AtomicUsize,
}

impl ThreadLifecycleContributor<Config> for FirstIdleGate {
    fn on_thread_idle<'a>(&'a self, _input: ThreadIdleInput<'a>) -> ExtensionFuture<'a, ()> {
        Box::pin(async move {
            if self.calls.fetch_add(1, Ordering::AcqRel) == 0 {
                self.entered.notify_one();
                self.release.notified().await;
            }
        })
    }
}

fn request(text: &str) -> TurnInputRequest {
    TurnInputRequest::user_input(vec![UserInput::Text {
        text: text.to_owned(),
        text_elements: Vec::new(),
    }])
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn public_completion_survives_cancel_and_waits_for_real_idle_cleanup() -> anyhow::Result<()> {
    let server = responses::start_mock_server().await;
    let responses = responses::mount_sse_sequence(
        &server,
        vec![
            responses::sse_completed("first"),
            responses::sse_completed("second"),
        ],
    )
    .await;
    let gate = Arc::new(FirstIdleGate::default());
    let mut extensions = ExtensionRegistryBuilder::new();
    extensions.thread_lifecycle_contributor(gate.clone());
    let test = test_codex()
        .with_extensions(Arc::new(extensions.build()))
        .build_with_auto_env(&server)
        .await?;
    let first = test
        .codex
        .start_turn_if_idle(request("first"))
        .await
        .expect("initial start-if-idle admission should return a routing result");
    let StartIfIdleSubmission::Started { turn_id: first_id } = first else {
        panic!("initial turn must be admitted: {first:?}");
    };
    tokio::time::timeout(Duration::from_secs(5), gate.entered.notified())
        .await
        .expect("first idle callback must enter within the original five-second deadline");
    assert!(test.codex.pending_turn_cleanup().is_some());
    assert!(
        tokio::time::timeout(
            Duration::from_millis(30),
            wait_for_event_match(test.codex.as_ref(), |event| {
                matches!(event, EventMsg::TurnComplete(_)).then_some(())
            }),
        )
        .await
        .is_err()
    );
    assert_eq!(
        test.codex
            .start_turn_if_idle(request("too early"))
            .await
            .expect("admission during gated cleanup should return a routing result"),
        StartIfIdleSubmission::NotSubmitted {
            reason: NotSubmittedReason::NotIdle,
        },
    );
    let persisted_request = TurnInputRequest::new(TurnInput::UserInput {
        content: vec![UserInput::Text {
            text: "too early persisted".to_string(),
            text_elements: Vec::new(),
        }],
        client_id: Some("fenced-persisted-input".to_string()),
    });
    assert_eq!(
        test.codex
            .start_turn_if_idle_and_wait_for_persisted_admission(persisted_request)
            .await
            .expect("persisted idle admission should return a routing result"),
        StartIfIdleSubmission::NotSubmitted {
            reason: NotSubmittedReason::NotIdle,
        },
    );
    let error = test
        .codex
        .start_or_steer_turn(request("fenced start or steer"))
        .await
        .expect_err("start-or-steer must still reject the terminalization fence");
    let CodexErrorDetails::InvalidRequest(message) = error.details() else {
        panic!("start-or-steer must preserve the fence error: {error:?}");
    };
    assert_eq!(
        message,
        "turn start is fenced while the session is terminalizing"
    );
    gate.release.notify_one();
    let completed = wait_for_event_match(test.codex.as_ref(), |event| match event {
        EventMsg::TurnComplete(event) => Some(event.turn_id.clone()),
        _ => None,
    })
    .await;
    assert_eq!(completed, first_id);
    let next = test
        .codex
        .start_turn_if_idle(request("second"))
        .await
        .expect("admission after public completion should return a routing result");
    let StartIfIdleSubmission::Started { turn_id: next_id } = next else {
        panic!("public completion must leave normal admission ready: {next:?}");
    };
    let completed = wait_for_event_match(test.codex.as_ref(), |event| match event {
        EventMsg::TurnComplete(event) => Some(event.turn_id.clone()),
        _ => None,
    })
    .await;
    assert_eq!(completed, next_id);
    assert_eq!(gate.calls.load(Ordering::Acquire), 2);
    assert_eq!(responses.requests().len(), 2);
    Ok(())
}

enum SettingsSubmissionPath {
    Plain,
    WithTrace,
}

async fn settings_apply_after_public_completion(
    path: SettingsSubmissionPath,
) -> anyhow::Result<()> {
    let server = responses::start_mock_server().await;
    let response =
        responses::mount_sse_once(&server, responses::sse_completed("settings-turn")).await;
    let gate = Arc::new(FirstIdleGate::default());
    let mut extensions = ExtensionRegistryBuilder::new();
    extensions.thread_lifecycle_contributor(gate.clone());
    let test = test_codex()
        .with_config(|config| {
            config.personality = None;
            config
                .features
                .enable(Feature::Personality)
                .expect("enable personality updates");
        })
        .with_extensions(Arc::new(extensions.build()))
        .build_with_auto_env(&server)
        .await?;
    let started = test
        .codex
        .start_turn_if_idle(request("finish before updating settings"))
        .await?;
    let StartIfIdleSubmission::Started { turn_id } = started else {
        panic!("settings fixture turn must be admitted: {started:?}");
    };
    tokio::time::timeout(Duration::from_secs(5), gate.entered.notified())
        .await
        .expect("the real idle callback must enter within five seconds");
    assert!(test.codex.pending_turn_cleanup().is_some());

    // Current public completion owns the cleanup wait. A caller cannot observe completion
    // first and then submit settings into a still-running idle callback.
    assert!(
        tokio::time::timeout(
            Duration::from_millis(30),
            wait_for_event_match(test.codex.as_ref(), |event| {
                matches!(event, EventMsg::TurnComplete(_)).then_some(())
            }),
        )
        .await
        .is_err()
    );
    gate.release.notify_one();
    let completed = tokio::time::timeout(
        Duration::from_secs(10),
        wait_for_event_match(test.codex.as_ref(), |event| match event {
            EventMsg::TurnComplete(event) => Some(event.turn_id.clone()),
            _ => None,
        }),
    )
    .await
    .expect("public completion follows real idle cleanup");
    assert_eq!(completed, turn_id);
    assert!(test.codex.pending_turn_cleanup().is_none());

    let op = Op::ThreadSettings {
        thread_settings: ThreadSettingsOverrides {
            personality: Some(Personality::Friendly),
            ..Default::default()
        },
    };
    let submission_id = tokio::time::timeout(Duration::from_secs(10), async {
        match path {
            SettingsSubmissionPath::Plain => test.codex.submit(op).await,
            SettingsSubmissionPath::WithTrace => {
                test.codex.submit_with_trace(op, /*trace*/ None).await
            }
        }
    })
    .await
    .expect("settings submission remains within the original ten-second bound")?;
    let applied = tokio::time::timeout(Duration::from_secs(10), async {
        loop {
            let event = test.codex.next_event().await.expect("settings event");
            if event.id == submission_id {
                let EventMsg::ThreadSettingsApplied(applied) = event.msg else {
                    panic!("settings were not applied after cleanup: {:?}", event.msg);
                };
                break applied;
            }
        }
    })
    .await
    .expect("settings update finishes within the original ten-second bound");
    assert_eq!(
        applied.thread_settings.personality,
        Some(Personality::Friendly)
    );
    assert_eq!(
        test.codex.config_snapshot().await.personality,
        Some(Personality::Friendly)
    );
    assert_eq!(response.requests().len(), 1);
    Ok(())
}

#[tokio::test]
async fn plain_settings_apply_after_cleanup_and_public_completion() -> anyhow::Result<()> {
    settings_apply_after_public_completion(SettingsSubmissionPath::Plain).await
}

#[tokio::test]
async fn traced_settings_apply_after_cleanup_and_public_completion() -> anyhow::Result<()> {
    settings_apply_after_public_completion(SettingsSubmissionPath::WithTrace).await
}
