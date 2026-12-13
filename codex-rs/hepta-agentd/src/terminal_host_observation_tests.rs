//! Isolated read-only driver for the signed ObjectiveStart acceptance test.
//! The actual file read is local. Model, provider and observer identities are
//! test fixtures and the value measures byte equality only.
use codex_hepta_bellman_operator::TerminalCellProfileV1;
use codex_hepta_learning_ledger::AuthenticatedOutcomeV1;
use codex_hepta_learning_ledger::CreditAllocationBatchV1;
use codex_hepta_learning_ledger::CreditAllocationV1;
use codex_hepta_learning_ledger::DatasetFreezePlanV2;
use codex_hepta_learning_ledger::HistoricalAppendStateV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::OutcomeTerminalityV1;
use codex_hepta_learning_ledger::OutcomeWatermarkV1;
use codex_hepta_learning_ledger::credit_batch_signing_payload_v2;
use codex_hepta_learning_ledger::dataset_freeze_signing_payload_v2;
use codex_hepta_learning_ledger::finalize_credit_batch;
use codex_hepta_learning_ledger::outcome_signing_payload_v2;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::CognitiveScope;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_memory::LedgerSourceKind;
use codex_hepta_memory::MemoryDraft;
use codex_hepta_memory::MemoryLifecycleState;
use codex_hepta_memory::MemoryRevisionDraft;
use codex_hepta_memory::MemoryVerification;
use codex_hepta_memory::SharedExperienceGrantV1;
use codex_hepta_memory::SharedExperiencePurposeV1;
use codex_hepta_memory::SharedExperienceUseV1;
use codex_hepta_memory::SourceDraft;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;

use super::Reply;
use super::Request;
use super::digest;
use super::id;
use super::now_ms;
use super::profile_json;
use super::support::TerminalSigning;
use crate::AgentRunPhase;
use crate::AgentdClient;
use crate::AgentdIdentity;
use crate::NativeTerminalBoundaryV1;
use crate::NativeTerminalDecisionV1;
use crate::NativeTerminalObservationV1;
use crate::NativeTerminalPhysicalStatusV1;
use crate::SharedTerminalRuntimeHandleV1;
use crate::SignedNativeTerminalOutcomeV1;
use crate::decision_replay_binding_payload_v1;
use crate::native_terminal_outcome_relation_payload_v1;

pub(super) async fn grant(
    identity: &AgentdIdentity,
    store: &CognitiveStore,
) -> (CognitiveAccess, SharedExperienceUseV1) {
    let access = CognitiveAccess::agent_private(store.owner_agent_id().clone());
    let now = i64::try_from(now_ms().unwrap() / 1_000).unwrap();
    let content = String::from_utf8(profile_json()).unwrap();
    let citation = store
        .append_source(
            &access,
            &SourceDraft {
                scope: CognitiveScope::AgentPrivate,
                kind: LedgerSourceKind::PersistedToolResult,
                event_key: "terminal.fixture.read".into(),
                content: content.as_bytes().to_vec(),
                observed_at_unix_seconds: now,
            },
        )
        .await
        .unwrap();
    let memory = store
        .remember_memory(
            &access,
            &MemoryDraft {
                stable_key: "terminal.fixture.memory".into(),
                revision: MemoryRevisionDraft {
                    scope: CognitiveScope::AgentPrivate,
                    content,
                    verification: MemoryVerification::Verified,
                    lifecycle: MemoryLifecycleState::Active,
                    valid_from_unix_seconds: now,
                    valid_to_unix_seconds: None,
                    citations: vec![citation],
                },
            },
        )
        .await
        .unwrap();
    let source = store
        .grant_shared_experience(
            &access,
            &SharedExperienceGrantV1 {
                memory_id: memory.id.memory_id,
                memory_revision: memory.id.revision,
                consumer: FederationConsumerAccess::new(
                    identity.agent_id.clone(),
                    codex_hepta_memory::workspace_binding_digest(&identity.workspace),
                ),
                purpose: SharedExperiencePurposeV1::Replay {
                    parameter_scope: "native.terminal".into(),
                    artifact_consumer: identity.agent_id.clone(),
                },
                expires_at_unix_seconds: now + 300,
            },
            0,
        )
        .await
        .unwrap();
    (access, source)
}

