use anyhow::Context;
use anyhow::Result;
use codex_core::CodexThread;
use codex_core::TurnInputRequest;
use codex_core::config::Config;
use codex_extension_api::ExtensionRegistryBuilder;
use codex_extension_api::ThreadLifecycleContributor;
use codex_extension_api::ThreadStartInput;
use codex_extension_api::ThreadStopInput;
use codex_features::Feature;
use codex_protocol::ThreadId;
use codex_protocol::protocol::EventMsg;
use codex_protocol::protocol::MultiAgentVersion;
use codex_protocol::protocol::Op;
use codex_protocol::user_input::UserInput;
use core_test_support::responses::ResponseMock;
use core_test_support::responses::ev_assistant_message;
use core_test_support::responses::ev_completed;
use core_test_support::responses::ev_function_call_with_namespace;
use core_test_support::responses::ev_response_created;
use core_test_support::responses::mount_sse_once_match;
use core_test_support::responses::sse;
use core_test_support::responses::start_mock_server;
use core_test_support::test_codex::TestCodex;
use core_test_support::test_codex::test_codex;
use core_test_support::wait_for_event;
use pretty_assertions::assert_eq;
use serde_json::Value;
use serde_json::json;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use std::time::Duration;
use test_case::test_case;
use tokio::sync::Notify;
use tokio::time::timeout;

const V1: &str = "multi_agent_v1";
const V2: &str = "collaboration";
const STARTUP_TIMEOUT: Duration = Duration::from_secs(/*secs*/ 5);

fn request_body(request: &wiremock::Request) -> Option<Value> {
    let encoded = request
        .headers
        .get("content-encoding")
        .and_then(|value| value.to_str().ok())
        .is_some_and(|value| {
            value
                .split(',')
                .any(|encoding| encoding.trim().eq_ignore_ascii_case("zstd"))
        });
    let bytes = if encoded {
        zstd::stream::decode_all(std::io::Cursor::new(&request.body)).ok()?
    } else {
        request.body.clone()
    };
    serde_json::from_slice(&bytes).ok()
}

fn has_output(body: &Value, call_id: &str) -> bool {
    body["input"].as_array().is_some_and(|items| {
        items
            .iter()
            .any(|item| item["type"] == "function_call_output" && item["call_id"] == call_id)
    })
}

async fn mount_tool_call(
    server: &wiremock::MockServer,
    thread_id: ThreadId,
    call_id: &'static str,
    namespace: &'static str,
    tool: &'static str,
    arguments: Value,
) {
    let response_id = format!("response-{call_id}");
    mount_sse_once_match(
        server,
        move |request: &wiremock::Request| {
            request_body(request).is_some_and(|body| {
                body["client_metadata"]["thread_id"] == json!(thread_id)
                    && body.to_string().contains(call_id)
                    && !has_output(&body, call_id)
            })
        },
        sse(vec![
            ev_response_created(&response_id),
            ev_function_call_with_namespace(call_id, namespace, tool, &arguments.to_string()),
            ev_completed(&response_id),
        ]),
    )
    .await;
}

async fn mount_tool_completion(
    server: &wiremock::MockServer,
    call_id: &'static str,
) -> ResponseMock {
    let response_id = format!("complete-{call_id}");
    mount_sse_once_match(
        server,
        move |request: &wiremock::Request| {
            request_body(request).is_some_and(|body| has_output(&body, call_id))
        },
        sse(vec![
            ev_response_created(&response_id),
            ev_assistant_message(&format!("message-{call_id}"), "tool turn complete"),
            ev_completed(&response_id),
        ]),
    )
    .await
}

async fn dispatch(
    server: &wiremock::MockServer,
    test: &TestCodex,
    call_id: &'static str,
    namespace: &'static str,
    tool: &'static str,
    arguments: Value,
) -> Result<String> {
    mount_tool_call(
        server,
        test.session_configured.thread_id,
        call_id,
        namespace,
        tool,
        arguments,
    )
    .await;
    let completion = mount_tool_completion(server, call_id).await;
    test.submit_text_turn(call_id).await?;
    completion
        .function_call_output_text(call_id)
        .context("public tool dispatch must return its actual output to the model")
}

