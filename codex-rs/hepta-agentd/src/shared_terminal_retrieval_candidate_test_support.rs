//! Actual configured owners with independently signed fixture terminal targets.
//! Native coordinates use the existing actor fixture; Worker tests cover its
//! separate original Started journal. These are not live provider observations.

use std::fs::File;

use codex_hepta_bellman_operator::TerminalCellProfileV1;
use codex_hepta_bellman_operator::encode_tabular_payload_v1;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_learning_artifacts::ArtifactPublicationReceiptV1;
use codex_hepta_learning_artifacts::LearningArtifactPublishRequestV1;
use codex_hepta_learning_ledger::DatasetFreezePlanV2;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_learning_ledger::OutcomeTerminalityV1;
use codex_hepta_learning_ledger::dataset_freeze_signing_payload_v2;
use codex_hepta_learning_ledger::decision_signing_payload_v2;
use codex_hepta_learning_ledger::outcome_signing_payload_v2;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::DecisionReplayBindingV1;
use crate::NativeTerminalDecisionV1;
use crate::PreparedNativeRetrievalTerminalCaptureV2;
use crate::SharedRetrievalDatasetEvidenceV1;
use crate::SharedRetrievalDatasetV1;
use crate::SharedRetrievalOutcomeRelationV1;
use crate::SharedTerminalCandidateV1;
use crate::SharedTerminalRuntimeModelV1;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;
use crate::SignedDecisionReplayBindingV1;
use crate::SignedNativeTerminalOutcomeV1;
use crate::decision_replay_binding_payload_v1;
use crate::native_retrieval_terminal_capture_payload_v2;
use crate::native_retrieval_terminal_outcome_relation_payload_v2;

use super::super::super::super::training::publication_request;
use super::super::support::RetrievalCapture;
use super::super::support::assignment;
use super::super::support::digest;
use super::super::support::rebind;

pub(super) fn id(value: &str) -> StableId {
    StableId::new(value).expect("fixture stable identity")
}

pub(super) fn now() -> u64 {
    crate::authbus_ingress::now_ms().expect("actual owner clock")
}

async fn run_method(
    fixture: &RetrievalCapture,
    method: crate::AgentdMethod,
) -> crate::AgentRunReceipt {
    let inner = &fixture.capture.fixture;
    let response = inner
        .state
        .response(
            /*request_id*/ 1,
            inner.identity.spawn_generation,
            method,
        )
        .await
        .expect("actual original run owner");
    let crate::AgentdPayload::RunReceipt(receipt) = response.payload else {
        panic!("original run receipt");
    };
    receipt
}