pub(super) async fn observe(
    identity: &AgentdIdentity,
    client: &AgentdClient,
    queue: &SharedTerminalRuntimeHandleV1,
    source: &SharedExperienceUseV1,
    signing: &TerminalSigning,
    intent: &NativeTerminalDecisionV1,
) -> Digest32 {
    let Reply::HistoricalAppend(Some(ack)) = queue
        .call(Request::HistoricalDecision {
            predecessor: intent.predecessor,
            decision: Box::new(intent.decision.clone()),
            evidence: Box::new(intent.evidence.clone()),
        })
        .await
        .unwrap()
    else {
        panic!("durable Decision receipt");
    };
    assert_eq!(ack.state, HistoricalAppendStateV1::WitnessAcknowledged);
    let run_id = &intent.decision.episode_id;
    let attached = client
        .run_status(run_id.to_string())
        .await
        .unwrap()
        .unwrap();
    assert_eq!(attached.phase, AgentRunPhase::ContextAttached);
    let dispatched = client
        .run_mark_dispatched(run_id.to_string(), attached.revision)
        .await
        .unwrap();
    let output = std::fs::read(identity.home_root.join("objective-capture-profile.json")).unwrap();
    let terminal = client
        .run_observe_terminal(
            run_id.to_string(),
            dispatched.revision,
            AgentRunPhase::Succeeded,
            true,
        )
        .await
        .unwrap();
    let observation = NativeTerminalObservationV1 {
        agent_id: identity.agent_id.clone(),
        spawn_generation: identity.spawn_generation,
        run_id: run_id.clone(),
        handoff_revision: attached.revision,
        context_digest: attached.context_digest.unwrap().parse().unwrap(),
        envelope_digest: attached
            .compilation_receipt_digest
            .unwrap()
            .parse()
            .unwrap(),
        operation_id: id(&format!("read.{run_id}")),
        native_payload_digest: digest("fixture.read.objective-profile"),
        thread_id: id("fixture.thread"),
        turn_id: run_id.clone(),
        model: "fixture-read-only".into(),
        model_provider: "fixture-local".into(),
        codex_request_digest: intent.decision.run_snapshot_digest,
        source_admission_digest: source.source_support_digest().as_str().parse().unwrap(),
        correlation_digest: ack.append.event_digest,
        output_digest: Digest32::of_bytes(&output),
        output_tokens: None,
        physical_status: NativeTerminalPhysicalStatusV1::Completed,
        boundary: NativeTerminalBoundaryV1::Succeeded,
    };
    let Reply::NativeTerminalPrepared(prepared) = queue
        .call(Request::PrepareNativeTerminal {
            policy_id: source.policy_id().clone(),
            observation: Box::new(observation),
            decision: Box::new(intent.clone()),
        })
        .await
        .unwrap()
    else {
        panic!("capture preparation");
    };
    let binding = prepared.binding();
    assert_eq!(binding.decision_event_digest, ack.append.event_digest);
    let now = now_ms().unwrap();
    let outcome = AuthenticatedOutcomeV1 {
        record_id: id(&format!("outcome.record.{run_id}")),
        outcome_id: id(&format!("outcome.{run_id}")),
        episode_id: run_id.clone(),
        observer: signing.principals[1].clone(),
        observed_at: Some(now),
        value: Some(if output == profile_json() {
            FixedQ32::ONE
        } else {
            FixedQ32::ZERO
        }),
        unit_profile_digest: digest("fixture.exact-match"),
        support_digest: binding.outcome_support_digest().unwrap(),
        watermark: OutcomeWatermarkV1 {
            latest_observable_at: now,
            expected_delay_profile_digest: digest("fixture.immediate"),
            terminality: OutcomeTerminalityV1::Terminal,
            censoring_reason: None,
            correction_predecessor: None,
            finalized_at: Some(now),
        },
    };
    let signed = SignedNativeTerminalOutcomeV1 {
        outcome_evidence: signing
            .sign(
                LearningEvidenceRoleV1::Observer,
                &outcome_signing_payload_v2(&outcome),
            )
            .unwrap(),
        relation_evidence: signing
            .sign(
                LearningEvidenceRoleV1::Observer,
                &native_terminal_outcome_relation_payload_v1(binding, &outcome).unwrap(),
            )
            .unwrap(),
        outcome,
    };
    let predecessor = prepared.expected_predecessor();
    let Reply::Append(receipt) = queue
        .call(Request::CommitNativeTerminal {
            prepared,
            signed: Box::new(signed.clone()),
        })
        .await
        .unwrap()
    else {
        panic!("capture ACK");
    };
    let batch = CreditAllocationBatchV1 {
        batch_id: id(&format!("credit.{run_id}")),
        episode_id: run_id.clone(),
        outcome_id: signed.outcome.outcome_id.clone(),
        allocator: signing.principals[3].clone(),
        terminal_outcome: signed.outcome.value.unwrap(),
        allocations: vec![CreditAllocationV1 {
            target_id: id("fixture.readout"),
            credit: signed.outcome.value.unwrap(),
        }],
        conservation_residual: FixedQ32::ZERO,
        support_digest: receipt.event_digest,
        finalized: true,
    };
    let Reply::HistoricalAppend(Some(history)) = queue
        .call(Request::HistoricalOutcome {
            predecessor,
            outcome: Box::new(signed.outcome),
            evidence: Box::new(signed.outcome_evidence),
        })
        .await
        .unwrap()
    else {
        panic!("durable Outcome");
    };
    assert_eq!(history.state, HistoricalAppendStateV1::WitnessAcknowledged);
    assert_eq!(history.append.chain_digest, receipt.chain_digest);
    client
        .run_release_closed(run_id.to_string(), terminal.revision)
        .await
        .unwrap();
    let digest = finalize_credit_batch(batch.clone(), now_ms().unwrap())
        .unwrap()
        .batch_digest;
    let payload = credit_batch_signing_payload_v2(&batch, digest);
    let wrong_role = signing
        .sign(LearningEvidenceRoleV1::Observer, &payload)
        .unwrap();
    assert!(
        queue
            .append_terminal_credit_v4(receipt.chain_digest, batch.clone(), wrong_role)
            .await
            .is_err()
    );
    let evidence = signing
        .sign(LearningEvidenceRoleV1::CreditAllocator, &payload)
        .unwrap();
    let mut broken = batch.clone();
    broken.conservation_residual = FixedQ32::ONE;
    assert!(
        queue
            .append_terminal_credit_v4(receipt.chain_digest, broken, evidence.clone())
            .await
            .is_err()
    );
    let Reply::Append(credit) = queue
        .append_terminal_credit_v4(receipt.chain_digest, batch.clone(), evidence.clone())
        .await
        .unwrap()
    else {
        panic!("credit receipt");
    };
    let Reply::Append(replayed) = queue
        .append_terminal_credit_v4(receipt.chain_digest, batch, evidence)
        .await
        .unwrap()
    else {
        panic!("credit replay");
    };
    assert_eq!(replayed.chain_digest, credit.chain_digest);
    assert_eq!(replayed.sequence, credit.sequence);
    credit.chain_digest
}

