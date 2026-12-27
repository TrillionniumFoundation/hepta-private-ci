#![cfg(target_os = "linux")]
//! Live explicit Generator admission through both actual executables. Fixtures
//! supply legitimate signatures; no fixture inserts these Decisions directly.

use pretty_assertions::assert_eq;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::atomic::Ordering;
use std::time::Duration;

use codex_hepta_agentd::*;
use codex_hepta_learning_ledger::*;
use codex_hepta_types::Digest32;
use core_test_support::responses;
use tokio::process::Command;

type TestResult<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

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

fn command_config(
    host: &host::ProcessHost,
    name: &str,
    original: NativeCaptureDecisionAdmissionV1,
) -> TestResult<(PathBuf, Digest32)> {
    let bytes = serde_json::to_vec(&serde_json::json!({
        "schema":"hepta.worker.capture-decision.v1", "agentd_socket":host.identity.control_socket,
        "owner_descriptor_digest":host.descriptor_digest.to_string(), "timeout_ms":5000,
        "original":original,
    }))?;
    let path = host.root.path().join(format!("decision-{name}.json"));
    host::write_private(&path, &bytes)?;
    Ok((path, Digest32::of_bytes(&bytes)))
}

async fn command(
    config: &(PathBuf, Digest32),
    operation: &str,
) -> TestResult<std::process::Output> {
    let executable = codex_utils_cargo_bin::cargo_bin("hepta-infer-worker")?;
    let mut child = Command::new(executable);
    child
        .args(["capture-decision", "--operation", operation, "--config"])
        .arg(&config.0)
        .arg("--config-digest")
        .arg(config.1.to_string())
        .kill_on_drop(true);
    Ok(tokio::time::timeout(Duration::from_secs(10), child.output()).await??)
}

async fn head(
    host: &host::ProcessHost,
    client: &NativeCaptureProcessClientV1,
) -> TestResult<HistoricalAppendReceiptV1> {
    let reply = client
        .historical_decision(
            owners::digest("native-ledger-binding"),
            NativeCaptureDecisionWireV1 {
                original: host.originals[6].clone(),
            },
        )
        .await?;
    let SharedTerminalRuntimeReplyV1::HistoricalAppend(Some(receipt)) = reply else {
        return Err("original seed witness frontier unavailable".into());
    };
    Ok(*receipt)
}

