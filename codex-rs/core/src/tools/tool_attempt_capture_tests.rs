//! Authored inputs through the real ToolCallRuntime/router/handler path. These
//! component tests do not represent a real user's provider stream or consent.
#[path = "provider_tool_binding_tests.rs"]
mod provider_binding;
use super::*;
use std::sync::atomic::AtomicUsize;
use std::time::Duration;

use codex_protocol::models::FunctionCallOutputBody;
use pretty_assertions::assert_eq;
use tokio::sync::Notify;

use crate::ToolAttemptCaptureV1;
use crate::ToolAttemptTextV1;
use crate::ToolHandlerObservationV1;
use crate::session::step_context::StepContext;
use crate::tools::context::FunctionToolOutput;
use crate::tools::context::ToolInvocation;
use crate::tools::context::ToolOutput;
use crate::tools::registry::CoreToolRuntime;
use crate::tools::registry::ToolExecutor;
use crate::tools::registry::ToolRegistry;
use crate::tools::router::ToolRouter;
use crate::turn_diff_tracker::TurnDiffTracker;

struct ActualHandler {
    tool_name: codex_tools::ToolName,
    success: bool,
    calls: Arc<AtomicUsize>,
    started: Arc<Notify>,
}

impl ToolExecutor<ToolInvocation> for ActualHandler {
    fn tool_name(&self) -> codex_tools::ToolName {
        self.tool_name.clone()
    }
    fn spec(&self) -> codex_tools::ToolSpec {
        codex_tools::ToolSpec::Function(codex_tools::ResponsesApiTool {
            name: self.tool_name.name.clone(),
            description: "Actual capture fixture".to_string(),
            strict: false,
            defer_loading: None,
            parameters: codex_tools::JsonSchema::default(),
            output_schema: None,
        })
    }
    fn handle(&self, invocation: ToolInvocation) -> codex_tools::ToolExecutorFuture<'_> {
        self.calls.fetch_add(/*val*/ 1, Ordering::SeqCst);
        Box::pin(async move {
            let ToolPayload::Function { arguments } = invocation.payload else {
                return Err(FunctionCallError::Fatal(
                    "unexpected fixture payload".into(),
                ));
            };
            if arguments == "panic" {
                panic!("actual capture fixture panic");
            }
            if arguments == "cancel" {
                self.started.notify_one();
                invocation.cancellation_token.cancelled().await;
                return Err(FunctionCallError::RespondToModel(
                    "actual cancelled handler".into(),
                ));
            }
            if arguments == "error" {
                return Err(FunctionCallError::RespondToModel(
                    "actual handler error".into(),
                ));
            }
            let output = if arguments == "large-output" {
                "y".repeat(64 * 1024 + 1)
            } else {
                arguments
            };
            Ok(
                Box::new(FunctionToolOutput::from_text(output, Some(self.success)))
                    as Box<dyn ToolOutput>,
            )
        })
    }
}
impl CoreToolRuntime for ActualHandler {
    fn waits_for_runtime_cancellation(&self) -> bool {
        true
    }
}

async fn runtime(
    capture: Option<&ToolAttemptCaptureV1>,
) -> (ToolCallRuntime, Arc<AtomicUsize>, Arc<Notify>) {
    runtime_with_policy(capture, /*policy*/ None).await
}

async fn runtime_with_policy(
    capture: Option<&ToolAttemptCaptureV1>,
    policy: Option<Arc<dyn codex_extension_api::ToolPolicyContributor>>,
) -> (ToolCallRuntime, Arc<AtomicUsize>, Arc<Notify>) {
    runtime_with_options(
        capture,
        policy,
        &[codex_tools::ToolName::plain("capture_fixture")],
        /*block_post_hook*/ None,
    )
    .await
}

