//! Artificial transport fixtures for original-owner integration tests. They
//! are visibly distinct from the opt-in real Qwen/process experiment.

use super::math_tests;
use super::test_realm::Realm;
use super::test_realm::TestResult;
use super::test_realm::digest;
use super::test_realm::id;
use crate::*;
use codex_hepta_learning_ledger::*;
use codex_hepta_memory::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::ProbabilityQ32;
use serde_json::json;

fn framed(domain: &[u8], parts: &[&[u8]], tail: &[u8]) -> Vec<u8> {
    let mut bytes = domain.to_vec();
    for part in parts {
        bytes.extend_from_slice(&(part.len() as u64).to_le_bytes());
        bytes.extend_from_slice(part);
    }
    bytes.extend_from_slice(tail);
    bytes
}

fn semantic(
    parent: &ObservedGoalErrorModelV1,
) -> TestResult<(Vec<u8>, SoftwareInferenceRequestV1, String)> {
    let request: SoftwareInferenceRequestV1 = serde_json::from_value(
        json!({"schema":"hepta.software-inference-request.v1",
        "request_id":"observed-test-run","candidates":[
            {"candidate_id":"program.left","view":{"schema":"hepta.software-view.v1","context":"numeric","specification":"protocol fixture identity","source":"def solve(value): return value"}},
            {"candidate_id":"program.right","view":{"schema":"hepta.software-view.v1","context":"numeric","specification":"protocol fixture identity","source":"def solve(value): return 0"}}]}),
    )?;
    let mut candidates = Vec::new();
    let mut operations = Vec::new();
    for (index, candidate) in request.candidates.iter().enumerate() {
        let row = math_tests::row(true);
        let evidence = Digest32::of_bytes(&crate::cell_semantic_wire::public_canonical_bytes(
            &serde_json::to_value(&candidate.view)?,
        )?)
        .to_string();
        let feature_id = format!("artificial-feature-{index}");
        let readout_id = format!("artificial-readout-{index}");
        let context = json!({"request_id":request.request_id,"candidate_id":candidate.candidate_id,"stage":"predecision"});
        let counters =
            json!({"assessments":index+1,"forward_passes":index+1,"input_tokens":index+1});
        operations.push(json!({"operation_id":feature_id,"kind":"model_features","status":"completed","context":context,
            "wall_ns":1,"cpu_ns":1,"view":candidate.view,"evidence_sha256":evidence,"feature_dimension":1024,
            "model":"qwen","role":"neutral","inference_kind":"frozen_final_hidden","base_sha256":parent.base,
            "prompt_token_ids":[1],"prompt_tokens":1,"counters":counters}));
        operations.push(json!({"operation_id":readout_id,"kind":"trained_pred_readout","status":"completed","context":context,
            "wall_ns":1,"cpu_ns":1,"feature_operation_id":feature_id,"checkpoint_sha256":parent.original_checkpoint()?.to_string(),
            "features_f32le_sha256":row.feature_f32le_sha256,"estimated_goal_error":0.5,"raw_goal_error_score":0.5,"counters":counters}));
        candidates.push(json!({"candidate_id":candidate.candidate_id,"evidence_sha256":evidence,"features":row.features,
            "features_f32le_sha256":row.feature_f32le_sha256,"feature_operation_id":feature_id,"prediction_operation_id":readout_id,
            "estimated_goal_error":0.5,"estimated_success":0.5,"raw_goal_error_score":0.5}));
    }
    let operations = operations
        .into_iter()
        .flat_map(|value| {
            let mut b = serde_json::to_vec(&value).unwrap();
            b.push(b'\n');
            b
        })
        .collect::<Vec<_>>();
    let mut plan = serde_json::to_vec(
        &json!({"schema":"hepta.software-live-pred-plan.v1","checkpoint_sha256":parent.original_checkpoint()?.to_string(),"fixture":"no-model-execution"}),
    )?;
    let plan_digest = Digest32::of_bytes(&plan);
    plan.push(b'\n');
    let response = serde_json::to_vec(
        &json!({"schema":"hepta.software-inference-response.v1","status":"COMPLETED","request_id":request.request_id,
        "request_sha256":Digest32::of_bytes(&request.canonical_bytes()?).to_string(),"journal_id":plan_digest.to_string(),
        "checkpoint_sha256":parent.original_checkpoint()?.to_string(),"encoder_identity":parent.encoder(),"candidates":candidates,
        "score_semantics":"development-calibrated estimated goal_error; not a correctness certificate",
        "source_journal":{"name":"operations.jsonl","prefix_bytes":operations.len(),"prefix_sha256":Digest32::of_bytes(&operations).to_string()},
        "inference_cost":{"assessments":2,"forward_passes":2,"input_tokens":2},"request_wall_seconds":0.0,"session_wall_seconds":0.0}),
    )?;
    let source = framed(
        b"hepta.agentd.complete-live-semantic-source.v2",
        &[
            &request.canonical_bytes()?,
            &response,
            &operations,
            &plan,
            b"artificial-source-fixture",
            &1_u128.to_le_bytes(),
        ],
        &[],
    );
    Ok((
        source,
        request,
        candidates[0]["evidence_sha256"].as_str().unwrap().into(),
    ))
}