async fn live_run(
    host: &mut host::ProcessHost,
    name: &str,
    predecessor: Digest32,
) -> TestResult<(
    usize,
    codex_hepta_infer_worker_host::native_app_server::NativeIntelligenceRunBinding,
    NativeCaptureDecisionAdmissionV1,
)> {
    let mut decision = owners::decision(name)?;
    // This is the original live run's canonical snapshot commitment used by
    // this explicit fixture. The real owner must read back and compare it.
    decision.run_snapshot_digest = owners::digest("artifacts");
    let evidence = host.signing.sign(
        LearningEvidenceRoleV1::Generator,
        &decision_signing_payload_v2(&decision)?,
    )?;
    let index = host.originals.len();
    host.originals.push(NativeTerminalDecisionV1 {
        predecessor,
        decision,
        evidence,
    });
    let binding = host.admit(index).await?;
    let request = NativeCaptureDecisionAdmissionV1 {
        agent_id: host.identity.agent_id.clone(),
        spawn_generation: 1,
        ledger_binding: owners::digest("native-ledger-binding"),
        run_id: owners::id(&binding.run_id)?,
        handoff_revision: binding.expected_revision,
        context_digest: binding.context_digest.parse()?,
        envelope_digest: binding.envelope_digest.parse()?,
        policy_id: host.policy.as_str().to_owned(),
        decision: NativeCaptureDecisionWireV1 {
            original: host.originals[index].clone(),
        },
        deadline_ms: owners::now_ms()? + 20_000,
    };
    Ok((index, binding, request))
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn actual_binaries_admit_new_signed_decisions_and_unknown_replies_only_read_original_history()
-> TestResult<()> {
    let server = responses::start_mock_server().await;
    let mut host = host::ProcessHost::start(&server.uri()).await?;
    let client = NativeCaptureProcessClientV1::new(
        native_capture_socket_path_v1(&host.identity.control_socket),
        host.descriptor_digest,
        Duration::from_secs(5),
    )?;
    let before = head(&host, &client).await?;
    assert_eq!(before.witness.anchor.sequence, 7);
    let (first_index, first_binding, first) = live_run(
        &mut host,
        "live-decision-first",
        before.witness.anchor.chain_digest,
    )
    .await?;
    let independent =
        observer::Observer::new(Arc::clone(&host.signing), std::task::Poll::Ready(()));
    let observer = endpoint::Endpoint::start(
        &host.root.path().join("live-observer"),
        Arc::clone(&independent),
        endpoint::ReplyMode::Immediate,
    )
    .await?;
    let first_capture = host.capture_config(
        first_index,
        &observer,
        host.originals[first_index].clone(),
        &host.policy,
    )?;
    let first_provider = response::mount_response(&server, "live-first-provider").await;

    // A perfectly legitimate signature is not a witnessed prior Decision.
    let premature = host
        .worker(first_index, &first_binding, Some(&first_capture))
        .await?;
    assert!(!premature.status.success());
    assert!(String::from_utf8_lossy(&premature.stderr).contains("original Decision missing"));
    assert_eq!(first_provider.requests().len(), 0);
    assert_eq!(observer.submits.load(Ordering::SeqCst), 0);

    let mut invalid = Vec::new();
    let mut changed = first.clone();
    changed.context_digest = owners::digest("different-live-context");
    invalid.push(("context", changed));
    let mut changed = first.clone();
    changed.handoff_revision += 1;
    invalid.push(("revision", changed));
    let mut changed = first.clone();
    changed.spawn_generation += 1;
    invalid.push(("generation", changed));
    let mut changed = first.clone();
    changed.decision.original.decision.run_snapshot_digest =
        owners::digest("different-validly-signed-snapshot");
    changed.decision.original.evidence = host.signing.sign(
        LearningEvidenceRoleV1::Generator,
        &decision_signing_payload_v2(&changed.decision.original.decision)?,
    )?;
    invalid.push(("snapshot", changed));
    let mut changed = first.clone();
    changed.decision.original.evidence.signature[0] ^= 1;
    invalid.push(("signature", changed));
    let mut changed = first.clone();
    changed.policy_id = owners::digest("not-the-live-Replay-grant").to_string();
    invalid.push(("source", changed));
    let mut changed = first.clone();
    changed.decision.original.predecessor = owners::digest("different-predecessor");
    invalid.push(("predecessor", changed));
    let mut changed = first.clone();
    changed.deadline_ms = owners::now_ms()? - 1;
    invalid.push(("deadline", changed));
    for (name, changed) in invalid {
        let config = command_config(&host, name, changed)?;
        let result = command(&config, "admit").await?;
        assert!(!result.status.success(), "invalid {name} was admitted");
        assert_eq!(
            head(&host, &client).await?,
            before,
            "invalid {name} changed witness history"
        );
    }
    assert_eq!(first_provider.requests().len(), 0);
    let first_config = command_config(&host, "first", first)?;
    let original_bytes = std::fs::read(&first_config.0)?;
    let admitted = successful(command(&first_config, "admit").await?)?;
    assert_eq!(admitted["receipt"]["state"], "witness_acknowledged");
    assert_eq!(admitted["receipt"]["sequence"], 8);
    let first_history = successful(command(&first_config, "history").await?)?;
    assert_eq!(
        first_history["receipt"]["state"],
        "historical_decision_receipt"
    );
    assert_eq!(
        first_history["receipt"]["event_digest"],
        admitted["receipt"]["event_digest"]
    );
    assert_eq!(std::fs::read(&first_config.0)?, original_bytes);
    assert_eq!(
        first_provider.requests().len(),
        0,
        "Decision command has no provider caller"
    );
    let captured = successful(
        host.worker(first_index, &first_binding, Some(&first_capture))
            .await?,
    )?;
    assert_eq!(captured["capture"]["state"], "known_commit");
    assert_eq!(captured["capture"]["receipt"]["sequence"], 9);
    assert_eq!(first_provider.requests().len(), 1);

    let current = head(&host, &client).await?;
    let (second_index, second_binding, second) = live_run(
        &mut host,
        "live-decision-lost",
        current.witness.anchor.chain_digest,
    )
    .await?;
    let second_config = command_config(&host, "lost", second)?;
    let second_bytes = std::fs::read(&second_config.0)?;
    let proxy = reply_loss::ReplyLoss::start(&native_capture_socket_path_v1(
        &host.identity.control_socket,
    ))
    .await?;
    let lost = command(&second_config, "admit").await?;
    assert!(!lost.status.success());
    assert!(String::from_utf8_lossy(&lost.stderr).contains("query history"));
    assert_eq!(proxy.decisions.load(Ordering::SeqCst), 1);
    let recovered = successful(command(&second_config, "history").await?)?;
    assert_eq!(recovered["receipt"]["state"], "historical_decision_receipt");
    assert_eq!(recovered["receipt"]["sequence"], 10);
    assert_eq!(
        proxy.decisions.load(Ordering::SeqCst),
        1,
        "history cannot resend admission"
    );
    assert_eq!(
        proxy.prepares.load(Ordering::SeqCst),
        0,
        "Decision recovery cannot prepare a terminal"
    );
    assert_eq!(std::fs::read(&second_config.0)?, second_bytes);
    proxy.stop().await?;
    let second_provider = response::mount_response(&server, "live-second-provider").await;
    let second_capture = host.capture_config(
        second_index,
        &observer,
        host.originals[second_index].clone(),
        &host.policy,
    )?;
    let captured = successful(
        host.worker(second_index, &second_binding, Some(&second_capture))
            .await?,
    )?;
    assert_eq!(captured["capture"]["state"], "known_commit");
    assert_eq!(second_provider.requests().len(), 1);

    let current = head(&host, &client).await?;
    let (_, _, withdrawn) = live_run(
        &mut host,
        "live-decision-withdrawn",
        current.witness.anchor.chain_digest,
    )
    .await?;
    let withdrawn_config = command_config(&host, "withdrawn", withdrawn)?;
    host.revoke().await?;
    assert!(!command(&withdrawn_config, "admit").await?.status.success());
    assert_eq!(head(&host, &client).await?, current);
    let absent = successful(command(&withdrawn_config, "history").await?)?;
    assert_eq!(absent["receipt"]["state"], "no_receipt_observed");
    let after_revoke = successful(command(&second_config, "history").await?)?;
    assert_eq!(
        after_revoke["receipt"]["event_digest"],
        recovered["receipt"]["event_digest"]
    );
    assert_eq!(
        after_revoke["receipt"]["sequence"],
        recovered["receipt"]["sequence"]
    );
    assert_eq!(observer.submits.load(Ordering::SeqCst), 2);
    assert_eq!(first_provider.requests().len(), 1);
    assert_eq!(second_provider.requests().len(), 1);
    observer.stop().await?;
    let records = host.stop_and_records().await?;
    assert_eq!(
        records.len(),
        11,
        "seven old Decisions + two live Decisions + two Outcomes"
    );
    assert_eq!(
        records[7].predecessor_chain_digest,
        before.witness.anchor.chain_digest
    );
    assert!(
        matches!(&records[7].event, LedgerEvent::AuthenticatedDecisionV2(value)
        if value.episode_id == host.originals[first_index].decision.episode_id
        && value.generator_authority_epoch == 7)
    );
    assert_eq!(
        records
            .iter()
            .filter(|row| matches!(row.event, LedgerEvent::AuthenticatedOutcomeV2(_)))
            .count(),
        2
    );
    Ok(())
}