async fn prepare_second(
    fixture: &RetrievalCapture,
) -> Box<PreparedNativeRetrievalTerminalCaptureV2> {
    let inner = &fixture.capture.fixture;
    let predecessor = fixture
        .capture
        .records()
        .last()
        .expect("first Outcome")
        .chain_digest;
    let mut decision = fixture.capture.original.decision.clone();
    decision.record_id = id("retrieval-abstain.decision");
    decision.episode_id = id("retrieval-abstain.episode");
    decision.selected_candidate_id = id("abstain");
    decision.completeness.set_id = id("retrieval-abstain.candidate-set");
    let evidence = inner.signing.sign(
        LearningEvidenceRoleV1::Generator,
        &decision_signing_payload_v2(&decision).expect("second Decision signing bytes"),
    );
    inner
        .learning
        .append_decision(predecessor, decision.clone(), evidence.clone(), now())
        .expect("second actual Decision append");
    let original = NativeTerminalDecisionV1 {
        predecessor,
        decision,
        evidence,
    };
    let generation = inner
        .state
        .current_generation()
        .expect("actual Fleet generation");
    let mut fence = b"hepta:agentd:objective-fence:v1\0".to_vec();
    fence.extend_from_slice(inner.identity.agent_id.as_str().as_bytes());
    fence.extend_from_slice(&inner.identity.spawn_generation.to_be_bytes());
    fence.extend_from_slice(&generation.to_be_bytes());
    let snapshot = crate::AgentRunSnapshot {
        run_id: original.decision.episode_id.to_string(),
        request_digest: digest("retrieval-abstain-request").to_string(),
        objective_digest: original.decision.objective_digest.to_string(),
        body_digest: digest("retrieval-abstain-body").to_string(),
        artifact_set_digest: digest("retrieval-abstain-artifacts").to_string(),
        authority_epoch: 7,
        generation,
        fence_digest: Sha256Digest::for_bytes(&fence).as_str().to_string(),
        deadline_ms: now() + 30_000,
    };
    let admitted = run_method(
        fixture,
        crate::AgentdMethod::RunStart {
            snapshot: snapshot.clone(),
        },
    )
    .await;
    let mut observation = fixture.capture.observation.clone();
    observation.run_id = original.decision.episode_id.clone();
    observation.operation_id = id("retrieval-abstain.operation");
    observation.context_digest = digest("retrieval-abstain-context");
    observation.envelope_digest = digest("retrieval-abstain-envelope");
    observation.thread_id = id("retrieval-abstain.thread");
    observation.turn_id = id("retrieval-abstain.turn");
    observation.output_digest = digest("second fixture physical output");
    let attached = run_method(
        fixture,
        crate::AgentdMethod::RunAttachContext {
            expected_revision: admitted.revision,
            attachment: crate::AgentContextAttachment {
                run_id: snapshot.run_id.clone(),
                request_digest: snapshot.request_digest,
                objective_digest: snapshot.objective_digest,
                body_digest: snapshot.body_digest,
                artifact_set_digest: snapshot.artifact_set_digest,
                authority_epoch: snapshot.authority_epoch,
                generation,
                fence_digest: snapshot.fence_digest,
                deadline_ms: snapshot.deadline_ms,
                context_digest: observation.context_digest.to_string(),
                compilation_receipt_digest: observation.envelope_digest.to_string(),
            },
        },
    )
    .await;
    observation.handoff_revision = attached.revision;
    let dispatched = run_method(
        fixture,
        crate::AgentdMethod::RunMarkDispatched {
            run_id: snapshot.run_id.clone(),
            expected_revision: attached.revision,
        },
    )
    .await;
    run_method(
        fixture,
        crate::AgentdMethod::RunObserveTerminal {
            run_id: snapshot.run_id,
            expected_revision: dispatched.revision,
            phase: crate::AgentRunPhase::Succeeded,
            terminal_observed: true,
        },
    )
    .await;
    let mut retrieval = fixture.input.clone();
    retrieval.selector = assignment(
        &fixture.sink,
        &inner.identity.agent_id,
        inner.identity.spawn_generation,
        /*wire_id*/ 7,
        "second-publication",
        /*exposed*/ true,
    );
    retrieval.native_use.native_request_id = observation.operation_id.to_string();
    retrieval.native_use.native_request_digest = digest("second-native-request").to_string();
    retrieval.native_use.native_dispatch_digest = digest("second-native-dispatch").to_string();
    retrieval.native_use.physical_record_digest =
        digest("second-fixture-physical-record").to_string();
    rebind(&mut retrieval);
    let Reply::NativeRetrievalTerminalPrepared(prepared) = inner
        .handle
        .call(Request::PrepareNativeRetrievalTerminal {
            policy_id: fixture.capture.source.policy_id().clone(),
            observation: Box::new(observation),
            decision: Box::new(original),
            retrieval: Box::new(retrieval),
        })
        .await
        .expect("second actual native terminal prepare")
    else {
        panic!("retrieval Prepare reply");
    };
    prepared
}

