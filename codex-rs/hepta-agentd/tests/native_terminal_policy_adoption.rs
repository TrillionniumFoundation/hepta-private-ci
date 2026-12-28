#![cfg(test)]
#![cfg(unix)]
//! Real native Outcome -> covered training -> explicit owner CAS -> next canonical use.
//! Credentials, model qualification and the exact-output oracle are local fixtures.
use codex_hepta_agentd::*;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_worker_host::native_app_server::NativeLearningCaptureV1;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::FixedQ32;
use core_test_support::responses;
use std::sync::Arc;
use std::sync::atomic::Ordering;
use std::time::Duration;
use tokio_util::sync::CancellationToken;

type TestResult<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;
#[path = "support/native_direct_pair_owner_probe.rs"]
mod direct_pair_owner_probe;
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
#[path = "support/native_canonical_training.rs"]
mod training;

const EXPECTED: &str = "physical durable-capture qualification";

fn evidence(label: &str, value: serde_json::Value) -> TestResult<()> {
    use std::io::Write;
    if let Some(root) = std::env::var_os("HEPTA_NATIVE_POLICY_EVIDENCE_DIR") {
        let root = std::path::PathBuf::from(root);
        if !root.is_absolute() {
            return Err("evidence root must be absolute".into());
        }
        std::fs::create_dir_all(&root)?;
        let mut file = std::fs::OpenOptions::new()
            .create(/*create*/ true)
            .append(/*append*/ true)
            .open(root.join(format!("{label}.jsonl")))?;
        writeln!(file, "{value}")?;
        file.sync_all()?;
    }
    Ok(())
}

