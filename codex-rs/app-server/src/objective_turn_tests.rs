use std::future::Future;
use std::sync::Arc;
use std::time::Duration;

use anyhow::Result;
use codex_extension_api::ModelProviderPolicyError;
use codex_extension_api::ObjectiveMemoryInputOwnerV1;
use codex_protocol::turn_input::StartIfIdleSubmission;
use codex_protocol::turn_input::TurnInput;
use codex_protocol::turn_input::TurnInputRequest;
use codex_protocol::user_input::UserInput;
use core_test_support::responses::ev_completed;
use core_test_support::responses::ev_response_created;
use core_test_support::responses::mount_sse_once;
use core_test_support::responses::sse;
use core_test_support::responses::start_mock_server;
use pretty_assertions::assert_eq;
use tokio::time::timeout;
use wiremock::http::Method;

use super::AppServerObjectiveTurnOwnerV1;

#[path = "objective_turn_test_runtime.rs"]
mod runtime;
#[path = "objective_turn_test_source.rs"]
mod source;
use runtime::Runtime;
use source::Factory;
use source::MARKER;
use source::Source;

fn policy<T>(value: Result<T, ModelProviderPolicyError>) -> Result<T> {
    value.map_err(|error| anyhow::anyhow!("{}: {}", error.reason_code(), error.detail()))
}

fn run(test: impl Future<Output = Result<()>>) -> Result<()> {
    tokio::runtime::Builder::new_multi_thread()
        .worker_threads(2)
        .thread_stack_size(16 * 1024 * 1024)
        .enable_all()
        .build()?
        .block_on(test)
}

fn request(text: &str) -> TurnInputRequest {
    TurnInputRequest::new(TurnInput::UserInput {
        content: vec![UserInput::Text {
            text: text.to_owned(),
            text_elements: Vec::new(),
        }],
        client_id: Some("app-server-objective-qualification".to_owned()),
    })
}

#[test]
fn actual_app_server_manager_installer_and_core_admission_reach_one_http_attempt() -> Result<()> {
    run(async {
        let server = start_mock_server().await;
        let _response = mount_sse_once(
            &server,
            sse(vec![
                ev_response_created("actual-app-server"),
                ev_completed("actual-app-server"),
            ]),
        )
        .await;
        let mut runtime = Runtime::new(&server, /*objective*/ true).await?;
        let owner = policy(AppServerObjectiveTurnOwnerV1::new(runtime.memory.host()))?;
        let lease = policy(runtime.processor.bind_objective_turn_host(&owner.host()))?;
        let thread_id = runtime.thread().await?;
        let scope = policy(owner.thread(thread_id).await)?;
        assert_eq!(scope.thread_id(), thread_id);
        assert_eq!(scope.cwd(), runtime.cwd.path());
        let source = Source::new(runtime.evidence.clone(), /*pause_guard*/ false);
        let StartIfIdleSubmission::Started {
            turn_id: submission_id,
        } = policy(
            scope
                .start_memory_turn_if_idle(
                    request("durable App Server Objective input"),
                    &runtime.memory,
                    Arc::new(Factory(source.clone())),
                )
                .await,
        )?
        else {
            anyhow::bail!("actual idle thread refused admission");
        };
        runtime.completed(thread_id, &submission_id).await?;
        let requests = server
            .received_requests()
            .await
            .expect("actual HTTP requests");
        let physical: Vec<_> = requests
            .iter()
            .filter(|request| {
                request.method == Method::POST && request.url.path().ends_with("/responses")
            })
            .collect();
        assert_eq!(physical.len(), 1);
        assert_eq!(
            source
                .body
                .lock()
                .expect("complete actual encoded body")
                .as_deref(),
            Some(physical[0].body.as_slice())
        );
        assert_eq!(
            &*source.scopes.lock().expect("actual Core scope"),
            &[(thread_id.to_string(), submission_id.clone())]
        );
        assert!(
            source
                .terminal
                .lock()
                .expect("same-attempt terminal")
                .is_some()
        );
        let body: serde_json::Value = serde_json::from_slice(&physical[0].body)?;
        assert_eq!(body["store"], false);
        assert!(body.get("prompt_cache_key").is_none());
        assert!(serde_json::to_string(&body)?.contains("objective-app-server-evidence"));
        let original = scope
            .scope
            .thread
            .upgrade()
            .expect("actual thread retained by original manager");
        original.flush_rollout().await?;
        let rollout =
            std::fs::read_to_string(original.rollout_path().expect("actual durable rollout"))?;
        assert!(rollout.contains("durable App Server Objective input"));
        assert!(!rollout.contains(MARKER));
        assert!(!rollout.contains("objective-app-server-evidence"));
        assert!(!rollout.contains("hepta_memory_reference"));
        drop(lease);
        assert!(owner.thread(thread_id).await.is_err());
        runtime.shutdown().await;
        Ok(())
    })
}

