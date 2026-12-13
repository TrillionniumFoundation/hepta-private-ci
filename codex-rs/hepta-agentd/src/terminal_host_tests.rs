//! Real signed local control, owner execution and durable journal, isolated
//! credentials and readiness. No external tool or model is dispatched.

use std::sync::Arc;

use codex_hepta_contracts::AgentId;
use codex_hepta_intuition::AssignmentCommitmentV2;
use codex_hepta_intuition::CalibratedDecisionRequestV1;
use codex_hepta_intuition::CanonicalPolicyProfileV1;
use codex_hepta_intuition::CanonicalRiskRuleV1;
use codex_hepta_intuition::LearnedScorerContractV1;
use codex_hepta_intuition::PolicyGeneration;
use codex_hepta_intuition::ScoringCommitmentV2;
use codex_hepta_intuition::canonical_assignment_distribution_digest_v2;
use codex_hepta_intuition::canonical_candidate_identity_digest_v2;
use codex_hepta_intuition::canonical_completeness_evidence_payload_v1;
use codex_hepta_intuition::canonical_policy_profile_digest_v1;
use codex_hepta_intuition::canonical_profile_qualification_payload_v1;
use codex_hepta_intuition::canonical_runtime_commitment_payload_v2;
use codex_hepta_intuition::canonical_scored_outputs_digest_v2;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::FederationConsumerAccess;
use codex_hepta_objective::ObjectiveAdmissionContextV1;
use codex_hepta_objective::ObjectiveSourceAuthenticationV1;
use codex_hepta_objective::decode_admission_profile_json_v1;
use codex_hepta_objective::decode_source_envelope_json_v1;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::Revision;

use super::Fixture;
use super::attach;
use super::digest;
use super::id;
use super::now_ms;
use super::profile_json;
use super::request;
use super::sign_request;
use crate::AgentdIntelligenceInvocationV1;
use crate::AgentdIntuitionPolicyHostV1;
use crate::AgentdIntuitionPolicyPinsV2;
use crate::AgentdIntuitionProductInvocationV1;
use crate::AgentdObjectiveInputOwnerV1;
use crate::AgentdSharedReplayHostV1;
use crate::AgentdTerminalOwnersV4;
use crate::AgentdTerminalStageV4 as Stage;
use crate::IntuitionPolicyLearningSink;
use crate::ObjectiveInputCapacityV1;
use crate::ObjectiveStartOutcome;
use crate::SharedTerminalRuntimeReplyV1 as Reply;
use crate::SharedTerminalRuntimeRequestV1 as Request;
use crate::intelligence_product::terminal_fixture;
use crate::intuition_policy::shared_terminal_runtime_tests::support;
use crate::intuition_policy_serving::ServingProfile;
use crate::intuition_risk_rule_digest_v1;

#[path = "terminal_host_observation_tests.rs"]
mod observation;