fn signed_terminal(
    fixture: &RetrievalCapture,
    prepared: &PreparedNativeRetrievalTerminalCaptureV2,
    suffix: &str,
    value: FixedQ32,
) -> SignedNativeTerminalOutcomeV1 {
    let mut signed = fixture.signed(prepared.binding());
    signed.outcome.record_id = id(&format!("retrieval-{suffix}.outcome-record"));
    signed.outcome.outcome_id = id(&format!("retrieval-{suffix}.outcome"));
    signed.outcome.observed_at = Some(now() - 10);
    signed.outcome.value = Some(value);
    signed.outcome.watermark.terminality = OutcomeTerminalityV1::Terminal;
    signed.outcome.watermark.censoring_reason = None;
    signed.outcome.watermark.latest_observable_at = now();
    signed.outcome.watermark.finalized_at = Some(now());
    let signing = &fixture.capture.fixture.signing;
    signed.outcome_evidence = signing.sign(
        LearningEvidenceRoleV1::Observer,
        &outcome_signing_payload_v2(&signed.outcome),
    );
    signed.relation_evidence = signing.sign(
        LearningEvidenceRoleV1::Observer,
        &native_retrieval_terminal_outcome_relation_payload_v2(prepared.binding(), &signed.outcome)
            .expect("complete retrieval relation signing bytes"),
    );
    signed
}

pub(super) async fn append_targets(
    fixture: &RetrievalCapture,
) -> Vec<SharedRetrievalOutcomeRelationV1> {
    let mut relations = Vec::new();
    for (suffix, value) in [("read", FixedQ32::ONE), ("abstain", FixedQ32::ZERO)] {
        let prepared = if suffix == "read" {
            fixture.prepare().await
        } else {
            prepare_second(fixture).await
        };
        let bytes = native_retrieval_terminal_capture_payload_v2(prepared.binding())
            .expect("original capture bytes");
        let predecessor = prepared.expected_predecessor();
        let signed = signed_terminal(fixture, &prepared, suffix, value);
        let relation = SharedRetrievalOutcomeRelationV1::new(bytes, predecessor, signed.clone())
            .expect("bounded original claim");
        let Reply::Append(_) = fixture
            .capture
            .fixture
            .handle
            .call(Request::CommitNativeRetrievalTerminal {
                prepared,
                signed: Box::new(signed),
            })
            .await
            .expect("original signed Outcome append")
        else {
            panic!("Outcome ACK");
        };
        relations.push(relation);
    }
    relations
}

pub(super) fn freeze_request(
    fixture: &RetrievalCapture,
    relations: Vec<SharedRetrievalOutcomeRelationV1>,
) -> Request {
    let inner = &fixture.capture.fixture;
    let plan = DatasetFreezePlanV2 {
        snapshot_id: id("retrieval-frozen-dataset"),
        objective_digest: digest("native-objective"),
        inclusion_policy_digest: digest("native-qualified-terminal-episodes"),
    };
    let snapshot = inner
        .learning
        .with_writer(|writer| writer.snapshot())
        .expect("original writer")
        .expect("snapshot");
    let evaluator = inner.signing.sign(
        LearningEvidenceRoleV1::Evaluator,
        &dataset_freeze_signing_payload_v2(&snapshot, &plan).expect("original freeze payload"),
    );
    Request::FreezeRetrieval {
        plan,
        evidence: Box::new(
            SharedRetrievalDatasetEvidenceV1::new(evaluator, relations)
                .expect("bounded relation set"),
        ),
    }
}

pub(super) async fn freeze(
    fixture: &RetrievalCapture,
    relations: Vec<SharedRetrievalOutcomeRelationV1>,
) -> Box<SharedRetrievalDatasetV1> {
    let Reply::RetrievalDataset(dataset) = fixture
        .capture
        .fixture
        .handle
        .call(freeze_request(fixture, relations))
        .await
        .expect("actual owner-derived retrieval dataset")
    else {
        panic!("retrieval dataset reply");
    };
    dataset
}

pub(super) fn source_bindings(
    fixture: &RetrievalCapture,
    dataset: &SharedRetrievalDatasetV1,
) -> Vec<SignedDecisionReplayBindingV1> {
    source_bindings_from(fixture, dataset, &fixture.capture.source)
}

