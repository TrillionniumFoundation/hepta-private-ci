#![cfg(test)]
#![cfg(unix)]
//! Original signed ObjectiveStart validity bounds the real pending provider.
//! Independent local fixtures keep synthetic qualification and DENY_ALL authority.
use codex_hepta_agentd::*;
use codex_hepta_types::Digest32;
use core_test_support::responses;
use std::io::Write;
use std::time::Duration;
use std::time::Instant;

type TestResult<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;
#[path = "support/native_capture_effect.rs"]
mod effect;
#[path = "support/native_capture_driver_host.rs"]
pub mod host;
#[path = "support/native_capture_observer.rs"]
pub mod observer;
#[path = "../src/native_terminal_owners_test_support.rs"]
pub mod owners;
#[path = "support/native_capture_durable_response.rs"]
pub mod response;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn canonical_provider_wait_ends_at_original_authbus_expiry() -> TestResult<()> {
    tokio::task::LocalSet::new()
        .run_until(run_wait(WaitCase::AuthExpiry))
        .await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn canonical_provider_wait_ends_at_original_durable_deadline() -> TestResult<()> {
    tokio::task::LocalSet::new()
        .run_until(run_wait(WaitCase::DurableDeadline))
        .await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn canonical_provider_successful_late_return_is_refused_before_runner() -> TestResult<()> {
    tokio::task::LocalSet::new()
        .run_until(run_wait(WaitCase::LateReturn))
        .await
}

#[derive(Clone, Copy, PartialEq)]
enum WaitCase {
    AuthExpiry,
    DurableDeadline,
    LateReturn,
}

async fn run_wait(case: WaitCase) -> TestResult<()> {
    let server = responses::start_mock_server().await;
    // The deadline is part of the semantic identity: bind it before creating
    // policy/trust/learning owners, then approach that unchanged original bound.
    let deadline_ms = owners::now_ms()? + 15_000;
    let deadline =
        time::OffsetDateTime::from_unix_timestamp_nanos(i128::from(deadline_ms) * 1_000_000)?
            .format(&time::format_description::well_known::Rfc3339)?;
    let mut host = if case == WaitCase::DurableDeadline {
        host::DriverHost::start_canonical_learning_with_deadline(&server.uri(), &deadline).await?
    } else {
        host::DriverHost::start_canonical_learning(&server.uri()).await?
    };
    let bound_objective = host.original.decision.objective_digest;
    let before = host.records().await?;
    let before_calls = host.canonical_provider_calls()?;
    let root = host.root.path().to_path_buf();
    let learning_bytes = || -> TestResult<Vec<Vec<u8>>> {
        ["ledger", "witness"]
            .into_iter()
            .map(|name| Ok(std::fs::read(root.join("learning").join(name))?))
            .collect()
    };
    let before_learning = learning_bytes()?;
    if case == WaitCase::DurableDeadline {
        let until_window = deadline_ms
            .checked_sub(owners::now_ms()? + 1_200)
            .ok_or("fixture initialization missed its original deadline window")?;
        tokio::time::sleep(Duration::from_millis(until_window)).await;
    }
    let now = owners::now_ms()?;
    let expires_at_ms = now
        + if case == WaitCase::DurableDeadline {
            30_000
        } else {
            1_200
        };
    let (run_id, label, mode) = match case {
        WaitCase::AuthExpiry => (
            "canonical.wait.expiry",
            "authbus-expiry",
            host::provider_wait::WaitMode::Cooperative,
        ),
        WaitCase::DurableDeadline => (
            "canonical.wait.deadline",
            "durable-deadline",
            host::provider_wait::WaitMode::Cooperative,
        ),
        WaitCase::LateReturn => (
            "canonical.wait.late",
            "late-successful-return",
            host::provider_wait::WaitMode::SuccessfulLateReturn,
        ),
    };
    let (wait, request) =
        host.hold_canonical_request(run_id, /*sequence*/ 2, expires_at_ms, mode)?;
    let original_request = request.clone();
    let request_digest = Digest32::of_bytes(&serde_json::to_vec(&original_request)?);
    let client = AgentdClient::new(
        host.identity.control_socket.clone(),
        host.identity.agent_id.clone(),
        host.identity.spawn_generation,
    )?;
    let started = Instant::now();
    let mut pending =
        tokio::task::spawn_local(async move { client.objective_start(request).await });
    let record = tokio::time::timeout(Duration::from_secs(/*secs*/ 2), wait.entered()).await??;
    assert_eq!(record.authentication.expires_at_ms, expires_at_ms);
    assert_eq!(record.snapshot.objective_digest, bound_objective);
    if case == WaitCase::DurableDeadline {
        assert_eq!(
            record.admission.deadline_unix_micros.div_ceil(1_000),
            deadline_ms
        );
    }
    let journal_path = host
        .identity
        .home_root
        .join("objective-run-start-v1/journal.bin");
    let original_journal = std::fs::read(&journal_path)?;
    // The admission deadline now races an isolated blocking worker. The host
    // can correctly refuse at expiry while a non-yielding poll is still active.
    // Both events must finish before cleanup, under ONE original harness cap.
    let limit = tokio::time::Instant::from_std(started) + Duration::from_millis(/*millis*/ 2_400);
    let within = tokio::time::timeout_at(limit, &mut pending).await;
    let elapsed_ms = started.elapsed().as_millis();
    let reply_observed_at_ms = owners::now_ms()?;
    let dropped_at_reply = wait.finished();
    let completed_within_harness_budget = within.is_ok();
    let dropped_before_cleanup = completed_within_harness_budget
        && tokio::time::timeout_at(limit, wait.wait_finished()).await.is_ok()
        && wait.finished()
        && tokio::time::Instant::now() <= limit;
    let finished_observed_at_ms = owners::now_ms()?;
    let result = match within {
        Ok(joined) => joined?,
        Err(_) => {
            wait.release_for_cleanup();
            tokio::time::timeout(Duration::from_secs(/*secs*/ 2), pending).await??
        }
    };
    let effective_valid_until_ms = record
        .authentication
        .expires_at_ms
        .min(record.admission.deadline_unix_micros.div_ceil(1_000));
    let typed_refusal = matches!(&result, Err(AgentdError::IntelligenceInvocationExpired));
    let error = result.as_ref().err().map(ToString::to_string);
    let client = AgentdClient::new(
        host.identity.control_socket.clone(),
        host.identity.agent_id.clone(),
        host.identity.spawn_generation,
    )?;
    let absent_run = client.run_status(run_id.into()).await?.is_none();
    let original_absent = matches!(
        host.handle
            .call(SharedTerminalRuntimeRequestV1::RetainedPolicyDecision {
                episode_id: owners::id(run_id)?,
            })
            .await?,
        SharedTerminalRuntimeReplyV1::RetainedPolicyDecision(None)
    );
    let records_after_refusal = host.records().await?;
    let learning_unchanged = learning_bytes()? == before_learning;
    let publication_unchanged = std::fs::read(&journal_path)? == original_journal;
    // Retry the original request bytes, with no renewed signature or deadline.
    let retry = client.objective_start(original_request.clone()).await;
    let retry_unchanged =
        std::fs::read(&journal_path)? == original_journal && learning_bytes()? == before_learning;
    let calls_after_retry = host.canonical_provider_calls()?;
    let request_unchanged =
        Digest32::of_bytes(&serde_json::to_vec(&original_request)?) == request_digest;
    let retained_original = host
        .handle
        .call(SharedTerminalRuntimeRequestV1::RetainedPolicyDecision {
            episode_id: host.original.decision.episode_id.clone(),
        })
        .await?;
    let retained_original_unchanged = matches!(
        retained_original, SharedTerminalRuntimeReplyV1::RetainedPolicyDecision(Some(original))
            if *original == host.original
    );
    let health_ready = client.health().await?.ready;
    let healthy = host
        .admit_canonical_run("canonical.after.wait", /*sequence*/ 3)
        .await;
    let healthy_error = healthy.as_ref().err().map(ToString::to_string);
    let after_healthy = host.records().await?;
    let after_followup_calls = host.canonical_provider_calls()?;
    let publication_after_followup_unchanged = std::fs::read(&journal_path)? == original_journal;
    let learning_after_followup_unchanged = learning_bytes()? == before_learning;
    let healthy_ready = healthy.is_ok()
        && host
            .objective_admission
            .as_ref()
            .is_some_and(|receipt| receipt.disposition == "canonical_ready");
    let (constructed_at_ms, returned_at_ms) = wait.returned_times();
    let mut receipt = serde_json::json!({
            "stage":"actual-objective-provider-wait","case":label,
            "objective_digest":record.snapshot.objective_digest.to_string(),
            "bound_objective_digest":bound_objective.to_string(),
            "deadline_configured_before_host":case == WaitCase::DurableDeadline,
            "provider_constructed_at_ms":constructed_at_ms,
            "provider_returned_at_ms":returned_at_ms,
            "retained_original_unchanged":retained_original_unchanged,"health_ready":health_ready,
            "run_id":record.snapshot.run_id.to_string(),
            "original_expiry_ms":record.authentication.expires_at_ms,
            "original_deadline_us":record.admission.deadline_unix_micros,
            "original_request_digest":request_digest.to_string(),
            "completed_within_harness_budget":completed_within_harness_budget,
            "provider_future_dropped_before_cleanup":dropped_before_cleanup,
            "cleanup_release_required":!completed_within_harness_budget,
            "effective_valid_until_ms":effective_valid_until_ms,
            "reply_observed_at_ms":reply_observed_at_ms,
            "response_after_validity_ms":reply_observed_at_ms.saturating_sub(effective_valid_until_ms),
            "harness_grace_ms":2_400,
            "elapsed_ms":elapsed_ms,"typed_refusal":typed_refusal,"error":error,"absent_run":absent_run,
            "original_policy_absent":original_absent,
            "learning_unchanged":learning_unchanged,
            "publication_unchanged":publication_unchanged,
            "retry_error":retry.as_ref().err().map(ToString::to_string),
            "retry_unchanged":retry_unchanged,"request_unchanged":request_unchanged,
            "provider_calls_before":before_calls,"provider_calls_after_retry":calls_after_retry,
            "records_before":before.len(),"records_after_refusal":records_after_refusal.len(),
            "healthy_next_ready":healthy_ready,"healthy_next_error":healthy_error,
            "records_after_healthy":after_healthy.len(),"authority":"DENY_ALL",
            "provider_calls_after_followup":after_followup_calls,
            "publication_after_followup_unchanged":publication_after_followup_unchanged,
            "learning_after_followup_unchanged":learning_after_followup_unchanged,
        });
    receipt["provider_finished_at_reply"] = dropped_at_reply.into();
    receipt["provider_finish_observed_at_ms"] = finished_observed_at_ms.into();
    evidence(label, receipt)?;
    host.shutdown().await;
    assert!(
        completed_within_harness_budget,
        "provider still pending beyond test timeout; actual result after cleanup: {error:?}"
    );
    assert!(dropped_before_cleanup);
    assert!(typed_refusal);
    assert!(error.as_ref().is_some_and(|message| {
        message.contains("agentd.intelligence.invocation.validity_expired")
    }));
    assert!(absent_run && original_absent && learning_unchanged && publication_unchanged);
    assert_eq!(records_after_refusal, before);
    assert!(retry.is_err() && retry_unchanged && request_unchanged);
    let expected_calls = before_calls + usize::from(case == WaitCase::LateReturn);
    assert_eq!(calls_after_retry, expected_calls);
    assert!(health_ready && retained_original_unchanged);
    if case == WaitCase::DurableDeadline {
        assert!(!healthy_ready);
        assert!(
            healthy_error
                .as_ref()
                .is_some_and(|error| error.contains("DeadlineExpired"))
        );
        assert_eq!(
            after_healthy, before,
            "the same expired objective cannot be renewed"
        );
        assert_eq!(after_followup_calls, expected_calls);
        assert!(publication_after_followup_unchanged && learning_after_followup_unchanged);
    } else {
        assert!(healthy_ready, "{healthy_error:?}");
        assert_eq!(after_healthy.len(), before.len() + 1);
    }
    if case == WaitCase::LateReturn {
        assert!(constructed_at_ms < effective_valid_until_ms);
        assert!(returned_at_ms >= effective_valid_until_ms);
        assert!(returned_at_ms <= finished_observed_at_ms);
    }
    Ok(())
}

fn evidence(case: &str, value: serde_json::Value) -> TestResult<()> {
    if let Some(path) = std::env::var_os("HEPTA_CANONICAL_WAIT_EVIDENCE_DIR") {
        let directory = std::path::PathBuf::from(path);
        std::fs::create_dir_all(&directory)?;
        let mut file = std::fs::OpenOptions::new()
            .create(/*create*/ true)
            .append(/*append*/ true)
            .open(directory.join(format!("{case}.jsonl")))?;
        writeln!(file, "{value}")?;
        file.sync_all()?;
    }
    Ok(())
}