async fn head(host: &host::DriverHost) -> TestResult<codex_hepta_types::Digest32> {
    let SharedTerminalRuntimeReplyV1::Snapshot(snapshot) = host
        .handle
        .call(SharedTerminalRuntimeRequestV1::Snapshot)
        .await?
    else {
        return Err("current head".into());
    };
    Ok(snapshot.head_digest)
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn canonical_native_owner_adopts_once_and_next_provider_consumes_changed_prediction()
-> TestResult<()> {
    tokio::task::LocalSet::new()
        .run_until(adopt_and_use())
        .await
}

async fn adopt_and_use() -> TestResult<()> {
    let server = responses::start_mock_server().await;
    let physical_first = response::mount_response(&server, "learning-first").await;
    let mut host = host::DriverHost::start_canonical_learning(&server.uri()).await?;
    direct_pair_owner_probe::retain_root(&mut host)?;
    let owner = Arc::clone(host.policy_owner.as_ref().ok_or("explicit owner absent")?);
    let baseline = owner.snapshot()?;
    assert!(
        AgentdIntuitionPolicyOwnerV1::new(Arc::clone(baseline.host())).is_err(),
        "a second selection owner cannot share the writer"
    );
    let direct_pair_probe = direct_pair_owner_probe::Probe::before_adoption(&host).await?;
    let first_original = host.original.clone();
    let observer = observer::Observer::new(
        Arc::clone(&host.signing),
        observer::ObserverMode::ExactOutput(EXPECTED.into()),
    );
    let learning = host
        .learning(Arc::clone(&observer), Duration::from_secs(/*secs*/ 5))
        .await?;
    let mut control = DurableInferenceControl::open(
        host.root.path().join("actual-owner-learning.journal"),
        /*capacity*/ 8,
    )?;
    let mut request = host.request();
    request.prompt = format!("Return exactly: {EXPECTED}");
    let first = host
        .driver
        .run_intelligence_with_learning(
            &mut control,
            request,
            Some(&learning),
            &CancellationToken::new(),
        )
        .await?;
    assert!(first.output.succeeded());
    assert!(matches!(
        first.capture,
        NativeLearningCaptureV1::Acknowledged(_)
    ));
    assert_eq!(first.output.output, EXPECTED);
    assert_eq!(physical_first.requests().len(), 1);
    assert_eq!(observer.calls.load(Ordering::SeqCst), 1);
    let records = host.records().await?;
    let LedgerEvent::AuthenticatedOutcomeV2(outcome) = &records[1].event else {
        return Err("real independent Outcome".into());
    };
    assert_eq!(outcome.value, Some(FixedQ32::ONE));
    evidence(
        "adoption",
        serde_json::json!({
            "stage":"independent-physical-outcome","records":records.len(),
            "observed_output_digest":codex_hepta_types::Digest32::of_bytes(first.output.output.as_bytes()).to_string(),
            "value_raw":outcome.value.map(codex_hepta_types::FixedQ32::raw),
            "owner_revision":owner.snapshot()?.revision().revision()
        }),
    )?;
    let trained = training::train(&host).await?;
    assert_eq!(
        owner.snapshot()?.revision().revision(),
        0,
        "training, publication and loaded predictions do not adopt"
    );
    let model_digest = trained.candidate.artifact().artifact_digest;
    let invalid = host::handoff::prepare(
        &host,
        /*generation*/ 3,
        model_digest,
        FixedQ32::ONE,
        "invalid-generation",
    )?;
    assert!(matches!(
        host.handle
            .call(SharedTerminalRuntimeRequestV1::AdoptPolicy {
                expected: baseline.revision().clone(),
                host: invalid.host,
                prepared: Box::new(invalid.prepared),
                model: trained.model.clone(),
                sensor: owners::id("canonical.trained-state")?,
                action: owners::id("read")?,
            })
            .await,
        Err(SharedTerminalRuntimeErrorV1::Binding(
            "policy model identity"
        ))
    ));
    assert_eq!(owner.snapshot()?.revision().revision(), 0);
    let before = host::handoff::prepare(
        &host,
        baseline.revision().generation().get(),
        baseline.revision().model_artifact_digest(),
        FixedQ32::from_raw(/*raw*/ 17),
        "old-before",
    )?;
    let after = host::handoff::prepare(
        &host,
        baseline.revision().generation().get(),
        baseline.revision().model_artifact_digest(),
        FixedQ32::from_raw(/*raw*/ 17),
        "old-after",
    )?;
    let prior_original = NativeTerminalDecisionV1 {
        predecessor: head(&host).await?,
        decision: before
            .prepared
            .production_decision()
            .ok_or("old prepared original")?
            .clone(),
        evidence: before.evidence.clone(),
    };
    let old_after_original = NativeTerminalDecisionV1 {
        predecessor: prior_original.predecessor,
        decision: after
            .prepared
            .production_decision()
            .ok_or("old pending original")?
            .clone(),
        evidence: after.evidence.clone(),
    };
    let old_ack = baseline.host().commit_v3(
        &host.identity.agent_id,
        host.identity.spawn_generation,
        before.prepared,
        prior_original.predecessor,
        Some(before.evidence),
        owners::now_ms()?,
    )?;
    assert!(
        old_ack.learning.is_some(),
        "old prepared may commit before handoff"
    );
    let replacement = host::handoff::prepare(
        &host,
        /*generation*/ 2,
        model_digest,
        FixedQ32::ONE,
        "qualified-replacement",
    )?;
    let request = || {
        Ok::<_, Box<dyn std::error::Error + Send + Sync>>(
            SharedTerminalRuntimeRequestV1::AdoptPolicy {
                expected: baseline.revision().clone(),
                host: Arc::clone(&replacement.host),
                prepared: Box::new(replacement.prepared.clone()),
                model: trained.model.clone(),
                sensor: owners::id("canonical.trained-state")?,
                action: owners::id("read")?,
            },
        )
    };
    let (left, right) = tokio::join!(host.handle.call(request()?), host.handle.call(request()?));
    let receipt = match (left, right) {
        (
            Ok(SharedTerminalRuntimeReplyV1::PolicyAdopted(receipt)),
            Err(SharedTerminalRuntimeErrorV1::Binding("stale policy revision")),
        )
        | (
            Err(SharedTerminalRuntimeErrorV1::Binding("stale policy revision")),
            Ok(SharedTerminalRuntimeReplyV1::PolicyAdopted(receipt)),
        ) => receipt,
        _ => {
            return Err(
                "competing CAS did not produce exactly one adoption and one stale refusal".into(),
            );
        }
    };
    let selected = owner.snapshot()?;
    assert_eq!(selected.revision().revision(), 1);
    assert_eq!(selected.revision().generation().get(), 2);
    assert_eq!(selected.revision().model_artifact_digest(), model_digest);
    assert_eq!(selected.qualification(), Some(&replacement.prepared));
    direct_pair_probe.after_actual_adoption(&host).await?;
    let recovered = selected.handoff().ok_or("retained adoption receipt")?;
    assert_eq!(recovered.admitted_at, receipt.admitted_at);
    assert_eq!(recovered.prepared_digest, receipt.prepared_digest);
    assert_eq!(recovered.learning_head, receipt.learning_head);
    assert_eq!(
        baseline.revision().generation().get(),
        1,
        "old snapshot stays immutable"
    );
    let before_rejection = host.records().await?;
    assert!(matches!(
        baseline.host().commit_v3(
            &host.identity.agent_id,
            host.identity.spawn_generation,
            after.prepared,
            head(&host).await?,
            Some(after.evidence),
            owners::now_ms()?,
        ),
        Err(AgentdIntuitionPolicyError::PreparedProfileMismatch)
    ));
    assert_eq!(host.records().await?, before_rejection);
    let journal = || -> TestResult<Vec<Vec<u8>>> {
        ["ledger", "witness"]
            .into_iter()
            .map(|name| Ok(std::fs::read(host.root.path().join("learning").join(name))?))
            .collect()
    };
    let before_raw = journal()?;
    let uncovered = host
        .handle
        .call(SharedTerminalRuntimeRequestV1::AdoptPolicy {
            expected: baseline.revision().clone(),
            host: Arc::clone(&replacement.host),
            prepared: Box::new(replacement.prepared.clone()),
            model: trained.model.clone(),
            sensor: owners::id("canonical.trained-state")?,
            action: owners::id("abstain")?,
        })
        .await;
    // Observe the next covered call even when the first refusal has the wrong
    // shape, so the regression records actual resident loss before asserting.
    let covered = host
        .handle
        .call(SharedTerminalRuntimeRequestV1::Predict {
            model: trained.model.clone(),
            sensor: owners::id("canonical.trained-state")?,
            action: owners::id("read")?,
        })
        .await;
    let covered_value = match &covered {
        Ok(SharedTerminalRuntimeReplyV1::Prediction(value)) => Some(value.value.raw()),
        _ => None,
    };
    evidence(
        "adoption",
        serde_json::json!({
            "stage":"uncovered-adoption-resident-probe",
            "expected_revision":baseline.revision().revision(),
            "selected_revision":owner.snapshot()?.revision().revision(),
            "selected_model":owner.snapshot()?.revision().model_artifact_digest().to_string(),
            "adoption_error":uncovered.as_ref().err().map(ToString::to_string),
            "covered_prediction_error":covered.as_ref().err().map(ToString::to_string),
            "covered_value_raw":covered_value,
            "journal_changed":journal()? != before_raw,
        }),
    )?;
    assert_eq!(journal()?, before_raw);
    assert_eq!(host.records().await?, before_rejection);
    let current_selection = owner.snapshot()?;
    let current_revision = current_selection.revision();
    assert_eq!(
        (
            current_revision.revision(),
            current_revision.generation(),
            current_revision.model_artifact_digest(),
        ),
        (
            selected.revision().revision(),
            selected.revision().generation(),
            selected.revision().model_artifact_digest(),
        ),
    );
    assert!(Arc::ptr_eq(current_selection.host(), selected.host()));
    assert_eq!(current_selection.qualification(), selected.qualification());
    let current_handoff = current_selection.handoff().ok_or("original handoff")?;
    assert_eq!(
        (
            current_handoff.prepared_digest,
            current_handoff.profile_qualification_payload_digest,
            current_handoff.dataset_digest,
            current_handoff.learning_head,
            current_handoff.admitted_at,
        ),
        (
            receipt.prepared_digest,
            receipt.profile_qualification_payload_digest,
            receipt.dataset_digest,
            receipt.learning_head,
            receipt.admitted_at,
        ),
    );
    assert!(matches!(
        uncovered,
        Err(SharedTerminalRuntimeErrorV1::UncoveredCell { .. })
    ));
    assert_eq!(covered_value, Some(FixedQ32::ONE.raw()));
    let historical = host
        .handle
        .call(SharedTerminalRuntimeRequestV1::HistoricalDecision {
            predecessor: prior_original.predecessor,
            decision: Box::new(prior_original.decision),
            evidence: Box::new(prior_original.evidence),
        })
        .await?;
    let SharedTerminalRuntimeReplyV1::HistoricalAppend(Some(historical)) = historical else {
        return Err("original acknowledged history unavailable".into());
    };
    assert_eq!(
        historical.state,
        codex_hepta_learning_ledger::HistoricalAppendStateV1::WitnessAcknowledged
    );
    let mut acknowledged = old_ack.learning.ok_or("old actual append")?;
    acknowledged.disposition = codex_hepta_learning_ledger::AppendDisposition::IdempotentReplay;
    assert_eq!(historical.append, acknowledged);
    assert_eq!(
        journal()?,
        before_raw,
        "historical recovery never appends or resigns"
    );
    let raw = host
        .handle
        .call(SharedTerminalRuntimeRequestV1::Decision {
            predecessor: head(&host).await?,
            decision: Box::new(old_after_original.decision),
            evidence: Box::new(old_after_original.evidence),
        })
        .await;
    let raw_changed = journal()? != before_raw;
    evidence(
        "adoption",
        serde_json::json!({
            "stage":"old-version-raw-decision","unexpected_success":raw.is_ok(),
            "error":raw.as_ref().err().map(ToString::to_string),
            "journal_changed":raw_changed,"revision":owner.snapshot()?.revision().revision(),
        }),
    )?;
    assert!(
        matches!(
            raw,
            Err(SharedTerminalRuntimeErrorV1::Binding(
                "selected policies require prepared product Decision"
            ))
        ),
        "raw compatibility ingress must not bypass the selected host"
    );
    assert!(!raw_changed);
    assert_eq!(host.records().await?, before_rejection);
    assert_eq!(
        owner.snapshot()?.revision().revision(),
        selected.revision().revision()
    );
    assert_eq!(
        owner.snapshot()?.revision().generation(),
        selected.revision().generation()
    );
    evidence(
        "adoption",
        serde_json::json!({
            "stage":"explicit-owner-cas","successful_competitors":1,"stale_competitors":1,
            "prior_generation":receipt.prior.generation().get(),
            "current_generation":receipt.current.generation().get(),
            "model":model_digest.to_string(),"dataset":receipt.dataset_digest.to_string(),
            "qualification":receipt.profile_qualification_payload_digest.to_string(),
            "admitted_at":receipt.admitted_at,"old_prepared_after":"PreparedProfileMismatch"
        }),
    )?;
    host.admit_next_canonical().await?;
    assert_ne!(
        host.original.decision.episode_id,
        first_original.decision.episode_id
    );
    assert_ne!(
        host.original.decision.support_digest,
        first_original.decision.support_digest
    );
    let trace = host.prediction_trace()?;
    assert_eq!(trace.len(), 2);
    assert!(!trace[0].learned);
    assert_eq!(trace[0].generation, 1);
    assert!(trace[1].learned);
    assert_eq!(trace[1].generation, 2);
    assert_eq!(trace[1].model, model_digest);
    assert_eq!(trace[1].action, owners::id("read")?);
    assert_eq!(trace[1].value, FixedQ32::ONE);
    assert_ne!(trace[0].value, trace[1].value);
    assert_eq!(trace[1].synthetic, Some(true));
    assert_eq!(trace[1].authority, Some(AuthorityPosture::DENY_ALL));
    let physical_next = response::mount_response(&server, "learning-next").await;
    let next_observer =
        observer::Observer::new(Arc::clone(&host.signing), observer::ObserverMode::Censored);
    let learning = host
        .learning(Arc::clone(&next_observer), Duration::from_secs(/*secs*/ 5))
        .await?;
    let next = host
        .driver
        .run_intelligence_with_learning(
            &mut control,
            host.request(),
            Some(&learning),
            &CancellationToken::new(),
        )
        .await?;
    assert!(next.output.succeeded());
    assert!(matches!(
        next.capture,
        NativeLearningCaptureV1::Acknowledged(_)
    ));
    assert_eq!(physical_next.requests().len(), 1);
    assert_eq!(next_observer.calls.load(Ordering::SeqCst), 1);
    evidence(
        "adoption",
        serde_json::json!({
            "stage":"next-canonical-and-native-use",
            "trace":trace.iter().map(|row| serde_json::json!({
                "generation":row.generation,"model":row.model.to_string(),
                "action":row.action.to_string(),"value_raw":row.value.raw(),
                "learned":row.learned,"synthetic":row.synthetic,
            })).collect::<Vec<_>>(),
            "next_physical_requests":physical_next.requests().len(),
            "next_outcome":"censored","model_authority":"DENY_ALL"
        }),
    )?;
    let replay_source = host
        .source
        .read_shared_experience(
            &codex_hepta_memory::FederationConsumerAccess::new(
                host.identity.agent_id.clone(),
                codex_hepta_memory::workspace_binding_digest(&host.identity.workspace),
            ),
            &host.policy,
            &codex_hepta_memory::SharedExperiencePurposeV1::Replay {
                parameter_scope: "native.terminal".into(),
                artifact_consumer: host.identity.agent_id.clone(),
            },
        )
        .await?;
    let current_journal = || -> TestResult<Vec<Vec<u8>>> {
        ["ledger", "witness"]
            .into_iter()
            .map(|name| Ok(std::fs::read(host.root.path().join("learning").join(name))?))
            .collect()
    };
    let before_revoked_probe = current_journal()?;
    host.source
        .revoke_shared_experience(
            &codex_hepta_memory::CognitiveAccess::agent_private(
                host.source.owner_agent_id().clone(),
            ),
            &replay_source,
        )
        .await?;
    let revoked = host
        .handle
        .call(SharedTerminalRuntimeRequestV1::AdoptPolicy {
            expected: baseline.revision().clone(),
            host: Arc::clone(&replacement.host),
            prepared: Box::new(replacement.prepared.clone()),
            model: trained.model.clone(),
            sensor: owners::id("canonical.trained-state")?,
            action: owners::id("abstain")?,
        })
        .await;
    let discarded = host
        .handle
        .call(SharedTerminalRuntimeRequestV1::Predict {
            model: trained.model.clone(),
            sensor: owners::id("canonical.trained-state")?,
            action: owners::id("read")?,
        })
        .await;
    evidence(
        "adoption",
        serde_json::json!({
            "stage":"revoked-source-adoption-refusal",
            "adoption_error":revoked.as_ref().err().map(ToString::to_string),
            "covered_prediction_error":discarded.as_ref().err().map(ToString::to_string),
            "selected_revision":owner.snapshot()?.revision().revision(),
            "journal_changed":current_journal()? != before_revoked_probe,
        }),
    )?;
    assert!(matches!(
        revoked,
        Err(SharedTerminalRuntimeErrorV1::Cell(
            SharedTerminalCellError::Source(_)
        ))
    ));
    assert!(matches!(
        discarded,
        Err(SharedTerminalRuntimeErrorV1::Binding(
            "model is not resident"
        ))
    ));
    assert_eq!(current_journal()?, before_revoked_probe);
    assert_eq!(
        owner.snapshot()?.revision().revision(),
        selected.revision().revision()
    );
    assert_eq!(
        owner.snapshot()?.revision().model_artifact_digest(),
        model_digest
    );
    host.shutdown().await;
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn cancelled_native_use_cannot_advance_policy_selection() -> TestResult<()> {
    tokio::task::LocalSet::new()
        .run_until(no_early_adoption(/*cancel*/ true))
        .await
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn independent_observer_rejection_cannot_advance_policy_selection() -> TestResult<()> {
    tokio::task::LocalSet::new()
        .run_until(no_early_adoption(/*cancel*/ false))
        .await
}

async fn no_early_adoption(cancel: bool) -> TestResult<()> {
    let server = responses::start_mock_server().await;
    let physical = response::mount_response(&server, "learning-refused").await;
    let host = host::DriverHost::start_canonical_learning(&server.uri()).await?;
    let owner = host.policy_owner.as_ref().ok_or("owner absent")?;
    let observer =
        observer::Observer::new(Arc::clone(&host.signing), observer::ObserverMode::Reject);
    let learning = host
        .learning(Arc::clone(&observer), Duration::from_secs(/*secs*/ 5))
        .await?;
    let mut control = DurableInferenceControl::open(
        host.root.path().join("refused-learning.journal"),
        /*capacity*/ 8,
    )?;
    let cancellation = CancellationToken::new();
    if cancel {
        cancellation.cancel();
    }
    let result = host
        .driver
        .run_intelligence_with_learning(
            &mut control,
            host.request(),
            Some(&learning),
            &cancellation,
        )
        .await;
    if cancel {
        assert!(physical.requests().is_empty());
        assert_eq!(observer.calls.load(Ordering::SeqCst), 0);
    } else {
        let result = result.as_ref().map_err(std::string::ToString::to_string)?;
        assert!(result.output.succeeded());
        assert!(!matches!(
            result.capture,
            NativeLearningCaptureV1::Acknowledged(_)
        ));
        assert_eq!(physical.requests().len(), 1);
        assert_eq!(observer.calls.load(Ordering::SeqCst), 1);
    }
    assert!(!observer.signed.load(Ordering::SeqCst));
    assert_eq!(host.records().await?.len(), 1);
    let selection = owner.snapshot()?;
    assert_eq!(selection.revision().revision(), 0);
    assert_eq!(selection.revision().generation().get(), 1);
    assert!(selection.model().is_none());
    evidence(
        if cancel {
            "cancelled"
        } else {
            "observer-refused"
        },
        serde_json::json!({
            "owner_revision":0,"generation":1,"ledger_records":1,
            "physical_requests":physical.requests().len(),"observer_signed":false,
            "native_error":result.err().map(|error| error.to_string()),
        }),
    )?;
    host.shutdown().await;
    Ok(())
}