async fn runtime_with_options(
    capture: Option<&ToolAttemptCaptureV1>,
    policy: Option<Arc<dyn codex_extension_api::ToolPolicyContributor>>,
    names: &[codex_tools::ToolName],
    block_post_hook: Option<bool>,
) -> (ToolCallRuntime, Arc<AtomicUsize>, Arc<Notify>) {
    let (mut session, turn) = crate::session::tests::make_session_and_context().await;
    if let Some(policy) = policy {
        let mut extensions =
            codex_extension_api::ExtensionRegistryBuilder::<crate::config::Config>::new();
        extensions.tool_policy_contributor(policy);
        session.services.extensions = Arc::new(extensions.build());
    }
    if let Some(capture) = capture {
        session
            .services
            .thread_extension_data
            .insert(capture.clone());
    }
    if let Some(block) = block_post_hook {
        install_actual_pre_and_post_hooks(&session, &turn, block);
    }
    let calls = Arc::new(AtomicUsize::new(/*v*/ 0));
    let started = Arc::new(Notify::new());
    let handlers = names.iter().map(|name| {
        Arc::new(ActualHandler {
            tool_name: name.clone(),
            success: block_post_hook.is_some(),
            calls: Arc::clone(&calls),
            started: Arc::clone(&started),
        }) as Arc<dyn CoreToolRuntime>
    });
    let router = Arc::new(ToolRouter::from_parts(
        ToolRegistry::from_tools(handlers),
        Vec::new(),
    ));
    let step = StepContext::for_test(Arc::new(turn)).with_tool_router_for_test(router);
    let tracker = Arc::new(tokio::sync::Mutex::new(TurnDiffTracker::new()));
    (
        ToolCallRuntime::new(Arc::new(session), step, tracker),
        calls,
        started,
    )
}

fn call(arguments: &str) -> ToolCall {
    ToolCall {
        tool_name: codex_tools::ToolName::plain("capture_fixture"),
        call_id: "same-call".to_string(),
        payload: ToolPayload::Function {
            arguments: arguments.to_string(),
        },
        encrypted_function_args: None,
    }
}

fn response_text(response: &ResponseInputItem) -> &str {
    let ResponseInputItem::FunctionCallOutput { output, .. } = response else {
        panic!("actual function response");
    };
    let FunctionCallOutputBody::Text(value) = &output.body else {
        panic!("actual plaintext");
    };
    value
}

#[tokio::test]
async fn actual_dispatch_preserves_output_distinct_attempts_and_capture_refusal()
-> anyhow::Result<()> {
    let (without_capture, default_calls, _) = runtime(/*capture*/ None).await;
    let ordinary = without_capture
        .handle_tool_call(call("default"), CancellationToken::new())
        .await?;
    assert_eq!(response_text(&ordinary), "default");
    assert_eq!(default_calls.load(Ordering::SeqCst), 1);

    let capture = ToolAttemptCaptureV1::new(/*capacity*/ 2).expect("bounded owner");
    let (runtime, calls, _) = runtime(Some(&capture)).await;
    for arguments in ["first", "second", "capacity-refused"] {
        let response = runtime
            .clone()
            .handle_tool_call(call(arguments), CancellationToken::new())
            .await?;
        assert_eq!(response_text(&response), arguments);
    }
    assert_eq!(calls.load(Ordering::SeqCst), 3);
    assert_eq!(capture.pending_count(), Some(0));
    assert_eq!(capture.refusal_count(), Some(1));
    let first = capture.take().expect("first observed attempt");
    let second = capture.take().expect("second observed attempt");
    assert_eq!(first.call_id(), second.call_id());
    assert_ne!(first.attempt_id(), second.attempt_id());
    for (record, arguments) in [(&first, "first"), (&second, "second")] {
        assert_eq!(
            record.arguments(),
            &ToolAttemptTextV1::Text {
                format: "function_arguments",
                text: arguments.to_string()
            }
        );
        assert_eq!(record.effective_arguments(), record.arguments());
        assert_eq!(
            record.handler(),
            ToolHandlerObservationV1::Returned {
                success_for_logging: false
            }
        );
        assert_eq!(
            record.model_input(),
            &ToolAttemptTextV1::Text {
                format: "model_input_text",
                text: arguments.to_string()
            }
        );
        assert_eq!(record.model_input_success(), Some(false));
        assert_eq!(record.terminal_phase_at_close(), "not_registered");
    }
    assert!(capture.take().is_none());
    let large = "x".repeat(64 * 1024 + 1);
    let response = runtime
        .clone()
        .handle_tool_call(call(&large), CancellationToken::new())
        .await?;
    assert_eq!(response_text(&response), large);
    let mut encrypted = call("plaintext-companion");
    encrypted.encrypted_function_args = Some(Vec::new());
    let response = runtime
        .clone()
        .handle_tool_call(encrypted, CancellationToken::new())
        .await?;
    assert_eq!(response_text(&response), "plaintext-companion");
    assert_eq!(calls.load(Ordering::SeqCst), 5);
    assert_eq!(capture.refusal_count(), Some(3));
    assert!(capture.take().is_none());
    let response = runtime
        .handle_tool_call(call("large-output"), CancellationToken::new())
        .await?;
    assert_eq!(response_text(&response).len(), 64 * 1024 + 1);
    let output_limited = capture.take().expect("bounded output observation");
    assert_eq!(output_limited.model_input(), &ToolAttemptTextV1::TooLarge);
    assert_eq!(
        output_limited.handler(),
        ToolHandlerObservationV1::Returned {
            success_for_logging: false
        }
    );
    assert_eq!(calls.load(Ordering::SeqCst), 6);
    Ok(())
}