#[test]
fn actual_runtime_route_rejects_other_memory_owner_shadow_mode_and_duplicate_binding() -> Result<()>
{
    run(async {
        let server = start_mock_server().await;
        let mut runtime = Runtime::new(&server, /*objective*/ true).await?;
        let owner = policy(AppServerObjectiveTurnOwnerV1::new(runtime.memory.host()))?;
        let other_memory = policy(ObjectiveMemoryInputOwnerV1::new(2))?;
        let other = policy(AppServerObjectiveTurnOwnerV1::new(other_memory.host()))?;
        assert!(
            runtime
                .processor
                .bind_objective_turn_host(&other.host())
                .is_err()
        );
        let lease = policy(runtime.processor.bind_objective_turn_host(&owner.host()))?;
        assert!(
            runtime
                .processor
                .bind_objective_turn_host(&owner.host())
                .is_err()
        );
        let thread_id = runtime.thread().await?;
        let scope = policy(owner.thread(thread_id).await)?;
        let source = Source::new(runtime.evidence.clone(), false);
        assert!(
            scope
                .start_memory_turn_if_idle(
                    request("wrong owner"),
                    &other_memory,
                    Arc::new(Factory(source.clone()))
                )
                .await
                .is_err()
        );
        assert!(source.scopes.lock().expect("factory not called").is_empty());
        drop(lease);
        assert!(
            scope
                .start_memory_turn_if_idle(
                    request("retired runtime"),
                    &runtime.memory,
                    Arc::new(Factory(source.clone()))
                )
                .await
                .is_err()
        );
        assert!(source.scopes.lock().expect("factory not called").is_empty());
        runtime.shutdown().await;
        let shadow = Runtime::new(&server, /*objective*/ false).await?;
        let owner = policy(AppServerObjectiveTurnOwnerV1::new(shadow.memory.host()))?;
        assert!(
            shadow
                .processor
                .bind_objective_turn_host(&owner.host())
                .is_err()
        );
        assert!(
            !server
                .received_requests()
                .await
                .expect("HTTP observations")
                .iter()
                .any(|request| request.method == Method::POST
                    && request.url.path().ends_with("/responses"))
        );
        shadow.shutdown().await;
        Ok(())
    })
}

#[test]
fn runtime_retirement_after_original_provider_claim_blocks_send_without_memory_fallback()
-> Result<()> {
    run(async {
        let server = start_mock_server().await;
        let mut runtime = Runtime::new(&server, true).await?;
        let owner = policy(AppServerObjectiveTurnOwnerV1::new(runtime.memory.host()))?;
        let lease = policy(runtime.processor.bind_objective_turn_host(&owner.host()))?;
        let thread_id = runtime.thread().await?;
        let scope = policy(owner.thread(thread_id).await)?;
        let source = Source::new(runtime.evidence.clone(), /*pause_guard*/ true);
        let StartIfIdleSubmission::Started {
            turn_id: submission_id,
        } = policy(
            scope
                .start_memory_turn_if_idle(
                    request("withdraw actual App Server runtime before send"),
                    &runtime.memory,
                    Arc::new(Factory(source.clone())),
                )
                .await,
        )?
        else {
            anyhow::bail!("actual idle thread refused admission");
        };
        timeout(Duration::from_secs(10), source.guard_entered.acquire())
            .await?
            .expect("original intent observed")
            .forget();
        drop(lease);
        source.guard_release.add_permits(1);
        runtime.completed(thread_id, &submission_id).await?;
        assert!(source.body.lock().expect("no complete body use").is_none());
        assert!(
            !server
                .received_requests()
                .await
                .expect("HTTP observations")
                .iter()
                .any(|request| request.method == Method::POST
                    && request.url.path().ends_with("/responses"))
        );
        let snapshot = runtime
            .evidence
            .read_provider_turn_snapshot(&thread_id.to_string(), &submission_id, 4)
            .await?;
        assert_eq!(snapshot.attempts.len(), 1);
        assert!(
            snapshot.attempts[0].receipt.is_some(),
            "original provider policy closes its own pre-send failure"
        );
        runtime.shutdown().await;
        Ok(())
    })
}