pub(super) async fn fit(
    queue: &SharedTerminalRuntimeHandleV1,
    source: &SharedExperienceUseV1,
    signing: &TerminalSigning,
    first: &NativeTerminalDecisionV1,
    second: &NativeTerminalDecisionV1,
) {
    let Reply::Snapshot(snapshot) = queue.call(Request::Snapshot).await.unwrap() else {
        panic!("ledger snapshot");
    };
    assert_eq!(snapshot.records().len(), 6);
    let objective_digest = first.decision.objective_digest;
    let plan = DatasetFreezePlanV2 {
        snapshot_id: id("terminal.fixture.freeze"),
        objective_digest,
        inclusion_policy_digest: digest("terminal.fixture.all"),
    };
    let evidence = signing
        .sign(
            LearningEvidenceRoleV1::Evaluator,
            &dataset_freeze_signing_payload_v2(&snapshot, &plan).unwrap(),
        )
        .unwrap();
    let prepared = queue
        .prepare_executable_replay_v4(source.policy_id().clone(), plan, evidence)
        .await
        .unwrap();
    assert_eq!(prepared.bindings().len(), 2);
    assert_eq!(prepared.dataset().snapshot.source_record_digests.len(), 6);
    let signatures = prepared
        .bindings()
        .iter()
        .map(|binding| {
            signing
                .sign(
                    LearningEvidenceRoleV1::Generator,
                    &decision_replay_binding_payload_v1(binding).unwrap(),
                )
                .unwrap()
        })
        .collect();
    let profile = TerminalCellProfileV1 {
        artifact_id: id("terminal.fixture.candidate"),
        producer_id: id("terminal.fixture.producer"),
        generation: Generation::new(1).unwrap(),
        sensor_id: id("terminal.fixture.neural"),
        objective_digest,
        run_snapshot_digest: first.decision.run_snapshot_digest,
        unit_profile_digest: digest("fixture.exact-match"),
        action_ids: vec![id("action.read")],
        minimum_samples_per_action: 1,
    };
    let receipts = vec![
        first.decision.completeness.clone(),
        second.decision.completeness.clone(),
    ];
    let Reply::Candidate(candidate) = prepared.train(profile, receipts, signatures).await.unwrap()
    else {
        panic!("expected candidate");
    };
    let artifact = candidate.artifact();
    assert!(!artifact.authority.grants_any());
    assert_eq!(artifact.cells.len(), 2);
    for cell in &artifact.cells {
        assert_eq!(cell.sample_count, 1);
        assert_eq!(cell.mean_target, FixedQ32::ONE);
    }
}
