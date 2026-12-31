use anyhow::Result;
use codex_core::config::RolloutBudgetConfig;
use codex_features::Feature;
use codex_protocol::protocol::CodexErrorInfo;
use codex_protocol::protocol::ErrorEvent;
use codex_protocol::protocol::EventMsg;
use codex_protocol::protocol::Op;
use codex_protocol::protocol::TokenUsage;
use core_test_support::responses::ev_assistant_message;
use core_test_support::responses::ev_completed;
use core_test_support::responses::ev_completed_with_tokens;
use core_test_support::responses::mount_sse_sequence;
use core_test_support::responses::sse;
use core_test_support::responses::start_mock_server;
use core_test_support::skip_if_no_network;
use core_test_support::test_codex::test_codex;
use pretty_assertions::assert_eq;
use serde_json::json;
use std::time::Duration;
use test_case::test_case;
use tokio::time::timeout;

#[derive(Clone, Copy, PartialEq, Eq)]
enum Usage {
    Tokens,
    ProviderUnits,
    Missing,
    Exhausted,
    Invalid,
    BeforeCompleted,
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum Outcome {
    Success,
    ShapeError,
    BudgetError,
    StreamError,
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
#[test_case(0, Usage::Tokens, 70, Outcome::ShapeError ; "zero compactions still charge")]
#[test_case(2, Usage::ProviderUnits, 60, Outcome::ShapeError ; "two compactions still charge")]
#[test_case(1, Usage::Tokens, 70, Outcome::Success ; "accepted output charges once")]
#[test_case(0, Usage::Missing, 100, Outcome::ShapeError ; "missing usage rejected shape")]
#[test_case(1, Usage::Missing, 100, Outcome::Success ; "missing usage accepted shape")]
#[test_case(1, Usage::Exhausted, 0, Outcome::BudgetError ; "budget prevents history install")]
#[test_case(0, Usage::Exhausted, 0, Outcome::ShapeError ; "shape remains primary when exhausted")]
#[test_case(0, Usage::Invalid, 100, Outcome::ShapeError ; "shape remains primary for invalid units")]
#[test_case(1, Usage::BeforeCompleted, 100, Outcome::StreamError ; "incomplete stream has no charge")]
async fn completed_compaction_preserves_usage_and_shape(
    compaction_count: usize,
    usage: Usage,
    remaining: i64,
    outcome: Outcome,
) -> Result<()> {
    skip_if_no_network!(Ok(()));

    let server = start_mock_server().await;
    let expected_usage = match usage {
        Usage::Missing | Usage::BeforeCompleted => None,
        Usage::Tokens | Usage::ProviderUnits | Usage::Exhausted | Usage::Invalid => {
            Some(TokenUsage {
                input_tokens: 30,
                total_tokens: 30,
                codex_rollout_budget_units: match usage {
                    Usage::ProviderUnits => Some(40.into()),
                    Usage::Exhausted => Some(100.into()),
                    Usage::Invalid => Some((-1).into()),
                    Usage::Tokens | Usage::Missing | Usage::BeforeCompleted => None,
                },
                ..Default::default()
            })
        }
    };
    let mut events = vec![ev_assistant_message("ignored", "do not install this reply")];
    for index in 0..compaction_count {
        events.push(json!({
            "type": "response.output_item.done",
            "item": {
                "type": "compaction",
                "encrypted_content": format!("summary-{index}"),
            }
        }));
    }
    if usage != Usage::BeforeCompleted {
        let mut completed = ev_completed_with_tokens("budget-compact", /*total_tokens*/ 30);
        if let Some(usage) = &expected_usage {
            completed["response"]["usage"]["codex_rollout_budget_units"] =
                json!(usage.codex_rollout_budget_units);
        } else {
            completed["response"].as_object_mut().unwrap().remove("usage");
        }
        events.push(completed);
    }
    let responses = mount_sse_sequence(
        &server,
        vec![sse(events), sse(vec![ev_completed("observe-budget")])],
    )
    .await;
    let test = test_codex()
        .with_config(|config| {
            config
                .features
                .enable(Feature::RemoteCompactionV2)
                .expect("remote v2 feature");
            config.model_provider.stream_max_retries = Some(0);
            config.rollout_budget = Some(RolloutBudgetConfig {
                limit_tokens: 100,
                reminder_at_remaining_tokens: vec![75, 50, 25],
                sampling_token_weight: 1.0,
                prefill_token_weight: 1.0,
            });
        })
        .build_with_auto_env(&server)
        .await?;
    assert!(!test.config.features.enabled(Feature::TokenBudget));

    test.codex.submit(Op::Compact).await?;
    let observed = timeout(Duration::from_secs(/*secs*/ 10), async {
        let mut events = Vec::new();
        loop {
            let event = test.codex.next_event().await?;
            let done = matches!(&event.msg, EventMsg::TurnComplete(_));
            events.push(event.msg);
            if done {
                return Ok::<_, anyhow::Error>(events);
            }
        }
    })
    .await??;
    let raw = observed
        .iter()
        .filter_map(|event| match event {
            EventMsg::RawResponseCompleted(event) => {
                Some((event.response_id.clone(), event.token_usage.clone()))
            }
            _ => None,
        })
        .collect::<Vec<_>>();
    assert_eq!(
        raw,
        if usage == Usage::BeforeCompleted {
            Vec::new()
        } else {
            vec![("budget-compact".to_string(), expected_usage)]
        }
    );
    let errors = observed
        .iter()
        .filter_map(|event| match event {
            EventMsg::Error(error) => Some(error.clone()),
            _ => None,
        })
        .collect::<Vec<_>>();
    match outcome {
        Outcome::Success => assert_eq!(errors, Vec::new()),
        Outcome::ShapeError => assert_eq!(
            errors,
            vec![ErrorEvent {
                message: format!(
                    "Error running remote compact task: Fatal error: remote compaction v2 expected exactly one compaction output item, got {compaction_count} from {} output items",
                    compaction_count + 1
                ),
                codex_error_info: Some(CodexErrorInfo::Other),
            }]
        ),
        Outcome::BudgetError => assert_eq!(
            errors,
            vec![ErrorEvent {
                message: "Error running remote compact task: shared rollout token budget exhausted"
                    .to_string(),
                codex_error_info: Some(CodexErrorInfo::SessionBudgetExceeded),
            }]
        ),
        Outcome::StreamError => {
            assert_eq!(errors.len(), 1);
            assert!(errors[0].message.contains("response.completed"));
        }
    }
    assert_eq!(responses.requests().len(), 1, "compaction must not retry");

    // A real next model request exposes the shared budget without a copied
    // accounting model or a test-only accessor. It also exposes installed history.
    test.submit_turn("observe the budget after compaction").await?;
    let requests = responses.requests();
    assert_eq!(requests.len(), 2);
    let reminders = requests[1]
        .message_input_texts("developer")
        .into_iter()
        .filter(|text| text.starts_with("<rollout_budget>"))
        .collect::<Vec<_>>();
    assert_eq!(
        reminders.last(),
        Some(&format!(
            "<rollout_budget>\nYou have {remaining} weighted tokens left in the shared session token budget.\n</rollout_budget>"
        ))
    );
    let installed = requests[1]
        .inputs_of_type("compaction")
        .into_iter()
        .map(|item| item["encrypted_content"].as_str().unwrap().to_string())
        .collect::<Vec<_>>();
    assert_eq!(
        installed,
        if outcome == Outcome::Success {
            vec!["summary-0".to_string()]
        } else {
            Vec::new()
        }
    );
    Ok(())
}