#[test]
fn retained_thread_handle_cannot_bypass_actual_manager_removal() -> Result<()> {
    run(async {
        let server = start_mock_server().await;
        let mut runtime = Runtime::new(&server, true).await?;
        let owner = policy(AppServerObjectiveTurnOwnerV1::new(runtime.memory.host()))?;
        let lease = policy(runtime.processor.bind_objective_turn_host(&owner.host()))?;
        let thread_id = runtime.thread().await?;
        let scope = policy(owner.thread(thread_id).await)?;
        let manager = scope
            .scope
            .runtime
            .upgrade()
            .expect("actual runtime")
            .manager
            .upgrade()
            .expect("actual manager");
        let retained = manager
            .remove_thread(&thread_id)
            .await
            .expect("actual loaded thread");
        let source = Source::new(runtime.evidence.clone(), false);
        assert!(
            scope
                .start_memory_turn_if_idle(
                    request("removed thread"),
                    &runtime.memory,
                    Arc::new(Factory(source.clone()))
                )
                .await
                .is_err()
        );
        assert!(source.scopes.lock().expect("factory not called").is_empty());
        assert!(
            !server
                .received_requests()
                .await
                .expect("HTTP observations")
                .iter()
                .any(|request| request.method == Method::POST
                    && request.url.path().ends_with("/responses"))
        );
        drop(lease);
        retained.shutdown_and_wait().await?;
        drop(retained);
        runtime.shutdown().await;
        Ok(())
    })
}

async fn removed_during_inner_gate(pause_body: bool) -> Result<()> {
    let server = start_mock_server().await;
    let mut runtime = Runtime::new(&server, true).await?;
    let owner = policy(AppServerObjectiveTurnOwnerV1::new(runtime.memory.host()))?;
    let lease = policy(runtime.processor.bind_objective_turn_host(&owner.host()))?;
    let thread_id = runtime.thread().await?;
    let scope = policy(owner.thread(thread_id).await)?;
    let manager = scope
        .scope
        .runtime
        .upgrade()
        .expect("actual runtime")
        .manager
        .upgrade()
        .expect("actual manager");
    let source = Source::new(runtime.evidence.clone(), /*pause_guard*/ !pause_body);
    if pause_body {
        source
            .body_release
            .acquire()
            .await
            .expect("pause original body observer")
            .forget();
    }
    let StartIfIdleSubmission::Started { turn_id } = policy(
        scope
            .start_memory_turn_if_idle(
                request("remove runtime during an awaited final-use gate"),
                &runtime.memory,
                Arc::new(Factory(source.clone())),
            )
            .await,
    )?
    else {
        anyhow::bail!("actual idle thread refused admission");
    };
    if pause_body {
        timeout(Duration::from_secs(10), source.body_entered.acquire())
            .await?
            .expect("inner body observer entered")
            .forget();
    } else {
        timeout(Duration::from_secs(10), source.guard_entered.acquire())
            .await?
            .expect("inner final-use guard entered")
            .forget();
    }
    // Keep the removed Arc alive. A weak-reference/ID check alone would pass.
    // The original map removal happens while the outer scope is suspended in
    // its inner gate, after its asynchronous current_thread check succeeded.
    let retained = manager
        .remove_thread(&thread_id)
        .await
        .expect("remove actual registered runtime");
    assert_eq!(
        retained.thread_extension_data().level_id(),
        thread_id.to_string()
    );
    if pause_body {
        source.body_release.add_permits(1);
    } else {
        source.guard_release.add_permits(1);
    }
    runtime.completed(thread_id, &turn_id).await?;
    assert_eq!(
        source
            .body
            .lock()
            .expect("inner body observation")
            .is_some(),
        pause_body
    );
    assert!(
        !server
            .received_requests()
            .await
            .expect("actual HTTP observations")
            .iter()
            .any(|request| request.method == Method::POST
                && request.url.path().ends_with("/responses"))
    );
    let original = runtime
        .evidence
        .read_provider_turn_snapshot(&thread_id.to_string(), &turn_id, 4)
        .await?;
    assert_eq!(original.attempts.len(), 1);
    assert!(
        original.attempts[0].receipt.is_some(),
        "original governance must close its actual attempt"
    );
    assert!(
        source
            .terminal
            .lock()
            .expect("same-attempt observer terminal")
            .is_some()
    );
    assert!(scope.scope.require_live().is_err());
    retained.shutdown_and_wait().await?;
    drop(retained);
    drop(lease);
    runtime.shutdown().await;
    Ok(())
}

#[test]
fn actual_manager_removal_during_inner_final_guard_prevents_http_with_retained_arc() -> Result<()> {
    run(removed_during_inner_gate(/*pause_body*/ false))
}

#[test]
fn actual_manager_removal_during_inner_body_observer_prevents_http_with_retained_arc() -> Result<()>
{
    run(removed_during_inner_gate(/*pause_body*/ true))
}