fn product_evidence(
    request: &CalibratedDecisionRequestV1,
    signing: &support::TerminalSigning,
) -> (
    AgentdIntuitionPolicyPinsV2,
    AgentdIntuitionProductInvocationV1,
) {
    let profile = CanonicalPolicyProfileV1 {
        profile_id: id("terminal-profile"),
        policy_digest: request.policy_digest,
        objective_class_digest: request.objective_class_digest,
        generation: request.policy_generation,
        valid_from_sequence: request.calibration.valid_from_sequence,
        expires_after_sequence: request.calibration.expires_after_sequence,
        minimum_confidence: request.minimum_confidence,
        maximum_ece_ppm: request.maximum_ece_ppm,
        maximum_ood_false_acceptance_ppm: request.maximum_ood_false_acceptance_ppm,
        maximum_in_domain_score: request.ood.maximum_in_domain_score,
        risk_rule: CanonicalRiskRuleV1::HighOnlySlowPath,
        scorer: LearnedScorerContractV1 {
            model_digest: digest("terminal-model"),
            feature_schema_digest: digest("terminal-features"),
            output_schema_digest: digest("terminal-outputs"),
            score_semantics_digest: digest("terminal-score"),
            scorer_contract_digest: digest("terminal-contract"),
        },
        calibration_dataset_digest: digest("calibration-data"),
        ood_dataset_digest: digest("ood-data"),
        calibration_artifact_digest: request.calibration.artifact_digest,
        ood_artifact_digest: request.ood.artifact_digest,
    };
    let pins = AgentdIntuitionPolicyPinsV2 {
        policy_profile_digest: canonical_policy_profile_digest_v1(&profile).unwrap(),
        policy_digest: profile.policy_digest,
        policy_generation: PolicyGeneration::new(profile.generation).unwrap(),
        objective_class_digest: profile.objective_class_digest,
        model_artifact_digest: profile.scorer.model_digest,
        scorer_contract_digest: profile.scorer.scorer_contract_digest,
        calibration_artifact_digest: profile.calibration_artifact_digest,
        ood_artifact_digest: profile.ood_artifact_digest,
        risk_rule_digest: intuition_risk_rule_digest_v1(profile.risk_rule),
        rng_owner_digest: None,
    };
    let scoring = ScoringCommitmentV2 {
        model_artifact_digest: pins.model_artifact_digest,
        feature_snapshot_digest: request.state_digest,
        feature_schema_digest: profile.scorer.feature_schema_digest,
        scorer_contract_digest: pins.scorer_contract_digest,
        candidate_identity_digest: canonical_candidate_identity_digest_v2(&request.candidates)
            .unwrap(),
        scored_outputs_digest: canonical_scored_outputs_digest_v2(request).unwrap(),
        policy_digest: pins.policy_digest,
        policy_generation: pins.policy_generation,
    };
    let assignment = AssignmentCommitmentV2::Deterministic {
        distribution_digest: canonical_assignment_distribution_digest_v2(request).unwrap(),
    };
    let product = AgentdIntuitionProductInvocationV1 {
        completeness_evidence: signing
            .sign(
                LearningEvidenceRoleV1::Generator,
                &canonical_completeness_evidence_payload_v1(request).unwrap(),
            )
            .unwrap(),
        profile_qualification_evidence: signing
            .sign(
                LearningEvidenceRoleV1::Evaluator,
                &canonical_profile_qualification_payload_v1(&profile).unwrap(),
            )
            .unwrap(),
        runtime_evidence: signing
            .sign(
                LearningEvidenceRoleV1::Observer,
                &canonical_runtime_commitment_payload_v2(request, &profile, &scoring, &assignment)
                    .unwrap(),
            )
            .unwrap(),
        profile,
        scoring,
        assignment,
        expected_ledger_head: Digest32::ZERO,
        decision_evidence: None,
    };
    (pins, product)
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn native_v4_signed_objective_start_reaches_seven_owners_and_same_queue() {
    let (fixture, config) = Fixture::with_config(ServingProfile::Production).await;
    let identity = fixture.state.identity();
    assert_eq!(config.identity(), identity);
    assert!(!fixture.state.canonical_intelligence_enabled());
    let mut objective = request(&fixture, 1, &["read"]);
    let profile = decode_admission_profile_json_v1(&profile_json()).unwrap();
    let envelope =
        decode_source_envelope_json_v1(objective.body.source_envelope_json.as_bytes()).unwrap();
    let now = now_ms().unwrap();
    let context = ObjectiveAdmissionContextV1 {
        revision: Revision::new(objective.body.objective_revision).unwrap(),
        now_unix_micros: now * 1_000,
        selected_profile_digest: profile.digest().unwrap(),
        source_authentication: ObjectiveSourceAuthenticationV1::AuthorizedAdapter {
            source_identity: id(&objective.issuer_id),
            source_digest: envelope.structured_intent.provenance.source_digest,
        },
    };
    let run_id = id(&objective.body.run_id);
    let second_id = id("run.capture.2");
    let generation = Generation::new(fixture.state.current_generation().unwrap()).unwrap();
    let (runner, evaluation_trust, canonical, inputs) = terminal_fixture(
        profile.clone(),
        envelope.clone(),
        context.clone(),
        run_id.clone(),
        generation,
        identity.home_root.join("terminal-authority.json"),
    );
    let (_, second_trust, next, mut next_inputs) = terminal_fixture(
        profile,
        envelope,
        context,
        second_id.clone(),
        generation,
        identity.home_root.join("terminal-second-authority.json"),
    );
    assert_eq!(next.snapshot.digest(), canonical.snapshot.digest());
    assert_eq!(
        second_trust.verifier().trust_digest(),
        evaluation_trust.verifier().trust_digest()
    );
    // Different neural input, same legal domain and frozen run snapshot.
    next_inputs.neural_tick.drive_q24.swap(0, 1);
    next_inputs.neural_tick.input_digest = digest("second-input");
    let (_, tick) =
        codex_hepta_neuron::sparse_tick(&next_inputs.neural_config, &next_inputs.neural_tick, None)
            .unwrap();
    next_inputs.intuition_request.state_digest = tick.checkpoint_after;
    next_inputs.intuition_request.sequence = 2;
    assert_ne!(
        next_inputs.intuition_request.state_digest,
        inputs.intuition_request.state_digest
    );
    objective.body.authority_epoch = canonical.snapshot.authority_epoch();
    objective.body.runtime_body_digest = inputs.neural_tick.body_digest.to_string();
    objective.body.prompt_registry_digest =
        inputs.prompt_request.registry_snapshot_digest.to_string();
    sign_request(&fixture, &mut objective);
    let (writer, signing) = support::learning_for_objective(
        &identity.home_root.join("terminal-learning"),
        support::WitnessMode::Writable,
        now,
        64,
        60_000,
        Some((
            canonical.snapshot.objective_digest(),
            canonical.snapshot.authority_epoch(),
        )),
    )
    .unwrap();
    let learning = Arc::new(IntuitionPolicyLearningSink::new(writer));
    let (pins, mut product) = product_evidence(&inputs.intuition_request, &signing);
    let policy = Arc::new(
        AgentdIntuitionPolicyHostV1::new_product(
            identity.agent_id.clone(),
            identity.spawn_generation,
            Arc::clone(&signing.verifier),
            pins,
            Arc::clone(&learning),
        )
        .unwrap(),
    );
    let prepared = policy
        .prepare_v3(
            &identity.agent_id,
            identity.spawn_generation,
            inputs.intuition_request.clone(),
            product.profile.clone(),
            product.scoring.clone(),
            product.assignment.clone(),
            product.qualification(),
            run_id.clone(),
            canonical.snapshot.digest(),
            now_ms().unwrap(),
        )
        .unwrap();
    product.decision_evidence = Some(
        signing
            .sign(
                LearningEvidenceRoleV1::Generator,
                &prepared.decision_signing_payload().unwrap().unwrap(),
            )
            .unwrap(),
    );
    let invocation = AgentdIntelligenceInvocationV1 {
        request: canonical,
        inputs,
        intuition_product: Some(product),
    };
    let mut alternate = objective.clone();
    alternate.body.run_id = second_id.to_string();
    alternate.sequence = 2;
    alternate.message_id = "objective:2".into();
    sign_request(&fixture, &mut alternate);
    let (_, mut product) = product_evidence(&next_inputs.intuition_request, &signing);
    let second_prepared = policy
        .prepare_v3(
            &identity.agent_id,
            identity.spawn_generation,
            next_inputs.intuition_request.clone(),
            product.profile.clone(),
            product.scoring.clone(),
            product.assignment.clone(),
            product.qualification(),
            second_id,
            next.snapshot.digest(),
            now_ms().unwrap(),
        )
        .unwrap();
    product.decision_evidence = Some(
        signing
            .sign(
                LearningEvidenceRoleV1::Generator,
                &second_prepared.decision_signing_payload().unwrap().unwrap(),
            )
            .unwrap(),
    );
    let mut alternate_invocation = AgentdIntelligenceInvocationV1 {
        request: next,
        inputs: next_inputs,
        intuition_product: Some(product),
    };
    let fleet = HeptaFleetRoot::parse(identity.fleet_root.clone()).unwrap();
    let source_id = AgentId::parse("00000000-0000-4000-8000-000000000031").unwrap();
    let source = Arc::new(
        CognitiveStore::open(&fleet.layout().agent(&source_id))
            .await
            .unwrap(),
    );
    let replay = AgentdSharedReplayHostV1::new(
        Arc::clone(&source),
        FederationConsumerAccess::new(
            identity.agent_id.clone(),
            codex_hepta_memory::workspace_binding_digest(&identity.workspace),
        ),
        "native.terminal".into(),
        identity.agent_id.clone(),
    )
    .unwrap();
    let (mut config, host) = config
        .with_authbus_trust_file(fixture.trust_file.clone())
        .with_authbus_checkpoint_file(fixture.checkpoint_file.clone())
        .with_objective_profile_file(identity.home_root.join("objective-capture-profile.json"))
        .with_terminal_product_v4(AgentdTerminalOwnersV4 {
            runner,
            evaluation_trust,
            policy: Arc::clone(&policy),
            learning,
            replay,
            artifacts: support::artifact_owner(&identity.home_root.join("terminal-artifacts"), now),
            capacity: 1,
        })
        .unwrap();
    let provider = config.intelligence_invocation_provider().unwrap();
    assert!(
        fixture
            .state
            .intelligence_invocation
            .set(Arc::clone(&provider))
            .is_ok()
    );
    assert!(
        fixture
            .state
            .intelligence_product
            .set(config.intelligence_product_runner().unwrap())
            .is_ok()
    );
    assert!(
        fixture
            .state
            .intuition_policy
            .set(config.intuition_policy_host().unwrap())
            .is_ok()
    );
    assert!(fixture.state.canonical_intelligence_enabled());
    let capture = Arc::new(
        AgentdObjectiveInputOwnerV1::new(
            identity.agent_id.clone(),
            identity.spawn_generation,
            ObjectiveInputCapacityV1 {
                maximum_records: 2,
                maximum_objective_bytes: 1_048_576,
            },
        )
        .unwrap(),
    );
    let (client, cancellation, server) = attach(&fixture, Arc::clone(&capture)).await;
    let owner = config.take_shared_terminal_runtime().unwrap();
    assert!(config.take_shared_terminal_runtime().is_none());
    let queue = tokio::spawn(owner.run(Arc::clone(&fixture.state), cancellation.clone()));
    // Each tick is valid in isolation. Swapping only the tick must fail before
    // consuming the sole staging slot, even with the original signed Decision.
    let mut crossed = invocation.clone();
    crossed.inputs.neural_tick = alternate_invocation.inputs.neural_tick.clone();
    assert!(matches!(
        host.stage(&objective, crossed.clone()),
        Err(crate::AgentdError::Invalid(reason)) if reason == "terminal policy checkpoint"
    ));
    let mut malformed = invocation.clone();
    malformed.inputs.neural_tick.drive_q24.clear();
    assert!(matches!(
        host.stage(&objective, malformed),
        Err(crate::AgentdError::Invalid(reason)) if reason == "terminal neural tick"
    ));
    let mut invalid = invocation.clone();
    invalid
        .intuition_product
        .as_mut()
        .unwrap()
        .decision_evidence
        .as_mut()
        .unwrap()
        .signature[0] ^= 1;
    assert!(host.stage(&objective, invalid).is_err());
    let mut expired = objective.clone();
    expired.expires_at_ms = now_ms().unwrap().saturating_sub(1);
    sign_request(&fixture, &mut expired);
    assert!(host.stage(&expired, invocation.clone()).is_err());
    // Signed publication alone never admits an unstaged canonical invocation.
    assert!(client.objective_start(objective.clone()).await.is_err());
    assert!(matches!(
        host.stage(&objective, invocation.clone()).unwrap(),
        Stage::Staged(Some(_))
    ));
    assert!(host.withdraw(&run_id).unwrap());
    assert!(!host.withdraw(&run_id).unwrap());
    let Stage::Staged(Some(intent)) = host.stage(&objective, invocation.clone()).unwrap() else {
        panic!("original selected Decision");
    };
    assert!(
        matches!(host.stage(&alternate, alternate_invocation.clone()),
        Err(crate::AgentdError::Invalid(reason)) if reason == "terminal staging full")
    );
    let captured = capture.get(&run_id).unwrap().unwrap();
    let mut shifted = captured.record().clone();
    shifted.authentication.sequence += 1;
    assert!(provider.build(identity, &shifted).is_err());
    let mut shifted = captured.record().clone();
    shifted.snapshot.model_tuple_digest = digest("other-tuple");
    assert!(provider.build(identity, &shifted).is_err());
    let mut wrong = identity.clone();
    wrong.workspace = identity.home_root.clone();
    assert!(provider.build(&wrong, captured.record()).is_err());

    let projection = &intent.decision;
    assert_eq!(prepared.production_decision(), Some(projection));
    assert!(host.stage(&objective, invocation.clone()).is_err());
    let mut changed = objective.clone();
    changed.body.model_tuple_digest = digest("unsigned-model").to_string();
    assert!(host.stage(&changed, invocation.clone()).is_err());
    assert!(client.objective_start(changed).await.is_err());
    let Reply::Snapshot(empty) = host.queue().call(Request::Snapshot).await.unwrap() else {
        panic!("snapshot");
    };
    assert!(empty.records().is_empty());
    let outcome = client
        .objective_start(objective.clone())
        .await
        .expect("signed production path");
    let ObjectiveStartOutcome::Admitted { receipt } = outcome else {
        panic!("expected admitted run")
    };
    assert_eq!(receipt.disposition, "canonical_ready");
    let Reply::Snapshot(snapshot) = host.queue().call(Request::Snapshot).await.unwrap() else {
        panic!("snapshot");
    };
    assert_eq!(snapshot.records().len(), 1);
    let LedgerEvent::AuthenticatedDecisionV2(decision) = &snapshot.records()[0].event else {
        panic!("authenticated Decision")
    };
    assert_eq!(decision.episode_id, run_id);
    assert_eq!(decision.record_id, projection.record_id);
    assert_eq!(decision.run_snapshot_digest, projection.run_snapshot_digest);
    assert_eq!(
        decision.candidate_ids,
        vec![id("abstain"), id("action.read")]
    );
    assert_eq!(
        projection.candidate_ids,
        vec![id("action.read"), id("abstain")]
    );
    assert_eq!(decision.selected_candidate_id, id("action.read"));
    assert!(!host.withdraw(&run_id).unwrap());
    assert!(provider.build(identity, captured.record()).is_err());
    let (access, grant) = observation::grant(identity, &source).await;
    let predecessor =
        observation::observe(identity, &client, host.queue(), &grant, &signing, &intent).await;
    assert!(matches!(
        host.stage(&objective, crossed),
        Err(crate::AgentdError::Invalid(reason)) if reason == "terminal policy checkpoint"
    ));
    let Stage::Historical(history) = host.stage(&objective, invocation.clone()).unwrap() else {
        panic!("closed run must resolve to historical Decision");
    };
    assert_eq!(
        history.append.event_digest,
        snapshot.records()[0].event_digest
    );
    assert_eq!(
        history.state,
        codex_hepta_learning_ledger::HistoricalAppendStateV1::WitnessAcknowledged
    );
    let mut conflict = invocation.clone();
    conflict
        .intuition_product
        .as_mut()
        .unwrap()
        .expected_ledger_head = predecessor;
    assert!(host.stage(&objective, conflict).is_err());
    let mut drift = objective.clone();
    drift.body.model_tuple_digest = digest("other-tuple").to_string();
    sign_request(&fixture, &mut drift);
    assert!(host.stage(&drift, invocation.clone()).is_err());
    assert!(client.objective_start(objective.clone()).await.is_err());
    assert!(
        client
            .run_status(run_id.to_string())
            .await
            .unwrap()
            .is_none()
    );
    alternate_invocation
        .intuition_product
        .as_mut()
        .unwrap()
        .expected_ledger_head = predecessor;
    let Stage::Staged(Some(second)) = host.stage(&alternate, alternate_invocation).unwrap() else {
        panic!("second selected Decision");
    };
    assert!(matches!(client.objective_start(alternate).await.unwrap(),
        ObjectiveStartOutcome::Admitted {receipt} if receipt.disposition == "canonical_ready"));
    observation::observe(identity, &client, host.queue(), &grant, &signing, &second).await;
    observation::fit(host.queue(), &grant, &signing, &intent, &second).await;
    source
        .revoke_shared_experience(&access, &grant)
        .await
        .unwrap();
    cancellation.cancel();
    queue.await.unwrap().unwrap();
    server.await.unwrap().unwrap();
    assert!(matches!(host.stage(&objective, invocation),
        Err(crate::AgentdError::Invalid(reason)) if reason == "terminal owner closed"));
}
