//! Actual Worker/Agentd/Observer transport feeding the existing candidate owner.
//! The deterministic independent fixture supplies evaluation targets; physical
//! completion itself remains distinct from usefulness, training and activation.

use std::collections::BTreeMap;
use std::path::Path;
use std::sync::Arc;
use std::sync::atomic::Ordering;
use std::time::Duration;

use codex_hepta_agentd::DecisionReplayBindingV1;
use codex_hepta_agentd::SharedRetrievalDatasetEvidenceV1;
use codex_hepta_agentd::SharedRetrievalDatasetV1;
use codex_hepta_agentd::SharedRetrievalOutcomeRelationV1;
use codex_hepta_agentd::SharedTerminalRuntimeReplyV1 as Reply;
use codex_hepta_agentd::SharedTerminalRuntimeRequestV1 as Request;
use codex_hepta_agentd::SignedDecisionReplayBindingV1;
use codex_hepta_agentd::decision_replay_binding_payload_v1;
use codex_hepta_bellman_operator::LoadedTabularOperatorV1;
use codex_hepta_bellman_operator::TabularPayloadPinV1;
use codex_hepta_bellman_operator::TerminalCellProfileV1;
use codex_hepta_bellman_operator::encode_tabular_payload_v1;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_worker_host::native_app_server::NativeDurableCaptureV1;
use codex_hepta_infer_worker_host::native_app_server::NativeDurableTerminalLearningV1;
use codex_hepta_learning_ledger::DatasetFreezePlanV2;
use codex_hepta_learning_ledger::HistoricalAppendStateV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_learning_ledger::dataset_freeze_signing_payload_v2;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use core_test_support::responses;
use pretty_assertions::assert_eq;
use tokio_util::sync::CancellationToken;

use crate::TestResult;
use crate::endpoint;
use crate::host;
use crate::ledger_bytes;
use crate::observer;
use crate::owners;
use crate::response;

const EXPECTED_OUTPUT: &str = "physical durable-capture qualification";
const JOURNAL_CAPACITY: usize = 8;
const CANDIDATE_GENERATION: u64 = 1;

pub(super) fn artifact_bytes(root: &Path) -> TestResult<BTreeMap<String, Vec<u8>>> {
    fn collect(base: &Path, path: &Path, files: &mut BTreeMap<String, Vec<u8>>) -> TestResult<()> {
        for entry in std::fs::read_dir(path)? {
            let entry = entry?;
            let kind = entry.file_type()?;
            if kind.is_dir() {
                collect(base, &entry.path(), files)?;
            } else if kind.is_file() {
                files.insert(
                    entry
                        .path()
                        .strip_prefix(base)?
                        .to_string_lossy()
                        .into_owned(),
                    std::fs::read(entry.path())?,
                );
            } else {
                return Err("unexpected artifact fixture entry".into());
            }
        }
        Ok(())
    }
    let mut files = BTreeMap::new();
    collect(root, root, &mut files)?;
    Ok(files)
}

pub(super) async fn freeze_request(
    host: &host::DriverHost,
    relations: Vec<SharedRetrievalOutcomeRelationV1>,
) -> TestResult<Request> {
    let plan = DatasetFreezePlanV2 {
        snapshot_id: owners::id("physical-retrieval-dataset")?,
        objective_digest: owners::digest("native-objective"),
        inclusion_policy_digest: owners::digest("physical-retrieval-independent-evaluation"),
    };
    let Reply::Snapshot(snapshot) = host.handle.call(Request::Snapshot).await? else {
        return Err("original owner Snapshot reply".into());
    };
    let evaluator = host.signing.sign(
        LearningEvidenceRoleV1::Evaluator,
        &dataset_freeze_signing_payload_v2(&snapshot, &plan)?,
    )?;
    Ok(Request::FreezeRetrieval {
        plan,
        evidence: Box::new(SharedRetrievalDatasetEvidenceV1::new(evaluator, relations)?),
    })
}

