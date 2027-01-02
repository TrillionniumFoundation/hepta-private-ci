//! One real public ObjectiveStart reaches the existing physical capture and
//! candidate owner. This is transport/ownership coverage, not model usefulness
//! or artifact activation. No legacy ledger writer or fabricated abstain turn.
use std::sync::Arc;
use std::sync::atomic::Ordering;
use std::time::Duration;

use codex_hepta_agentd::DecisionReplayBindingV1;
use codex_hepta_agentd::SharedRetrievalDatasetEvidenceV1;
use codex_hepta_agentd::SharedRetrievalOutcomeRelationV1;
use codex_hepta_agentd::SharedTerminalRuntimeReplyV1 as Reply;
use codex_hepta_agentd::SharedTerminalRuntimeRequestV1 as Request;
use codex_hepta_agentd::SignedDecisionReplayBindingV1;
use codex_hepta_agentd::decision_replay_binding_payload_v1;
use codex_hepta_bellman_operator::LoadedTabularOperatorV1;
use codex_hepta_bellman_operator::TabularPayloadPinV1;
use codex_hepta_bellman_operator::TerminalCellProfileV1;
use codex_hepta_bellman_operator::TerminalSupportedCellProfileV1;
use codex_hepta_bellman_operator::encode_tabular_payload_v1;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_worker_host::native_app_server::*;
use codex_hepta_learning_ledger::AuthenticatedDecisionRecordV2;
use codex_hepta_learning_ledger::DatasetFreezePlanV2;
use codex_hepta_learning_ledger::HistoricalAppendStateV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_learning_ledger::dataset_freeze_signing_payload_v2;
use codex_hepta_learning_ledger::decision_signing_payload_v2;
use codex_hepta_learning_ledger::validate_candidate_set_completeness;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use core_test_support::responses;
use pretty_assertions::assert_eq;
use tokio_util::sync::CancellationToken;

use super::TestResult;
use super::candidate_loop;
use super::endpoint;
use super::host;
use super::ledger_bytes;
use super::observer;
use super::owners;
use super::response;