struct TerminalPolicy {
    fail: bool,
    calls: Arc<AtomicUsize>,
}

impl codex_extension_api::ToolPolicyContributor for TerminalPolicy {
    fn on_terminal<'a>(
        &'a self,
        _input: codex_extension_api::ToolPolicyTerminalInput<'a>,
    ) -> codex_extension_api::ToolPolicyFuture<'a, ()> {
        self.calls.fetch_add(/*val*/ 1, Ordering::SeqCst);
        Box::pin(async move {
            if self.fail {
                Err(codex_extension_api::ToolPolicyError::new(
                    "fixture-unconfirmed",
                    "fixture terminal refused",
                ))
            } else {
                Ok(())
            }
        })
    }
}

#[tokio::test]
async fn actual_terminal_ack_failure_retains_handler_fact_without_output_or_second_execution() {
    for fail in [false, true] {
        let capture = ToolAttemptCaptureV1::new(/*capacity*/ 1).expect("bounded owner");
        let terminal_calls = Arc::new(AtomicUsize::new(/*v*/ 0));
        let policy = Arc::new(TerminalPolicy {
            fail,
            calls: Arc::clone(&terminal_calls),
        });
        let (runtime, calls, _) = runtime_with_policy(Some(&capture), Some(policy)).await;
        let result = runtime
            .handle_tool_call(call("actual-result"), CancellationToken::new())
            .await;
        assert_eq!(result.is_err(), fail);
        assert_eq!(calls.load(Ordering::SeqCst), 1);
        assert_eq!(terminal_calls.load(Ordering::SeqCst), 1);
        let record = capture.take().expect("same dispatch observation");
        assert_eq!(
            record.handler(),
            ToolHandlerObservationV1::Returned {
                success_for_logging: false
            }
        );
        if fail {
            assert_eq!(record.terminal_phase_at_close(), "handler_unconfirmed");
            assert_eq!(record.model_input(), &ToolAttemptTextV1::NotObserved);
        } else {
            assert_eq!(record.terminal_phase_at_close(), "handler_committed");
            assert_eq!(
                record.model_input(),
                &ToolAttemptTextV1::Text {
                    format: "model_input_text",
                    text: "actual-result".to_string()
                }
            );
        }
        assert_eq!(capture.pending_count(), Some(0));
    }
}

#[tokio::test]
async fn actual_handler_error_and_panic_do_not_become_success_or_synthetic_output()
-> anyhow::Result<()> {
    let capture = ToolAttemptCaptureV1::new(/*capacity*/ 2).expect("bounded owner");
    let (runtime, calls, _) = runtime(Some(&capture)).await;
    let error_output = runtime
        .clone()
        .handle_tool_call(call("error"), CancellationToken::new())
        .await?;
    assert!(response_text(&error_output).contains("actual handler error"));
    let error = capture.take().expect("actual handler error cut");
    assert_eq!(error.handler(), ToolHandlerObservationV1::ReturnedError);
    assert_eq!(error.model_input(), &ToolAttemptTextV1::NotObserved);
    assert!(
        runtime
            .handle_tool_call(call("panic"), CancellationToken::new())
            .await
            .is_err()
    );
    let panic = capture.take().expect("unconfirmed handler cut");
    assert_eq!(panic.handler(), ToolHandlerObservationV1::Started);
    assert_eq!(panic.model_input(), &ToolAttemptTextV1::NotObserved);
    assert_ne!(error.attempt_id(), panic.attempt_id());
    assert_eq!(calls.load(Ordering::SeqCst), 2);
    assert_eq!(capture.pending_count(), Some(0));
    Ok(())
}