pub(super) async fn train_request(
    host: &host::DriverHost,
    dataset: Box<SharedRetrievalDatasetV1>,
) -> TestResult<Request> {
    let snapshot = host.records().await?;
    let mut bindings = Vec::new();
    for record in &snapshot {
        if !matches!(record.event, LedgerEvent::AuthenticatedDecisionV2(_)) {
            continue;
        }
        let binding = DecisionReplayBindingV1::for_decision(
            &host.replay_source_use,
            dataset.dataset().snapshot.dataset_digest,
            record,
        )?;
        let evidence = host.signing.sign(
            LearningEvidenceRoleV1::Generator,
            &decision_replay_binding_payload_v1(&binding)?,
        )?;
        bindings.push(SignedDecisionReplayBindingV1 { binding, evidence });
    }
    assert_eq!(bindings.len(), 2);
    Ok(Request::TrainRetrievalBound {
        policy_id: host.policy.clone(),
        dataset,
        profile: TerminalCellProfileV1 {
            artifact_id: owners::id("physical-retrieval-next-candidate")?,
            producer_id: owners::id("native-cell-producer")?,
            generation: Generation::new(CANDIDATE_GENERATION)?,
            sensor_id: owners::id("native-qualified-state")?,
            objective_digest: owners::digest("native-objective"),
            run_snapshot_digest: owners::digest("native-run-snapshot"),
            unit_profile_digest: owners::digest("capture.units"),
            action_ids: vec![owners::id("read")?, owners::id("abstain")?],
            minimum_samples_per_action: 1,
        },
        source_bindings: bindings,
    })
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn actual_retrieval_output_to_acknowledged_learning_and_next_candidate_without_replay()
-> TestResult<()> {
    tokio::task::LocalSet::new().run_until(run_fixture()).await
}

async fn run_fixture() -> TestResult<()> {
    let server = responses::start_mock_server().await;
    let mut host = host::DriverHost::start_with_retrieval(&server.uri()).await?;
    let journal = host.root.path().join("candidate-loop.journal");
    let mut control = DurableInferenceControl::open(&journal, JOURNAL_CAPACITY)?;
    let cancellation = CancellationToken::new();
    let mut relations = Vec::new();
    let mut originals = Vec::new();
    let mut endpoints = Vec::new();
    let mut observers = Vec::new();
    let mut physical = Vec::new();
    for (index, action, target) in [(0, "read", FixedQ32::ONE), (1, "abstain", FixedQ32::ZERO)] {
        if index != 0 {
            host.admit_named_action("capture-candidate-abstain", action)
                .await?;
        }
        let response =
            response::mount_response(&server, &format!("candidate-physical-{index}")).await;
        let observer = observer::Observer::new(
            Arc::clone(&host.signing),
            observer::ObserverMode::ExactOutputFixture {
                expected: EXPECTED_OUTPUT,
                value: target,
            },
        );
        let endpoint = endpoint::Endpoint::start(
            &host.root.path().join(format!("candidate-observer-{index}")),
            Arc::clone(&observer),
            endpoint::ReplyMode::Immediate,
        )
        .await?;
        let learning = NativeDurableTerminalLearningV1::new(
            host.handle.clone(),
            host.policy.clone(),
            host.original.clone(),
            endpoint.client(host.signing.principals[1].principal_id.clone())?,
            Duration::from_secs(5),
        )?;
        let request_id = host.request().admission.request_id;
        let result = host
            .driver
            .run_intelligence_with_retrieval_durable_learning(
                &mut control,
                host.request(),
                Some(&learning),
                &cancellation,
            )
            .await?;
        assert!(result.output.succeeded());
        assert_eq!(result.output.output, EXPECTED_OUTPUT);
        assert!(
            matches!(result.capture, NativeDurableCaptureV1::KnownCommit { .. }),
            "{}",
            response::capture_reason(&result.capture)
        );
        let before = ledger_bytes(&host)?;
        let journal_before = std::fs::read(&journal)?;
        let (relation, receipt) = learning
            .retained_retrieval_outcome_relation(&control, &request_id, &cancellation)
            .await?;
        assert_eq!(receipt.state, HistoricalAppendStateV1::WitnessAcknowledged);
        // Same episode is insufficient. Include changes that leave all three
        // local binding fields untouched, so the original complete Decision
        // query must reject them without any provider or append work.
        for variation in 0..5 {
            let mut different = host.original.clone();
            match variation {
                0 => different.decision.record_id = owners::id("different-original-decision")?,
                1 => different.decision.support_digest = owners::digest("different-support"),
                2 => different.decision.run_snapshot_digest = owners::digest("different-run"),
                3 => {
                    different.decision.selected_candidate_id =
                        owners::id(if action == "read" { "abstain" } else { "read" })?
                }
                _ => {
                    different.evidence.payload_digest =
                        owners::digest("different-original-evidence")
                }
            }
            let foreign = NativeDurableTerminalLearningV1::new(
                host.handle.clone(),
                host.policy.clone(),
                different,
                endpoint.client(host.signing.principals[1].principal_id.clone())?,
                Duration::from_secs(5),
            )?;
            assert!(
                foreign
                    .retained_retrieval_outcome_relation(&control, &request_id, &cancellation,)
                    .await
                    .is_err()
            );
        }
        assert_eq!(ledger_bytes(&host)?, before);
        assert_eq!(std::fs::read(&journal)?, journal_before);
        assert_eq!(response.requests().len(), 1);
        relations.push(relation);
        originals.push((learning, request_id, receipt));
        endpoints.push(endpoint);
        observers.push(observer);
        physical.push(response);
    }
    let requests = server.received_requests().await.unwrap_or_default();
    let requests = requests
        .iter()
        .filter(|request| request.url.path().ends_with("/responses"))
        .collect::<Vec<_>>();
    assert_eq!(requests.len(), 2);
    assert!(requests.iter().all(|request| {
        String::from_utf8_lossy(&request.body)
            .contains("kumquat is the verified retrieval capture cue")
    }));
    let records_before = host.records().await?;
    assert_eq!(records_before.len(), 4);
    // HistoricalOutcome authenticates the original append against the owner's
    // current frontier. The second successful sample has advanced that frontier
    // to four; it does not change the first sample's original append identity.
    let latest_receipt = &originals.last().ok_or("missing final sample receipt")?.2;
    assert_eq!(latest_receipt.append.sequence.get(), 4);
    assert_eq!(latest_receipt.witness.anchor.sequence, 4);
    assert_eq!(
        latest_receipt.witness.anchor.chain_digest,
        latest_receipt.append.chain_digest
    );
    let expected_witness = latest_receipt.witness;
    let before = ledger_bytes(&host)?;
    let journal_before = std::fs::read(&journal)?;
    let artifacts_before = artifact_bytes(&host.root.path().join("artifacts"))?;

    // Membership is checked by both original owners. A retained receipt cannot
    // excuse a missing or duplicated physical outcome relation.
    for incomplete in [
        vec![relations[0].clone()],
        vec![relations[0].clone(), relations[0].clone()],
    ] {
        assert!(
            host.handle
                .call(freeze_request(&host, incomplete).await?)
                .await
                .is_err()
        );
    }
    let Reply::RetrievalDataset(dataset) = host
        .handle
        .call(freeze_request(&host, relations).await?)
        .await?
    else {
        return Err("retrieval dataset reply".into());
    };
    let history = dataset.export_history()?;

    // Cold native-journal reading has no Observer/provider side effects. The
    // exact retained signatures create the same independently admitted lineage.
    drop(control);
    let mut control = DurableInferenceControl::open(&journal, JOURNAL_CAPACITY)?;
    let mut cold_relations = Vec::new();
    for (learning, request_id, original_receipt) in &originals {
        let (relation, receipt) = learning
            .retained_retrieval_outcome_relation(&control, request_id, &cancellation)
            .await?;
        let mut expected_receipt = original_receipt.clone();
        expected_receipt.witness = expected_witness;
        assert_eq!(receipt, expected_receipt);
        cold_relations.push(relation);
    }
    assert_eq!(host.records().await?, records_before);
    assert_eq!(ledger_bytes(&host)?, before);
    assert_eq!(std::fs::read(&journal)?, journal_before);
    let Reply::RetrievalDataset(cold_dataset) = host
        .handle
        .call(freeze_request(&host, cold_relations).await?)
        .await?
    else {
        return Err("cold retrieval dataset reply".into());
    };
    assert_eq!(cold_dataset.export_history()?, history);
    let Reply::Candidate(candidate) = host
        .handle
        .call(train_request(&host, cold_dataset).await?)
        .await?
    else {
        return Err("real next artifact candidate reply".into());
    };
    let artifact = candidate.artifact();
    assert_eq!(
        artifact.dataset_digest,
        dataset.dataset().snapshot.dataset_digest
    );
    assert_eq!(
        artifact.objective_digest,
        owners::digest("native-objective")
    );
    assert_ne!(candidate.source_use_digest(), Digest32::ZERO);
    let payload = encode_tabular_payload_v1(artifact)?;
    let loaded = LoadedTabularOperatorV1::from_pinned_payload(
        &payload,
        &TabularPayloadPinV1 {
            payload_digest: Digest32::of_bytes(&payload),
            artifact_digest: artifact.artifact_digest,
            objective_digest: artifact.objective_digest,
            dataset_digest: artifact.dataset_digest,
            sensor_core_digest: artifact.sensor_core_digest,
            training_profile_digest: artifact.training_profile_digest,
            generation: artifact.generation,
        },
    )?;
    for (action, expected) in [("read", FixedQ32::ONE), ("abstain", FixedQ32::ZERO)] {
        let prediction =
            loaded.predict(&owners::id("native-qualified-state")?, &owners::id(action)?)?;
        assert_eq!(
            (prediction.value, prediction.authority),
            (expected, AuthorityPosture::DENY_ALL)
        );
    }
    let replay = host
        .driver
        .run_intelligence_with_retrieval_durable_learning(
            &mut control,
            host.request(),
            Some(&originals[1].0),
            &cancellation,
        )
        .await?;
    assert!(replay.output.succeeded());
    assert!(matches!(
        replay.capture,
        NativeDurableCaptureV1::HistoricalOutcomeReceipt { .. }
    ));
    assert_eq!(std::fs::read(&journal)?, journal_before);
    assert_eq!(ledger_bytes(&host)?, before);
    assert_eq!(
        artifact_bytes(&host.root.path().join("artifacts"))?,
        artifacts_before
    );

    // A fresh Memory withdrawal is still authoritative after a genuine
    // completed turn. Historical signatures do not refresh Replay permission.
    let rejected = train_request(&host, dataset).await?;
    let access = CognitiveAccess::agent_private(host.replay_source.owner_agent_id().clone());
    host.replay_source
        .revoke_shared_experience(&access, &host.replay_source_use)
        .await?;
    assert!(host.handle.call(rejected).await.is_err());
    assert_eq!(ledger_bytes(&host)?, before);
    assert_eq!(
        artifact_bytes(&host.root.path().join("artifacts"))?,
        artifacts_before
    );
    for ((endpoint, observer), response) in endpoints.into_iter().zip(observers).zip(physical) {
        assert_eq!(endpoint.submits.load(Ordering::SeqCst), 1);
        assert_eq!(endpoint.queries.load(Ordering::SeqCst), 0);
        assert_eq!(observer.calls.load(Ordering::SeqCst), 1);
        assert_eq!(response.requests().len(), 1);
        endpoint.stop().await?;
    }
    host.shutdown().await;
    Ok(())
}