async fn freeze_request(
    host: &host::DriverHost,
    relations: Vec<SharedRetrievalOutcomeRelationV1>,
) -> TestResult<Request> {
    let plan = DatasetFreezePlanV2 {
        snapshot_id: owners::id("objective-native-completed-dataset")?,
        objective_digest: host.original.decision.objective_digest,
        inclusion_policy_digest: owners::digest("actual-objective-memory-kg-terminal-episode"),
    };
    let Reply::Snapshot(snapshot) = host.handle.call(Request::Snapshot).await? else {
        return Err("original current learning Snapshot missing".into());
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

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn published_objective_memory_kg_ndu_context_output_and_learning_reach_next_candidate()
-> TestResult<()> {
    tokio::task::LocalSet::new().run_until(run_fixture()).await
}

async fn run_fixture() -> TestResult<()> {
    const OUTPUT: &str = "physical durable-capture qualification";
    let server = responses::start_mock_server().await;
    let physical = response::mount_response(&server, "objective-native-physical").await;
    let host = host::DriverHost::start_with_objective(&server.uri()).await?;
    let owner = host
        .objective_owner
        .as_ref()
        .ok_or("real Objective owner missing")?;
    let published = owner.published()?;
    let publication = host
        .objective_publication
        .as_ref()
        .ok_or("public publication missing")?;
    assert_ne!(publication.record_digest, Digest32::ZERO);
    assert_ne!(publication.chain_digest, Digest32::ZERO);
    assert_eq!(
        published.record.snapshot.objective_digest,
        owner.source.objective_digest
    );
    assert_eq!(
        published.record.snapshot.run_id.as_str(),
        host.intelligence.run_id
    );
    assert_eq!(
        host.intelligence.context_digest,
        published.expected.context_digest.to_string()
    );
    assert_eq!(
        host.original.decision.run_snapshot_digest,
        published.expected.snapshot_digest
    );
    assert_eq!(
        host.original.decision.completeness.state_digest,
        published.expected.neural_checkpoint
    );
    assert_ne!(published.expected.utility_digest, Digest32::ZERO);
    assert_eq!(
        host.original.decision.candidate_ids,
        vec![owners::id("action.read")?, owners::id("abstain")?]
    );
    assert_eq!(
        host.original.decision.selected_candidate_id,
        owners::id("action.read")?
    );
    assert_eq!(
        (
            owner.memory.write.projection.entity_count,
            owner.memory.write.projection.relation_count,
            owner.memory.write.projection.node_count,
            owner.memory.write.projection.edge_count
        ),
        (2, 1, 2, 1)
    );

    // This is the Decision committed by ObjectiveStart's original canonical
    // service. Querying it does not append a fixture-authored replacement.
    let initial = host.records().await?;
    assert_eq!(initial.len(), 1);
    let decision = &host.original.decision;
    let evidence = &host.original.evidence;
    let signing_payload = decision_signing_payload_v2(decision)
        .map_err(|error| format!("original Decision payload invalid: {error:?}"))?;
    let verified_generator = host
        .signing
        .verifier
        .verify(
            LearningEvidenceRoleV1::Generator,
            evidence,
            &signing_payload,
            owners::now_ms()?,
        )
        .map_err(|error| format!("original Decision evidence invalid: {error:?}"))?;
    let generator = verified_generator.principal();
    let mut authentication_bytes = evidence.signing_bytes();
    authentication_bytes.extend_from_slice(&evidence.signature);
    // Persisted candidate identities use the ledger's canonical set order.
    // The original request order is asserted separately above.
    let expected_decision = AuthenticatedDecisionRecordV2 {
        record_id: decision.record_id.clone(),
        episode_id: decision.episode_id.clone(),
        run_snapshot_digest: decision.run_snapshot_digest,
        objective_digest: decision.objective_digest,
        policy_digest: decision.policy_digest,
        generator_id: generator.principal_id.clone(),
        generator_controller_id: verified_generator.controller_id().clone(),
        generator_credential_chain_digest: generator.credential_chain_digest,
        generator_signing_key_digest: generator.signing_key_digest,
        generator_scope_digest: generator.scope_digest,
        generator_authority_epoch: generator.authority_epoch,
        candidate_ids: vec![owners::id("abstain")?, owners::id("action.read")?],
        selected_candidate_id: decision.selected_candidate_id.clone(),
        selected_propensity: decision.selected_propensity,
        candidate_completeness_digest: validate_candidate_set_completeness(&decision.completeness)
            .map_err(|error| format!("original Decision completeness invalid: {error:?}"))?,
        support_digest: decision.support_digest,
        authentication_digest: Digest32::of_bytes(&authentication_bytes),
    };
    assert_eq!(
        initial[0].event,
        LedgerEvent::AuthenticatedDecisionV2(expected_decision)
    );
    let Reply::HistoricalAppend(Some(decision_receipt)) = host
        .handle
        .call(Request::HistoricalDecision {
            predecessor: host.original.predecessor,
            decision: Box::new(host.original.decision.clone()),
            evidence: Box::new(host.original.evidence.clone()),
        })
        .await?
    else {
        return Err("actual canonical Decision lacks its witness".into());
    };
    assert_eq!(
        decision_receipt.state,
        HistoricalAppendStateV1::WitnessAcknowledged
    );
    assert_eq!(
        decision_receipt.append.event_digest,
        initial[0].event_digest
    );
    assert_eq!(host.records().await?, initial);

    let journal = host.root.path().join("objective-native-capture.journal");
    let mut control = DurableInferenceControl::open(&journal, /*capacity*/ 8)?;
    let cancellation = CancellationToken::new();
    let observer = observer::Observer::new(
        Arc::clone(&host.signing),
        observer::ObserverMode::ExactOutputFixture {
            expected: OUTPUT,
            value: FixedQ32::ONE,
        },
    );
    let endpoint = endpoint::Endpoint::start(
        &host.root.path().join("objective-observer"),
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
    assert_eq!(result.output.output, OUTPUT);
    assert!(
        matches!(result.capture, NativeDurableCaptureV1::KnownCommit { .. }),
        "{}",
        response::capture_reason(&result.capture)
    );
    let captured = control
        .native_capture_record(&request_id)?
        .ok_or("actual physical capture missing")?
        .clone();
    let wire: NativeRetrievalObserverPayloadV2 =
        serde_json::from_str(&captured.request.request_json)?;
    assert_eq!(serde_json::to_string(&wire)?, captured.request.request_json);
    let binding = wire.binding()?;
    assert_eq!(
        binding.terminal.observation.context_digest.to_string(),
        host.intelligence.context_digest
    );
    assert!(binding.retrieval.selector.context_exposed);
    assert_eq!(
        binding
            .retrieval
            .selector
            .published_context_digest
            .as_deref(),
        Some(binding.native_use.owner_context_digest.as_str())
    );
    let (relation, receipt) = learning
        .retained_retrieval_outcome_relation(&control, &request_id, &cancellation)
        .await?;
    assert_eq!(receipt.state, HistoricalAppendStateV1::WitnessAcknowledged);
    assert_eq!(
        receipt.ledger_binding_digest,
        decision_receipt.ledger_binding_digest
    );
    assert_eq!(receipt.append.sequence.get(), 2);
    assert_eq!(receipt.witness.anchor.sequence, 2);
    assert_eq!(
        receipt.witness.anchor.chain_digest,
        receipt.append.chain_digest
    );
    let records = host.records().await?;
    assert_eq!(records.len(), 2);
    assert_eq!(records[0], initial[0]);
    assert_eq!(records[1].event_digest, receipt.append.event_digest);
    let requests = physical.requests();
    assert_eq!(requests.len(), 1);
    let all_requests = server
        .received_requests()
        .await
        .ok_or("physical provider requests missing")?;
    let actual = all_requests
        .iter()
        .filter(|request| request.url.path().ends_with("/responses"))
        .collect::<Vec<_>>();
    assert_eq!(actual.len(), 1);
    let body = std::str::from_utf8(&actual[0].body)?;
    assert_eq!(
        body.matches(&owner.memory.context_item.content).count(),
        1,
        "the exact verified Memory revision must reach the actual physical provider"
    );

    let ledger_before = ledger_bytes(&host)?;
    let journal_before = std::fs::read(&journal)?;
    let artifacts_before = candidate_loop::artifact_bytes(&host.root.path().join("artifacts"))?;
    let Reply::RetrievalDataset(dataset) = host
        .handle
        .call(freeze_request(&host, vec![relation]).await?)
        .await?
    else {
        return Err("actual dual-owner dataset freeze missing".into());
    };
    let history = dataset.export_history()?;
    drop(control);
    let mut control = DurableInferenceControl::open(&journal, /*capacity*/ 8)?;
    let (cold_relation, cold_receipt) = learning
        .retained_retrieval_outcome_relation(&control, &request_id, &cancellation)
        .await?;
    assert_eq!(cold_receipt, receipt);
    let Reply::RetrievalDataset(cold_dataset) = host
        .handle
        .call(freeze_request(&host, vec![cold_relation]).await?)
        .await?
    else {
        return Err("cold journal revalidation missing".into());
    };
    assert_eq!(cold_dataset.export_history()?, history);
    let source_binding = DecisionReplayBindingV1::for_decision(
        &host.replay_source_use,
        cold_dataset.dataset().snapshot.dataset_digest,
        &records[0],
    )?;
    let source_evidence = host.signing.sign(
        LearningEvidenceRoleV1::Generator,
        &decision_replay_binding_payload_v1(&source_binding)?,
    )?;
    // Keep the full original grammar, including abstain. Only the read action
    // has an observed physical target, so no unexecuted abstain cell is invented.
    let Reply::Candidate(candidate) = host
        .handle
        .call(Request::TrainRetrievalSupportedBound {
            policy_id: host.policy.clone(),
            dataset: cold_dataset,
            profile: TerminalSupportedCellProfileV1 {
                cells: TerminalCellProfileV1 {
                    artifact_id: owners::id("objective-native-next-candidate")?,
                    producer_id: owners::id("native-cell-producer")?,
                    generation: Generation::new(1)?,
                    sensor_id: owners::id("objective-native-state")?,
                    objective_digest: published.record.snapshot.objective_digest,
                    run_snapshot_digest:
                        codex_hepta_agentd::agentd_intelligence_decision_snapshot_digest_v1(
                            &published.record,
                            published.expected.snapshot_digest,
                        )?,
                    unit_profile_digest: owners::digest("capture.units"),
                    action_ids: vec![owners::id("action.read")?],
                    minimum_samples_per_action: 1,
                },
                candidate_ids: host.original.decision.candidate_ids.clone(),
            },
            source_bindings: vec![SignedDecisionReplayBindingV1 {
                binding: source_binding,
                evidence: source_evidence,
            }],
        })
        .await?
    else {
        return Err("original candidate owner did not train the real sample".into());
    };
    let artifact = candidate.artifact();
    assert_eq!(
        artifact.objective_digest,
        published.record.snapshot.objective_digest
    );
    assert_eq!(
        artifact.dataset_digest,
        dataset.dataset().snapshot.dataset_digest
    );
    assert_eq!(
        artifact.sensor_core_digest,
        published.expected.snapshot_digest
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
    let prediction = loaded.predict(
        &owners::id("objective-native-state")?,
        &owners::id("action.read")?,
    )?;
    assert_eq!(
        (prediction.value, prediction.authority),
        (FixedQ32::ONE, AuthorityPosture::DENY_ALL)
    );
    assert!(
        loaded
            .predict(
                &owners::id("objective-native-state")?,
                &owners::id("abstain")?
            )
            .is_err()
    );
    let replay = host
        .driver
        .run_intelligence_with_retrieval_durable_learning(
            &mut control,
            host.request(),
            Some(&learning),
            &cancellation,
        )
        .await?;
    assert!(matches!(
        replay.capture,
        NativeDurableCaptureV1::HistoricalOutcomeReceipt { .. }
    ));
    assert_eq!(host.records().await?, records);
    assert_eq!(ledger_bytes(&host)?, ledger_before);
    assert_eq!(std::fs::read(&journal)?, journal_before);
    assert_eq!(
        candidate_loop::artifact_bytes(&host.root.path().join("artifacts"))?,
        artifacts_before
    );
    assert_eq!(physical.requests().len(), 1);
    assert_eq!(observer.calls.load(Ordering::SeqCst), 1);
    assert_eq!(endpoint.submits.load(Ordering::SeqCst), 1);
    endpoint.stop().await?;
    host.shutdown().await;
    Ok(())
}