async fn mount_child_completion(server: &wiremock::MockServer, task: &'static str) -> ResponseMock {
    let response_id = format!("child-{task}");
    mount_sse_once_match(
        server,
        move |request: &wiremock::Request| {
            request_body(request).is_some_and(|body| {
                body["client_metadata"]["x-codex-parent-thread-id"].is_string()
                    && body.to_string().contains(task)
                    && body["input"].as_array().is_some_and(|items| {
                        items
                            .iter()
                            .all(|item| item["type"] != "function_call_output")
                    })
            })
        },
        sse(vec![
            ev_response_created(&response_id),
            ev_assistant_message(&format!("message-{task}"), "child complete"),
            ev_completed(&response_id),
        ]),
    )
    .await
}

async fn completed_child(test: &TestCodex, id: ThreadId) -> Result<Arc<CodexThread>> {
    let child = test.thread_manager.get_thread(id).await?;
    wait_for_event(&child, |event| matches!(event, EventMsg::TurnComplete(_))).await;
    child.flush_rollout().await?;
    Ok(child)
}

fn configure_v2(config: &mut Config) {
    for feature in [Feature::Collab, Feature::MultiAgentV2, Feature::Sqlite] {
        config
            .features
            .enable(feature)
            .expect("test configuration must allow the declared agent mode");
    }
    config.multi_agent_v2.max_concurrent_threads_per_session = 2;
}

#[derive(Default)]
struct ReloadStartupGate {
    armed: AtomicBool,
    entered: Notify,
    release: Notify,
    stopped: Notify,
}

struct CancelledReloadRuntime;

impl ThreadLifecycleContributor<Config> for ReloadStartupGate {
    fn on_thread_start<'a>(
        &'a self,
        input: ThreadStartInput<'a, Config>,
    ) -> codex_extension_api::ExtensionFuture<'a, ()> {
        Box::pin(async move {
            if input
                .session_source
                .get_agent_path()
                .is_some_and(|path| path.as_str() == "/root/worker")
                && self.armed.swap(false, Ordering::AcqRel)
            {
                input.session_store.insert(CancelledReloadRuntime);
                self.entered.notify_one();
                self.release.notified().await;
            }
        })
    }

    fn on_thread_stop<'a>(
        &'a self,
        input: ThreadStopInput<'a>,
    ) -> codex_extension_api::ExtensionFuture<'a, ()> {
        Box::pin(async move {
            if input
                .session_store
                .get::<CancelledReloadRuntime>()
                .is_some()
            {
                self.stopped.notify_one();
            }
        })
    }
}

struct ReleaseStartupOnDrop(Arc<ReloadStartupGate>);

impl Drop for ReleaseStartupOnDrop {
    fn drop(&mut self) {
        self.0.release.notify_one();
    }
}