#[tokio::test]
async fn actual_cancel_and_stop_keep_pending_slots_until_the_real_dispatch_drops()
-> anyhow::Result<()> {
    for stop in [false, true] {
        let capture = ToolAttemptCaptureV1::new(/*capacity*/ 1).expect("bounded owner");
        let (runtime, calls, started) = runtime(Some(&capture)).await;
        let cancellation = CancellationToken::new();
        let task = tokio::spawn(runtime.handle_tool_call(call("cancel"), cancellation.clone()));
        tokio::time::timeout(Duration::from_secs(/*secs*/ 1), started.notified()).await?;
        assert_eq!(capture.pending_count(), Some(1));
        assert!(capture.take().is_none());
        if stop {
            capture.stop().expect("explicit stop");
            assert!(capture.restart().is_err());
            assert_eq!(capture.pending_count(), Some(1));
        }
        cancellation.cancel();
        let _actual_result = tokio::time::timeout(Duration::from_secs(/*secs*/ 1), task).await??;
        assert_eq!(calls.load(Ordering::SeqCst), 1);
        assert_eq!(capture.pending_count(), Some(0));
        if stop {
            assert!(capture.take().is_none());
            capture.restart().expect("old pending actually settled");
        } else {
            let record = capture.take().expect("cancelled dispatch observation");
            assert!(record.cancellation_observed());
            assert_eq!(record.handler(), ToolHandlerObservationV1::ReturnedError);
            assert_eq!(record.model_input(), &ToolAttemptTextV1::NotObserved);
        }
    }
    Ok(())
}

#[tokio::test]
async fn actual_dispatch_preserves_namespace_even_when_legacy_names_collide() -> anyhow::Result<()>
{
    let names = [
        codex_tools::ToolName::namespaced("a", "bc"),
        codex_tools::ToolName::namespaced("ab", "c"),
    ];
    assert_ne!(names[0], names[1]);
    assert_eq!(
        crate::tools::flat_tool_name(&names[0]),
        crate::tools::flat_tool_name(&names[1])
    );
    let capture = ToolAttemptCaptureV1::new(/*capacity*/ 2).expect("bounded owner");
    let (runtime, calls, _) = runtime_with_options(
        Some(&capture),
        /*policy*/ None,
        &names,
        /*block_post_hook*/ None,
    )
    .await;
    for name in &names {
        let mut request = call("same-visible-argument");
        request.tool_name = name.clone();
        let response = runtime
            .clone()
            .handle_tool_call(request, CancellationToken::new())
            .await?;
        assert_eq!(response_text(&response), "same-visible-argument");
        let record = capture.take().expect("actual namespaced dispatch");
        assert_eq!(record.tool_name(), name);
    }
    assert_eq!(calls.load(Ordering::SeqCst), 2);
    Ok(())
}

