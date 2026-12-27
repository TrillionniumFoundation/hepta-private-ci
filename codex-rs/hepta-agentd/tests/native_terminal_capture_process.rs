#![cfg(unix)]
//! Actual Agentd and Worker binaries, fixture provider/authorities. Passing this
//! proves reachable opt-in capture, not a real user deployment or useful work.

use pretty_assertions::assert_eq;
use std::sync::Arc;
use std::sync::atomic::Ordering;
use std::time::Duration;

use codex_hepta_contracts::Sha256Digest;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_learning_ledger::LedgerEvent;
use core_test_support::responses;

type TestResult<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

#[path = "support/native_capture_concurrent.rs"]
mod concurrent;
#[path = "support/native_capture_effect.rs"]
mod effect;
#[path = "support/native_capture_observer_endpoint.rs"]
mod endpoint;
#[path = "support/native_capture_process_host.rs"]
mod host;
#[path = "support/native_capture_driver_host.rs"]
mod legacy;
#[path = "support/native_capture_observer.rs"]
mod observer;
#[path = "../src/native_terminal_owners_test_support.rs"]
mod owners;
#[path = "support/native_capture_reply_loss.rs"]
mod reply_loss;
#[path = "support/native_capture_durable_response.rs"]
mod response;

fn successful(output: std::process::Output) -> TestResult<serde_json::Value> {
    if !output.status.success() {
        return Err(format!(
            "actual Worker failed {}: {}",
            output.status,
            String::from_utf8_lossy(&output.stderr)
        )
        .into());
    }
    Ok(serde_json::from_slice(&output.stdout)?)
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn actual_binaries_require_opt_in_and_live_owners_then_recover_only_exact_history()
-> TestResult<()> {
    let server = responses::start_mock_server().await;
    let mut host = host::ProcessHost::start(&server.uri()).await?;

    let default = response::mount_response(&server, "binary-default").await;
    let binding = host.admit(0).await?;
    let output = successful(host.worker(0, &binding, None).await?)?;
    assert_eq!(output["terminal_observed"], true);
    assert!(
        output.get("capture").is_none(),
        "default binary output remains unchanged"
    );
    assert_eq!(default.requests().len(), 1);

    let independent =
        observer::Observer::new(Arc::clone(&host.signing), std::task::Poll::Ready(()));
    let endpoint = endpoint::Endpoint::start(
        &host.root.path().join("observer"),
        Arc::clone(&independent),
        endpoint::ReplyMode::Immediate,
    )
    .await?;
    let binding = host.admit(1).await?;
    let provider = response::mount_response(&server, "binary-capture").await;
    let client = codex_hepta_agentd::NativeCaptureProcessClientV1::new(
        codex_hepta_agentd::native_capture_socket_path_v1(&host.identity.control_socket),
        host.descriptor_digest,
        Duration::from_secs(5),
    )?;
    let observer_client = endpoint.client(host.signing.principals[1].principal_id.clone())?;
    let crosses_trust_lease = client
        .preflight(codex_hepta_agentd::NativeCapturePreflightV1 {
            agent_id: host.identity.agent_id.clone(),
            spawn_generation: 1,
            operation_id: owners::id(&host.request_id(1))?,
            run_id: owners::id(&binding.run_id)?,
            handoff_revision: binding.expected_revision,
            context_digest: binding.context_digest.parse()?,
            envelope_digest: binding.envelope_digest.parse()?,
            native_payload_digest: owners::digest("undispatched-request"),
            model: "mock-model".into(),
            policy_id: host.policy.as_str().to_owned(),
            decision: codex_hepta_agentd::NativeCaptureDecisionWireV1 {
                original: host.originals[1].clone(),
            },
            observer_principal: host.signing.principals[1].principal_id.clone(),
            observer_endpoint_digest: observer_client.endpoint_digest(),
            deadline_ms: host.signing.distribution.expires_at + 1,
        })
        .await;
    assert!(crosses_trust_lease.is_err());
    assert!(
        crosses_trust_lease
            .err()
            .ok_or("expected trust lease refusal")?
            .to_string()
            .contains("configured trust lifetime")
    );
    assert_eq!(provider.requests().len(), 0);
    let mut tampered = host.originals[1].clone();
    tampered.evidence.signature[0] ^= 1;
    let bad_decision = host.capture_config(11, &endpoint, tampered, &host.policy)?;
    let rejected = host.worker(1, &binding, Some(&bad_decision)).await?;
    assert!(
        !rejected.status.success(),
        "changed historical signature must fail preflight"
    );
    assert_eq!(
        provider.requests().len(),
        0,
        "no provider dispatch before Generator admission"
    );
    assert_eq!(endpoint.submits.load(Ordering::SeqCst), 0);
    let wrong_policy = Sha256Digest::for_bytes(b"ungranted-source");
    let bad_source =
        host.capture_config(12, &endpoint, host.originals[1].clone(), &wrong_policy)?;
    assert!(
        !host
            .worker(1, &binding, Some(&bad_source))
            .await?
            .status
            .success()
    );
    assert_eq!(
        provider.requests().len(),
        0,
        "source refusal precedes provider dispatch"
    );

    let good = host.capture_config(1, &endpoint, host.originals[1].clone(), &host.policy)?;
    let captured = successful(host.worker(1, &binding, Some(&good)).await?)?;
    assert_eq!(captured["output"]["terminal_observed"], true);
    assert_eq!(captured["capture"]["state"], "known_commit");
    assert_eq!(
        captured["capture"]["receipt"]["state"],
        "witness_acknowledged"
    );
    assert_eq!(provider.requests().len(), 1);
    assert_eq!(endpoint.submits.load(Ordering::SeqCst), 1);
    let control = DurableInferenceControl::open(host.journal(1), 16_384)?;
    let original_record = control
        .native_capture_record(&host.request_id(1))?
        .ok_or("real binary durable capture")?
        .clone();
    assert!(
        original_record.response.is_some(),
        "signed intent is durable before Commit"
    );
    drop(control);
    endpoint.stop().await?;

    let reopened = successful(host.worker(1, &binding, Some(&good)).await?)?;
    assert_eq!(reopened["capture"]["state"], "historical_outcome_receipt");
    assert_eq!(
        reopened["capture"]["attempt_id"],
        captured["capture"]["attempt_id"]
    );
    assert_eq!(
        reopened["capture"]["receipt"]["event_digest"],
        captured["capture"]["receipt"]["event_digest"]
    );
    assert_eq!(
        provider.requests().len(),
        1,
        "worker restart must not repeat provider"
    );

    let loss = reply_loss::ReplyLoss::start(&codex_hepta_agentd::native_capture_socket_path_v1(
        &host.identity.control_socket,
    ))
    .await?;
    let lost_endpoint = endpoint::Endpoint::start(
        &host.root.path().join("observer-lost"),
        Arc::clone(&independent),
        endpoint::ReplyMode::Immediate,
    )
    .await?;
    let lost_binding = host.admit(2).await?;
    let lost_config =
        host.capture_config(2, &lost_endpoint, host.originals[2].clone(), &host.policy)?;
    let lost_provider = response::mount_response(&server, "binary-lost-commit-reply").await;
    let lost = successful(host.worker(2, &lost_binding, Some(&lost_config)).await?)?;
    assert_eq!(lost["capture"]["state"], "signed_intent_stored");
    assert_eq!(
        loss.commits.load(Ordering::SeqCst),
        1,
        "real owner committed before fixture dropped reply"
    );
    let control = DurableInferenceControl::open(host.journal(2), 16_384)?;
    let saved = control
        .native_capture_record(&host.request_id(2))?
        .ok_or("lost reply signed journal")?
        .clone();
    assert!(saved.response.is_some());
    drop(control);
    lost_endpoint.stop().await?;
    let recovered = successful(host.worker(2, &lost_binding, Some(&lost_config)).await?)?;
    assert_eq!(recovered["capture"]["state"], "historical_outcome_receipt");
    assert_eq!(recovered["capture"]["attempt_id"], saved.request.attempt_id);
    assert_eq!(
        loss.commits.load(Ordering::SeqCst),
        1,
        "no Commit retry or fresh preparation after loss"
    );
    assert_eq!(lost_provider.requests().len(), 1);
    let control = DurableInferenceControl::open(host.journal(2), 16_384)?;
    assert_eq!(
        control.native_capture_record(&host.request_id(2))?,
        Some(&saved)
    );
    drop(control);
    loss.stop().await?;

    concurrent::capture_two(&host, &server, Arc::clone(&independent)).await?;

    let revoke_endpoint = endpoint::Endpoint::start(
        &host.root.path().join("observer-revoke"),
        Arc::clone(&independent),
        endpoint::ReplyMode::HoldAfterPersist,
    )
    .await?;
    let revoke_binding = host.admit(3).await?;
    let revoke_config =
        host.capture_config(3, &revoke_endpoint, host.originals[3].clone(), &host.policy)?;
    let revoked_provider = response::mount_response(&server, "binary-revoked").await;
    let revoke = async {
        tokio::time::timeout(Duration::from_secs(15), revoke_endpoint.saved.notified()).await?;
        host.revoke().await?;
        revoke_endpoint.release.notify_one();
        Ok::<(), Box<dyn std::error::Error + Send + Sync>>(())
    };
    let (output, revocation) = tokio::join!(
        host.worker(3, &revoke_binding, Some(&revoke_config)),
        revoke
    );
    revocation?;
    let revoked = successful(output?)?;
    assert_eq!(revoked["output"]["terminal_observed"], true);
    assert_eq!(revoked["capture"]["state"], "signed_intent_stored");
    assert_eq!(revoked_provider.requests().len(), 1);
    assert_eq!(revoke_endpoint.submits.load(Ordering::SeqCst), 1);
    let withdrawn_binding = host.admit(4).await?;
    let withdrawn_config =
        host.capture_config(4, &revoke_endpoint, host.originals[4].clone(), &host.policy)?;
    let withdrawn_provider =
        response::mount_response(&server, "binary-withdrawn-before-dispatch").await;
    let withdrawn = host
        .worker(4, &withdrawn_binding, Some(&withdrawn_config))
        .await?;
    assert!(
        !withdrawn.status.success(),
        "startup grant cannot replace a current preflight read"
    );
    assert_eq!(withdrawn_provider.requests().len(), 0);
    assert_eq!(revoke_endpoint.submits.load(Ordering::SeqCst), 1);
    revoke_endpoint.stop().await?;
    let history = successful(host.worker(1, &binding, Some(&good)).await?)?;
    assert_eq!(
        history["capture"]["state"], "historical_outcome_receipt",
        "revocation does not erase the original historical fact"
    );
    let control = DurableInferenceControl::open(host.journal(1), 16_384)?;
    assert_eq!(
        control.native_capture_record(&host.request_id(1))?,
        Some(&original_record)
    );
    drop(control);
    let records = host.stop_and_records().await?;
    assert_eq!(
        records.len(),
        11,
        "seven seeded Decisions and exactly four admitted Outcomes"
    );
    let outcomes = records
        .iter()
        .filter_map(|row| match &row.event {
            LedgerEvent::AuthenticatedOutcomeV2(value) => Some(value),
            _ => None,
        })
        .collect::<Vec<_>>();
    assert_eq!(outcomes.len(), 4);
    assert_eq!(
        outcomes[0].value, None,
        "provider completion is not measured useful work"
    );
    assert_eq!(independent.calls.load(Ordering::SeqCst), 5);
    Ok(())
}