pub(super) struct Source {
    pub reference: ObservedGoalErrorSourceReferenceV1,
    pub outcome: AuthenticatedOutcomeV1,
    pub request: RegisteredSoftwareActionRequestV1,
    pub receipt: RegisteredSoftwareOutcomeReceiptV1,
}

pub(super) async fn install(
    realm: &Realm,
    parent: &ObservedGoalErrorModelV1,
) -> TestResult<Source> {
    install_profile(realm,parent,SourceProfile::Canonical).await
}

pub(super) async fn install_independent(realm:&Realm,parent:&ObservedGoalErrorModelV1) -> TestResult<Source> {
    install_profile(realm,parent,SourceProfile::Independent).await
}
enum SourceProfile { Canonical,Independent }
async fn install_profile(realm:&Realm,parent:&ObservedGoalErrorModelV1,profile:SourceProfile) -> TestResult<Source> {
    let (semantic, request, evidence) = semantic(parent)?;
    let ids = vec![id("program.left"), id("program.right"), id("abstain")];
    let decision = ProductionDecisionV2 {
        record_id: id("observed-test-decision"),
        episode_id: id(&request.request_id),
        run_snapshot_digest: digest("observed-test-snapshot"),
        objective_digest: digest("observed-test-objective"),
        policy_digest: digest("observed-test-policy"),
        candidate_ids: ids.clone(),
        selected_candidate_id: ids[0].clone(),
        selected_propensity: ProbabilityQ32::ONE,
        completeness: CandidateSetCompletenessReceiptV1 {
            set_id: id("observed-test-set"),
            state_digest: digest("test-state"),
            generator_id: id("observed-generator"),
            generator_code_digest: digest("test-code"),
            grammar_digest: digest("test-grammar"),
            hard_filter_digest: digest("test-filter"),
            truncation_digest: digest("test-truncation"),
            candidates_digest: candidate_ids_digest_v2(&ids),
            candidate_count: 3,
            omitted_count_bound: 0,
            canonical_order_digest: candidate_order_digest_v2(&ids),
            complete_for_generator: true,
        },
        support_digest: digest("explicit-artificial-transport-protocol"),
    };
    let decision_evidence = realm.sign(
        LearningEvidenceRoleV1::Generator,
        &decision_signing_payload_v2(&decision)?,
    )?;
    let decision_append = realm.learning.with_writer(|writer| {
        writer.append_decision(
            writer.snapshot()?.head_digest,
            decision.clone(),
            &decision_evidence,
            realm.now,
        )
    })??;
    let descriptor = RegisteredSoftwareActionRequestV1 {
        schema: "hepta.registered-software-action.v1".into(),
        run_id: request.request_id.clone(),
        action_id: "observed-test-action".into(),
        episode_id: "registered-fixture-episode".into(),
        candidate_id: "program.left".into(),
        public_evidence_sha256: evidence.clone(),
        policy_receipt_sha256: digest("protocol-policy-receipt").to_string(),
    };
    let descriptor_bytes =
        crate::cell_semantic_wire::public_canonical_bytes(&serde_json::to_value(&descriptor)?)?;
    let operation = digest("artificial-outcome-operation");
    let mut result = serde_json::to_value(&descriptor)?;
    result["schema"] = json!("hepta.registered-software-action-result.v1");
    result["status"] = json!("COMPLETED");
    result["verdict"] = json!("FAIL");
    result["child_attempts"] = json!(1);
    result["completed_observations"] = json!(1);
    result["outcome"] = json!({"schema":"hepta.software-outcome.v1","evidence_sha256":evidence,"task_id":evidence,"operation_id":operation.to_string(),"goal_error":true});
    let result = serde_json::to_vec(&result)?;
    let receipt = crate::registered_software_result::TerminalReceipt {
        schema: "hepta.agentd.registered-program-terminal.v1".into(),
        request_digest: Digest32::of_bytes(&descriptor_bytes).to_string(),
        stdout_digest: Digest32::of_bytes(&result).to_string(),
        stderr_digest: Digest32::of_bytes(b"").to_string(),
        witness_digest: Digest32::of_bytes(b"test-witness").to_string(),
        grant_digest: Digest32::of_bytes(b"test-grant").to_string(),
        exit_code: Some(0),
        elapsed_nanos: 1,
        completed_unix_ms: realm.now,
        interrupted: false,
    };
    let action = framed(
        match profile {
            SourceProfile::Canonical=>b"hepta.agentd.selected-registered-program-observation.v1",
            SourceProfile::Independent=>b"hepta.agentd.independently-verified-registered-program-observation.v1",
        },
        &[
            &descriptor_bytes,
            &serde_json::to_vec(&receipt)?,
            &result,
            b"",
            b"test-witness",
            b"test-grant",
        ],
        &[0; 64],
    );
    // Artificial protocol source, using the real producer's ordering: the
    // signed relation binds the already-appended two original revision IDs.
    let mut citations = Vec::new();
    for (index, bytes) in [&semantic, &action].into_iter().enumerate() {
        citations.push(
            realm
                .memory
                .append_source(
                    &realm.access,
                    &SourceDraft {
                        scope: CognitiveScope::AgentPrivate,
                        kind: LedgerSourceKind::PersistedToolResult,
                        event_key: format!("artificial-protocol-source-{index}"),
                        content: bytes.clone(),
                        observed_at_unix_seconds: (realm.now / 1000) as i64,
                    },
                )
                .await?,
        );
    }
    let mut relation = json!({"schema":"hepta.actual-selected-program-outcome-relation.v1","counterfactual":false,
        "memory_citations":citations,
        "semantic_source_sha256":Digest32::of_bytes(&semantic).to_string(),"outcome_source_sha256":Digest32::of_bytes(&action).to_string(),
        "run_id":request.request_id,"action_id":descriptor.action_id,"candidate_id":descriptor.candidate_id,"public_evidence_sha256":evidence,
        "decision_record_id":decision.record_id.to_string(),"decision_event_sha256":decision_append.event_digest.to_string(),
        "ledger_binding_sha256":digest("observed-test-ledger").to_string(),"goal_error":true,"operation_id":operation.to_string(),"observed_at_ms":realm.now});
    if matches!(profile,SourceProfile::Independent) {
        relation["controller_source"]=json!("explicit-independent-registered-verification");
        relation["canonical_observation_sha256"]=serde_json::Value::Null;
    }
    let relation_bytes = serde_json::to_vec(&relation)?;
    let relation_digest = Digest32::of_bytes(&relation_bytes);
    let outcome = AuthenticatedOutcomeV1 {
        record_id: id("observed-test-outcome"),
        outcome_id: id("observed-test-result"),
        episode_id: decision.episode_id.clone(),
        observer: realm.principal(LearningEvidenceRoleV1::Observer),
        observed_at: Some(realm.now),
        value: Some(FixedQ32::ZERO),
        unit_profile_digest: Digest32::of_bytes(
            b"hepta.registered-program.actual-selected-reference-success.v1:1-goal_error",
        ),
        support_digest: relation_digest,
        watermark: OutcomeWatermarkV1 {
            latest_observable_at: realm.now,
            expected_delay_profile_digest: digest("test-delay"),
            terminality: OutcomeTerminalityV1::Terminal,
            censoring_reason: None,
            correction_predecessor: None,
            finalized_at: Some(realm.now),
        },
    };
    let mut payload = b"hepta.agentd.registered-program.signed-outcome-join.v1".to_vec();
    payload.extend_from_slice(&(relation_bytes.len() as u64).to_le_bytes());
    payload.extend_from_slice(&relation_bytes);
    payload.extend_from_slice(&outcome_signing_payload_v2(&outcome));
    let signed = SignedNativeTerminalOutcomeV1 {
        outcome: outcome.clone(),
        outcome_evidence: realm.sign(
            LearningEvidenceRoleV1::Observer,
            &outcome_signing_payload_v2(&outcome),
        )?,
        relation_evidence: realm.sign(LearningEvidenceRoleV1::Observer, &payload)?,
    };
    let signed_bytes = serde_json::to_vec(
        &json!({"schema":"hepta.registered-program.original-signed-outcome.v1","signed":NativeTerminalSignedOutcomeWireV1::from_signed(&signed),
        "relation":relation,"relation_payload_sha256":Digest32::of_bytes(&payload).to_string()}),
    )?;
    let append = realm.learning.with_writer(|writer| {
        writer.append_outcome(
            writer.snapshot()?.head_digest,
            outcome.clone(),
            &signed.outcome_evidence,
            realm.now,
        )
    })??;
    citations.push(
        realm
            .memory
            .append_source(
                &realm.access,
                &SourceDraft {
                    scope: CognitiveScope::AgentPrivate,
                    kind: LedgerSourceKind::PersistedToolResult,
                    event_key: "artificial-protocol-source-2".into(),
                    content: signed_bytes.clone(),
                    observed_at_unix_seconds: (realm.now / 1000) as i64,
                },
            )
            .await?,
    );
    let index = serde_json::to_string(
        &json!({"schema":"hepta.registered-program.observed-feedback-index.v1","authority":"descriptive-original-source-only",
        "request_sha256":Digest32::of_bytes(&descriptor_bytes).to_string(),
        "decision_event_sha256":decision_append.event_digest.to_string(),
        "semantic_source_sha256":Digest32::of_bytes(&semantic).to_string(),"outcome_source_sha256":Digest32::of_bytes(&action).to_string(),
        "signed_source_sha256":Digest32::of_bytes(&signed_bytes).to_string(),"relation_sha256":relation_digest.to_string(),
        "outcome_event_sha256":append.event_digest.to_string(),"outcome_sequence":append.sequence.get(),"outcome_chain_sha256":append.chain_digest.to_string()}),
    )?;
    let memory = realm
        .memory
        .create_memory(
            &realm.access,
            &MemoryDraft {
                stable_key: "artificial-observed-feedback".into(),
                revision: MemoryRevisionDraft {
                    scope: CognitiveScope::AgentPrivate,
                    content: index,
                    verification: MemoryVerification::Verified,
                    lifecycle: MemoryLifecycleState::Active,
                    valid_from_unix_seconds: (realm.now / 1000) as i64,
                    valid_to_unix_seconds: None,
                    citations,
                },
            },
        )
        .await?;
    Ok(Source {
        reference: ObservedGoalErrorSourceReferenceV1 {
            memory_id: memory.id.memory_id.clone(),
            revision: memory.id.revision,
            content_digest: Digest32::of_bytes(memory.content.as_bytes()),
        },
        outcome,
        request: descriptor,
        receipt: RegisteredSoftwareOutcomeReceiptV1 {
            append: Some(append),
            semantic_source: memory.citations[0].clone(),
            outcome_source: memory.citations[1].clone(),
            relation_digest,
            feedback_memory: Some(memory),
        },
    })
}