#[test_case("send_message"; "queue_only")]
#[test_case("followup_task"; "followup")]
#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn cancelled_v2_reload_keeps_replacement_discoverable(
    reload_tool: &'static str,
) -> Result<()> {
    let server = start_mock_server().await;
    let gate = Arc::new(ReloadStartupGate::default());
    let _release_on_drop = ReleaseStartupOnDrop(Arc::clone(&gate));
    let mut extensions = ExtensionRegistryBuilder::new();
    extensions.thread_lifecycle_contributor(gate.clone());
    let test = test_codex()
        .with_model("gpt-5.6-sol")
        .with_config(configure_v2)
        .with_extensions(Arc::new(extensions.build()))
        .build_with_auto_env(&server)
        .await?;
    let result = async {
        let mut created = test.thread_manager.subscribe_thread_created();
        mount_child_completion(&server, "first-worker-task").await;
        let output = dispatch(
            &server,
            &test,
            "spawn-original",
            V2,
            "spawn_agent",
            json!({"task_name": "worker", "message": "first-worker-task", "fork_turns": "none"}),
        )
        .await?;
        assert_eq!(
            serde_json::from_str::<Value>(&output)?["task_name"],
            "/root/worker"
        );
        let worker_id = timeout(STARTUP_TIMEOUT, created.recv()).await??;
        let original = completed_child(&test, worker_id).await?;

        // The real V2 residency limit makes the original runtime cold.
        mount_child_completion(&server, "resident-occupant-task").await;
        dispatch(
            &server,
            &test,
            "spawn-occupant",
            V2,
            "spawn_agent",
            json!({"task_name": "occupant", "message": "resident-occupant-task", "fork_turns": "none"}),
        )
        .await?;
        let occupant_id = timeout(STARTUP_TIMEOUT, created.recv()).await??;
        let occupant = completed_child(&test, occupant_id).await?;
        timeout(STARTUP_TIMEOUT, original.wait_until_terminated()).await?;
        assert!(test.thread_manager.get_thread(worker_id).await.is_err());

        gate.armed.store(true, Ordering::Release);
        mount_tool_call(
            &server,
            test.session_configured.thread_id,
            "cancel-cold-reload",
            V2,
            reload_tool,
            json!({"target": "worker", "message": "must-not-deliver-cancelled-message"}),
        )
        .await;
        test.codex
            .start_or_steer_turn(TurnInputRequest::user_input(vec![UserInput::Text {
                text: "cancel-cold-reload".to_string(),
                text_elements: Vec::new(),
            }]))
            .await?;
        timeout(STARTUP_TIMEOUT, gate.entered.notified()).await?;
        timeout(STARTUP_TIMEOUT, occupant.wait_until_terminated()).await?;
        test.codex.submit(Op::Interrupt).await?;
        wait_for_event(&test.codex, |event| {
            matches!(event, EventMsg::TurnAborted(_))
        })
        .await;
        assert!(test.thread_manager.get_thread(worker_id).await.is_err());

        // Only the public lifecycle callback is gated. Startup remains owned by Core after
        // the real tool future has been cancelled, and its unclaimed runtime must stop.
        gate.release.notify_one();
        timeout(STARTUP_TIMEOUT, gate.stopped.notified()).await?;
        let recovered_request =
            mount_child_completion(&server, "replacement-followup-task").await;
        assert_eq!(
            dispatch(
                &server,
                &test,
                "reload-after-cancel",
                V2,
                "followup_task",
                json!({"target": "worker", "message": "replacement-followup-task"}),
            )
            .await?,
            ""
        );
        assert_eq!(timeout(STARTUP_TIMEOUT, created.recv()).await??, worker_id);
        let replacement = completed_child(&test, worker_id).await?;
        assert!(!Arc::ptr_eq(&original, &replacement));
        assert!(Arc::ptr_eq(
            &replacement,
            &test.thread_manager.get_thread(worker_id).await?
        ));
        assert_eq!(
            replacement.multi_agent_version(),
            Some(MultiAgentVersion::V2)
        );
        let request = recovered_request.single_request();
        assert_eq!(
            request.body_json()["client_metadata"]["thread_id"],
            json!(worker_id)
        );
        assert!(!request.body_contains_text("must-not-deliver-cancelled-message"));
        let agents: Value = serde_json::from_str(
            &dispatch(&server, &test, "list-replacement", V2, "list_agents", json!({}))
                .await?,
        )?;
        assert_eq!(
            agents["agents"]
                .as_array()
                .context("list_agents must return an array")?
                .iter()
                .map(|agent| agent["agent_name"].clone())
                .collect::<Vec<_>>(),
            vec![json!("/root"), json!("/root/worker")]
        );

        // A further real spawn must reuse the sole child-residency slot; no canceled
        // startup reservation may survive and no stale cleanup may hide its replacement.
        mount_child_completion(&server, "capacity-reuse-task").await;
        let output = dispatch(
            &server,
            &test,
            "spawn-after-cancel",
            V2,
            "spawn_agent",
            json!({"task_name": "available", "message": "capacity-reuse-task", "fork_turns": "none"}),
        )
        .await?;
        assert_eq!(
            serde_json::from_str::<Value>(&output)?["task_name"],
            "/root/available"
        );
        let available_id = timeout(STARTUP_TIMEOUT, created.recv()).await??;
        completed_child(&test, available_id).await?;
        timeout(STARTUP_TIMEOUT, replacement.wait_until_terminated()).await?;
        assert_ne!(available_id, worker_id);
        assert!(test.thread_manager.get_thread(worker_id).await.is_err());
        assert_eq!(test.thread_manager.list_thread_ids().await.len(), 2);
        Ok::<(), anyhow::Error>(())
    }
    .await;
    gate.release.notify_one();
    let cleanup = test.shutdown_and_wait().await;
    result?;
    cleanup
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn public_v1_close_excludes_descendants_after_v2_cold_restore() -> Result<()> {
    let server = start_mock_server().await;
    let legacy = test_codex()
        .with_model_info_override("gpt-5.4", |model| {
            model.multi_agent_version = Some(MultiAgentVersion::V1);
        })
        .with_config(|config| {
            for feature in [Feature::Collab, Feature::Sqlite] {
                config
                    .features
                    .enable(feature)
                    .expect("enable the legacy fixture mode");
            }
            config
                .features
                .disable(Feature::MultiAgentV2)
                .expect("select V1 tools");
            config.agent_max_depth = 3;
            config.agent_max_threads = Some(2);
        })
        .build_with_auto_env(&server)
        .await?;
    let original_phase = async {
        let mut created = legacy.thread_manager.subscribe_thread_created();
        mount_sse_once_match(
            &server,
            |request: &wiremock::Request| {
                request_body(request).is_some_and(|body| {
                    body["client_metadata"]["x-codex-parent-thread-id"].is_string()
                        && body.to_string().contains("legacy-parent-task")
                        && !has_output(&body, "spawn-legacy-grandchild")
                })
            },
            sse(vec![
                ev_response_created("nested-legacy-spawn"),
                ev_function_call_with_namespace(
                    "spawn-legacy-grandchild",
                    V1,
                    "spawn_agent",
                    &json!({"message": "legacy-grandchild-task"}).to_string(),
                ),
                ev_completed("nested-legacy-spawn"),
            ]),
        )
        .await;
        mount_tool_completion(&server, "spawn-legacy-grandchild").await;
        mount_child_completion(&server, "legacy-grandchild-task").await;
        let output = dispatch(
            &server,
            &legacy,
            "spawn-legacy-parent",
            V1,
            "spawn_agent",
            json!({"message": "legacy-parent-task"}),
        )
        .await?;
        let parent_id = timeout(STARTUP_TIMEOUT, created.recv()).await??;
        let grandchild_id = timeout(STARTUP_TIMEOUT, created.recv()).await??;
        assert_eq!(
            serde_json::from_str::<Value>(&output)?["agent_id"],
            json!(parent_id)
        );
        let parent = completed_child(&legacy, parent_id).await?;
        let grandchild = completed_child(&legacy, grandchild_id).await?;
        assert_eq!(
            legacy.codex.multi_agent_version(),
            Some(MultiAgentVersion::V1)
        );
        assert_eq!(
            parent.config_snapshot().await.parent_thread_id,
            Some(legacy.session_configured.thread_id)
        );
        assert_eq!(
            grandchild.config_snapshot().await.parent_thread_id,
            Some(parent_id)
        );

        // V2 exposes no close tool. Exercise the registered V1 close entry without
        // fabricating a V2 handler or reaching into private AgentControl state.
        let status_before_close = parent.agent_status().await;
        let closed: Value = serde_json::from_str(
            &dispatch(
                &server,
                &legacy,
                "close-legacy-subtree",
                V1,
                "close_agent",
                json!({"target": parent_id.to_string()}),
            )
            .await?,
        )?;
        assert_eq!(closed, json!({"previous_status": status_before_close}));
        timeout(STARTUP_TIMEOUT, parent.wait_until_terminated()).await?;
        timeout(STARTUP_TIMEOUT, grandchild.wait_until_terminated()).await?;
        assert!(legacy.thread_manager.get_thread(parent_id).await.is_err());
        assert!(
            legacy
                .thread_manager
                .get_thread(grandchild_id)
                .await
                .is_err()
        );

        // Both original child permits must be reusable in the same V1 root. Keep
        // these two edges open as a positive control for the later cold graph restore.
        let mut survivors = Vec::new();
        for (call_id, task) in [
            ("spawn-open-first", "open-first-task"),
            ("spawn-open-second", "open-second-task"),
        ] {
            mount_child_completion(&server, task).await;
            let output = dispatch(
                &server,
                &legacy,
                call_id,
                V1,
                "spawn_agent",
                json!({"message": task}),
            )
            .await?;
            let id = timeout(STARTUP_TIMEOUT, created.recv()).await??;
            assert_eq!(
                serde_json::from_str::<Value>(&output)?["agent_id"],
                json!(id)
            );
            completed_child(&legacy, id).await?;
            survivors.push(id);
        }
        assert_eq!(legacy.thread_manager.list_thread_ids().await.len(), 3);
        legacy.codex.flush_rollout().await?;
        let shutdown = legacy
            .thread_manager
            .shutdown_all_threads_bounded(STARTUP_TIMEOUT)
            .await;
        assert_eq!(shutdown.submit_failed, Vec::<ThreadId>::new());
        assert_eq!(shutdown.timed_out, Vec::<ThreadId>::new());
        assert_eq!(shutdown.completed.len(), 3);
        Ok::<_, anyhow::Error>((parent_id, grandchild_id, survivors))
    }
    .await;
    let (parent_id, grandchild_id, survivors) = match original_phase {
        Ok(value) => value,
        Err(error) => {
            legacy.shutdown_and_wait().await?;
            return Err(error);
        }
    };

    // The first configured V2 resume does not restore a graph whose persisted mode
    // is still V1. Run and flush a real V2 turn, then cold-resume that recorded mode.
    let upgrade_result = test_codex()
        .with_model("gpt-5.6-sol")
        .with_config(configure_v2)
        .resume_in_same_environment(&server, &legacy)
        .await;
    let legacy_cleanup = legacy.shutdown_and_wait().await;
    let upgraded = upgrade_result?;
    let upgrade_phase = async {
        legacy_cleanup?;
        assert_eq!(
            upgraded.codex.multi_agent_version(),
            Some(MultiAgentVersion::V2)
        );
        let listed: Value = serde_json::from_str(
            &dispatch(
                &server,
                &upgraded,
                "persist-v2-mode",
                V2,
                "list_agents",
                json!({}),
            )
            .await?,
        )?;
        assert_eq!(
            listed["agents"].as_array().context("agents array")?.len(),
            1
        );
        upgraded.codex.flush_rollout().await?;
        let shutdown = upgraded
            .thread_manager
            .shutdown_all_threads_bounded(STARTUP_TIMEOUT)
            .await;
        assert_eq!(shutdown.submit_failed, Vec::<ThreadId>::new());
        assert_eq!(shutdown.timed_out, Vec::<ThreadId>::new());
        assert_eq!(
            shutdown.completed,
            vec![upgraded.session_configured.thread_id]
        );
        Ok::<(), anyhow::Error>(())
    }
    .await;
    if let Err(error) = upgrade_phase {
        upgraded.shutdown_and_wait().await?;
        return Err(error);
    }
    let resumed_result = test_codex()
        .with_model("gpt-5.6-sol")
        .with_config(configure_v2)
        .resume_in_same_environment(&server, &upgraded)
        .await;
    let upgrade_cleanup = upgraded.shutdown_and_wait().await;
    let resumed = resumed_result?;
    let result = async {
        upgrade_cleanup?;
        assert_eq!(
            resumed.codex.multi_agent_version(),
            Some(MultiAgentVersion::V2)
        );
        assert_eq!(
            resumed.thread_manager.list_thread_ids().await,
            vec![resumed.session_configured.thread_id]
        );
        for (call_id, id) in [
            ("reject-closed-parent", parent_id),
            ("reject-closed-grandchild", grandchild_id),
        ] {
            assert_eq!(
                dispatch(
                    &server,
                    &resumed,
                    call_id,
                    V2,
                    "followup_task",
                    json!({"target": id.to_string(), "message": "must-stay-closed"}),
                )
                .await?,
                format!("agent with id {id} not found")
            );
            assert!(resumed.thread_manager.get_thread(id).await.is_err());
        }
        for (call_id, id) in [
            ("observe-open-first", survivors[0]),
            ("observe-open-second", survivors[1]),
        ] {
            // A restored V1 identity exists but has no V2 canonical path. This distinct
            // refusal proves restoration ran; it is not the Closed-edge missing identity.
            assert_eq!(
                dispatch(
                    &server,
                    &resumed,
                    call_id,
                    V2,
                    "followup_task",
                    json!({"target": id.to_string(), "message": "observe-open-identity"}),
                )
                .await?,
                "target agent is missing an agent_path"
            );
        }
        let mut created = resumed.thread_manager.subscribe_thread_created();
        mount_child_completion(&server, "post-restore-capacity-task").await;
        let output = dispatch(
            &server,
            &resumed,
            "spawn-after-restore",
            V2,
            "spawn_agent",
            json!({"task_name": "available", "message": "post-restore-capacity-task", "fork_turns": "none"}),
        )
        .await?;
        assert_eq!(
            serde_json::from_str::<Value>(&output)?["task_name"],
            "/root/available"
        );
        let id = timeout(STARTUP_TIMEOUT, created.recv()).await??;
        completed_child(&resumed, id).await?;
        let agents: Value = serde_json::from_str(
            &dispatch(&server, &resumed, "list-after-restore", V2, "list_agents", json!({}))
                .await?,
        )?;
        assert_eq!(
            agents["agents"]
                .as_array()
                .context("list_agents must return an array")?
                .iter()
                .map(|agent| agent["agent_name"].clone())
                .collect::<Vec<_>>(),
            vec![json!("/root"), json!("/root/available")]
        );
        Ok::<(), anyhow::Error>(())
    }
    .await;
    let cleanup = resumed.shutdown_and_wait().await;
    result?;
    cleanup
}