pub(super) fn source_bindings_from(
    fixture: &RetrievalCapture,
    dataset: &SharedRetrievalDatasetV1,
    source: &codex_hepta_memory::SharedExperienceUseV1,
) -> Vec<SignedDecisionReplayBindingV1> {
    fixture
        .capture
        .fixture
        .learning
        .with_writer(|writer| {
            writer
                .read_dataset_records(dataset.dataset(), now())
                .expect("actual frozen records")
                .into_iter()
                .filter(|record| matches!(record.event, LedgerEvent::AuthenticatedDecisionV2(_)))
                .map(|record| {
                    let binding = DecisionReplayBindingV1::for_decision(
                        source,
                        dataset.dataset().snapshot.dataset_digest,
                        record,
                    )
                    .expect("original Generator relation");
                    let evidence = fixture.capture.fixture.signing.sign(
                        LearningEvidenceRoleV1::Generator,
                        &decision_replay_binding_payload_v1(&binding)
                            .expect("Generator relation payload"),
                    );
                    SignedDecisionReplayBindingV1 { binding, evidence }
                })
                .collect()
        })
        .expect("original shared learning writer")
}

pub(super) fn profile() -> TerminalCellProfileV1 {
    TerminalCellProfileV1 {
        artifact_id: id("native-trained-terminal"),
        producer_id: id("native-cell-producer"),
        generation: Generation::new(1).expect("generation"),
        sensor_id: id("native-qualified-state"),
        objective_digest: digest("native-objective"),
        run_snapshot_digest: digest("native-run-snapshot"),
        unit_profile_digest: digest("capture.units"),
        action_ids: vec![id("read"), id("abstain")],
        minimum_samples_per_action: 1,
    }
}

pub(super) fn train_request(
    fixture: &RetrievalCapture,
    dataset: Box<SharedRetrievalDatasetV1>,
) -> Request {
    let source_bindings = source_bindings(fixture, &dataset);
    Request::TrainRetrievalBound {
        policy_id: fixture.capture.source.policy_id().clone(),
        dataset,
        profile: profile(),
        source_bindings,
    }
}

pub(super) async fn train(
    fixture: &RetrievalCapture,
    dataset: Box<SharedRetrievalDatasetV1>,
) -> Box<SharedTerminalCandidateV1> {
    let Reply::Candidate(candidate) = fixture
        .capture
        .fixture
        .handle
        .call(train_request(fixture, dataset))
        .await
        .expect("actual retrieval candidate training")
    else {
        panic!("candidate reply");
    };
    candidate
}

pub(super) async fn publish_and_load(
    fixture: &RetrievalCapture,
    candidate: &SharedTerminalCandidateV1,
) -> (
    SharedTerminalRuntimeModelV1,
    ArtifactPublicationReceiptV1,
    LearningArtifactPublishRequestV1,
) {
    let request = publication_request(candidate, now());
    let inner = &fixture.capture.fixture;
    let Reply::Publication(published) = inner
        .handle
        .call(Request::Publish {
            candidate: Box::new(candidate.clone()),
            request: Box::new(request.clone()),
        })
        .await
        .expect("actual artifact owner publication")
    else {
        panic!("publication reply");
    };
    let receipt = published.receipt().clone();
    let root = inner.root.path().join("artifacts");
    let snapshot = std::fs::read_dir(root.join("registries"))
        .expect("registries")
        .map(|entry| entry.expect("registry entry").path())
        .find(|path| {
            path.file_name()
                .expect("registry name")
                .to_string_lossy()
                .starts_with(&format!("{}-", receipt.registry_head_digest))
        })
        .expect("actual acknowledged registry");
    let payload = root.join("payloads").join(format!(
        "{}-{}.bin",
        candidate.artifact().artifact_id,
        Digest32::of_bytes(
            &encode_tabular_payload_v1(candidate.artifact()).expect("exact payload")
        )
    ));
    let Reply::Loaded(model) = inner
        .handle
        .call(Request::Load {
            publication: published,
            snapshot: File::open(snapshot).expect("registry file"),
            payload: File::open(payload).expect("payload file"),
        })
        .await
        .expect("original owner-pinned candidate load")
    else {
        panic!("loaded model reply");
    };
    (model, receipt, request)
}