// Reuses the existing registry test's real plugin command-hook harness. The
// fixture grants hook trust only inside this authored local test; production
// hook trust and tool authorization are unchanged.
fn install_actual_pre_and_post_hooks(
    session: &crate::session::session::Session,
    turn: &crate::session::turn_context::TurnContext,
    block_post_hook: bool,
) {
    let plugin_root = turn.config.codex_home.clone();
    std::fs::create_dir_all(plugin_root.as_path()).expect("create hook fixture root");
    let pre = serde_json::json!({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse", "permissionDecision": "allow",
            "updatedInput": { "message": "rewritten" },
        }
    });
    let post = if block_post_hook {
        serde_json::json!({ "decision": "block", "reason": "post-hook-visible" })
    } else {
        serde_json::json!({ "continue": false, "reason": "post-hook-visible" })
    };
    let command = |filename: &str, value: &serde_json::Value| {
        let path = plugin_root.join(filename);
        let output = value.to_string();
        std::fs::write(path.as_path(), format!("print({output:?})\n"))
            .expect("write actual hook script");
        let python = if cfg!(windows) { "python" } else { "python3" };
        let argument = if cfg!(windows) {
            format!("\"{}\"", path.display())
        } else {
            format!("'{}'", path.display().to_string().replace('\'', "'\\''"))
        };
        codex_config::MatcherGroup {
            matcher: None,
            hooks: vec![codex_config::HookHandlerConfig::Command {
                command: format!("{python} {argument}"),
                command_windows: None,
                timeout_sec: Some(5),
                r#async: false,
                status_message: None,
                additional_context_limit: None,
            }],
        }
    };
    let source = codex_plugin::PluginHookSource {
        plugin_id: codex_plugin::PluginId::parse("tool-capture-test@local")
            .expect("plugin identity"),
        plugin_root: plugin_root.clone(),
        plugin_data_root: plugin_root.join("data"),
        source_path: plugin_root.join("hooks/hooks.json"),
        source_relative_path: "hooks/hooks.json".to_string(),
        hooks: codex_config::HookEventsToml {
            pre_tool_use: vec![command("capture_pre.py", &pre)],
            post_tool_use: vec![command("capture_post.py", &post)],
            ..Default::default()
        },
    };
    let (hooks, _async_results) = codex_hooks::Hooks::new(
        codex_hooks::HooksConfig {
            feature_enabled: true,
            bypass_hook_trust: true,
            plugin_hook_sources: vec![source],
            ..Default::default()
        },
        session.thread_id(),
        Arc::new(crate::hook_mcp_executor::CoreHookMcpExecutor {
            runtime: Arc::new(codex_mcp::McpRuntime::empty(
                turn.config.prefix_mcp_tool_names(),
            )),
            thread_id: session.thread_id(),
            session: Arc::new(std::sync::OnceLock::new()),
        }),
    )
    .expect("initialize original hook runtime");
    session.services.hooks.store(Arc::new(hooks));
}

#[tokio::test]
async fn actual_hooks_distinguish_original_effective_and_postprocessed_material()
-> anyhow::Result<()> {
    for block in [false, true] {
        let capture = ToolAttemptCaptureV1::new(/*capacity*/ 1).expect("bounded owner");
        let names = [codex_tools::ToolName::plain("capture_fixture")];
        let (runtime, calls, _) =
            runtime_with_options(Some(&capture), /*policy*/ None, &names, Some(block)).await;
        let original = r#"{"message":"original"}"#;
        let response = runtime
            .handle_tool_call(call(original), CancellationToken::new())
            .await?;
        assert_eq!(calls.load(Ordering::SeqCst), 1);
        let record = capture.take().expect("actual hooked dispatch");
        assert_eq!(
            record.arguments(),
            &ToolAttemptTextV1::Text {
                format: "function_arguments",
                text: original.to_string()
            }
        );
        let ToolAttemptTextV1::Text {
            text: effective, ..
        } = record.effective_arguments()
        else {
            panic!("actual rewritten function input");
        };
        assert_eq!(
            serde_json::from_str::<serde_json::Value>(effective)?,
            serde_json::json!({ "message": "rewritten" })
        );
        assert_eq!(
            record.handler(),
            ToolHandlerObservationV1::Returned {
                success_for_logging: true
            }
        );
        assert!(response_text(&response).contains("post-hook-visible"));
        if block {
            // The original runtime converts rejection to a synthetic response.
            // A completed handler is still observed, but no accepted output is.
            assert_eq!(record.model_input(), &ToolAttemptTextV1::NotObserved);
        } else {
            assert_eq!(response_text(&response), "post-hook-visible");
            assert_eq!(
                record.model_input(),
                &ToolAttemptTextV1::Text {
                    format: "model_input_text",
                    text: "post-hook-visible".to_string()
                }
            );
            assert_eq!(record.model_input_success(), None);
        }
        assert_eq!(capture.pending_count(), Some(0));
    }
    Ok(())
}
