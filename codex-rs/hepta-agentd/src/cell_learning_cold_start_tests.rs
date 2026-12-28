//! Functional cold selection/activation in a retained isolated development realm.
//! A fresh OS-keyed publisher and selector own their respective signatures.

use super::artifacts::Publisher;
use super::artifacts::Selector;
use super::*;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use pretty_assertions::assert_eq;

pub(super) struct Cold {
    pub policy: CellHeadColdStartPolicyV1,
    pub owner: LearningArtifactOwnerService,
    pub qualification: Vec<u8>,
    pub measured_ece_ppm: u32,
    pub measured_false_acceptance_ppm: u32,
}

#[allow(clippy::too_many_arguments)]
pub(super) async fn prepare(
    root: &Path,
    identity: &AgentdIdentity,
    memory: &HostCurrentCutMemoryV1,
    consumer: &FederationConsumerAccess,
    budget: SharedReplayConsumerBudgetV1,
    route: &mut CellLearningCandidateRouteV1,
    parent: &CellHeadArtifactV1,
    binding: &CellActionHeadBindingV1,
    request: &CalibratedDecisionRequestV1,
    encoder: &CalibratedCellActivationProfileV1,
    calibration: &AgentdObservedInvocationInputV1,
    admin: &AuthorityLeaseRegistry,
    clock: &dyn AuthorityClock,
) -> PipelineResult<Cold> {
    let now = clock.now_unix_ms()? / 1000;
    let publisher = Publisher::new(root, parent, binding, request.objective_class_digest, now)?;
    let mut owner = LearningArtifactOwnerService::open(publisher.config.clone())?;
    owner.publish(publisher.request(
        &owner,
        "dev-publish-parent",
        publisher.parent.manifest.clone(),
        parent.to_bytes()?,
        now,
    )?)?;
    let candidate = route
        .with_source(memory, consumer, budget, |source| {
            CompletedCellHeadPublicationV1::read_completed(source, publisher.pins())
        })
        .await?;
    candidate.source_postcheck?;
    let candidate = candidate.outcome??;
    let candidate_binding = candidate.binding().clone();
    // Measure this finite development profile on a separate task created only
    // after training. The frozen reference for this simple objective is Read.
    // These one-row empirical quantities make no population/generalization claim.
    let calibration_request =
        descriptive_calibrated_request_from_bytes_v1(calibration.request_bytes())?;
    let activation = encoder.encode(&calibration_request)?;
    let measured = route
        .with_source(memory, consumer, budget, |source| -> PipelineResult<_> {
            let mut head = FrozenCellActionHeadV1::from_activation_identity_bytes(
                candidate.payload(),
                candidate_binding.spec.clone(),
            )?;
            let input = CellActionHeadRequestV1 {
                request_id: calibration_request.decision_id.clone(),
                binding_digest: candidate_binding.binding_digest,
                source_cell_id: candidate_binding.head_cell_id.clone(),
                source_evidence_digest: calibration.anchor().checkpoint_digest,
                source_profile_digest: activation.source_profile_digest(),
                input_digest: activation.input_digest(),
                input_q24: activation.values_q24().to_vec(),
            };
            let mut admission = file(root, "actual-calibration.admitted");
            admission.write_all(input.digest_for(&candidate_binding)?.as_array())?;
            admission.sync_all()?;
            source.replay.check_current()?;
            let attempt = head.execute(&input);
            source.replay.check_current()?;
            Ok(attempt)
        })
        .await?;
    measured.source_postcheck?;
    let measured = measured.outcome??;
    let output = measured.outcome?;
    let correct = !output.abstain
        && output.action_logits_q24[0] > output.action_logits_q24[1]
        && calibration_request.candidates[0].candidate_id == id("action.read");
    let measured_ece_ppm = if correct { 0 } else { 1_000_000 };
    let mut outside = calibration_request.clone();
    outside.candidates[0].utility = FixedQ32::from_raw(3_i64 << 32);
    let refused_outside = encoder.encode(&outside).is_err();
    let measured_false_acceptance_ppm = if refused_outside { 0 } else { 1_000_000 };
    if measured_ece_ppm > request.maximum_ece_ppm
        || measured_false_acceptance_ppm > request.maximum_ood_false_acceptance_ppm
    {
        return Err("actual finite development qualification failed".into());
    }
    let qualification = serde_json::to_vec(&serde_json::json!({
        "scope":"one-fresh-task-functional-qualification-no-population-claim",
        "model":candidate_binding.spec.artifact_digest.to_string(), "original_request":calibration.request_bytes(),
        "reference_action":"action.read", "actual_logits_q24":output.action_logits_q24.as_ref(),
        "unit_confidence_empirical_error_ppm":measured_ece_ppm,
        "out_of_range_probe":crate::descriptive_calibrated_request_bytes_v1(&outside)?,
        "actual_probe_refused":refused_outside, "false_acceptance_ppm":measured_false_acceptance_ppm,
        "head_cost":format!("{:?}",measured.cost)
    }))?;
    let qualification_digest = Digest32::of_bytes(&qualification);
    let mut report = file(root, "actual-finite-qualification.json");
    report.write_all(&qualification)?;
    report.sync_all()?;
    let publish_request = publisher.request(
        &owner,
        "dev-publish-original-fit",
        candidate.manifest(now, now + 240),
        candidate.payload().to_vec(),
        now,
    )?;
    let published = route
        .with_source(memory, consumer, budget, |source| {
            candidate.publish(source, &mut owner, publish_request.clone(), clock)
        })
        .await?;
    published.source_postcheck?;
    let acknowledgement = published.outcome??;
    let original_ack = acknowledgement.receipt().clone();
    drop(acknowledgement);
    let selector = Selector::new(&publisher, now)?;
    let selection = selector.select(&publisher, &owner, now)?;
    let verified = selector
        .verifier
        .verify(&selection, &owner.current_registry_view(now)?, now)?;

    // Normal signed profile qualification remains required before the host may
    // commit; the profile now binds the exact observations just measured above.
    let profile = CanonicalPolicyProfileV1 {
        profile_id: id("dev-cold-fitted-policy"),
        policy_digest: digest("dev-cold-fitted-policy-v2"),
        objective_class_digest: request.objective_class_digest,
        generation: candidate_binding.head_generation.get(),
        valid_from_sequence: 1,
        expires_after_sequence: 10,
        minimum_confidence: request.minimum_confidence,
        maximum_ece_ppm: request.maximum_ece_ppm,
        maximum_ood_false_acceptance_ppm: request.maximum_ood_false_acceptance_ppm,
        maximum_in_domain_score: request.ood.maximum_in_domain_score,
        risk_rule: CanonicalRiskRuleV1::ElevatedAndHighSlowPath,
        scorer: LearnedScorerContractV1 {
            model_digest: candidate_binding.spec.artifact_digest,
            feature_schema_digest: candidate_binding.spec.source_profile_digest,
            output_schema_digest: digest("ordered-affinity-utilities-q32"),
            score_semantics_digest: digest("action-imitation-with-external-calibration"),
            scorer_contract_digest: Digest32::of_bytes(
                CELL_HEAD_COLD_SCORER_CONTRACT_V1.as_bytes(),
            ),
        },
        calibration_dataset_digest: Digest32::of_bytes(calibration.request_bytes()),
        ood_dataset_digest: Digest32::of_bytes(&crate::descriptive_calibrated_request_bytes_v1(
            &outside,
        )?),
        calibration_artifact_digest: qualification_digest,
        ood_artifact_digest: qualification_digest,
    };
    let activation = cell_head_cold_start_binding_v1(
        identity,
        &candidate_binding,
        &profile,
        verified.selection_digest(),
    )?;
    let now_ms = clock.now_unix_ms()?;
    admin.put_lease(
        AuthorityLease {
            schema_version: 1,
            lease_id: "dev-next-start-model-use".into(),
            authority_epoch: 1,
            revision: 1,
            binding: activation,
            issued_at_unix_ms: now_ms,
            expires_at_unix_ms: now_ms + 60_000,
        },
        /*expected_revision*/ 0,
    )?;

    // Close/reopen the Artifact service and reload exact original completed
    // publication. No new fit or replacement acknowledgement is manufactured.
    drop(owner);
    let mut config = publisher.config.clone();
    config.now = clock.now_unix_ms()? / 1000;
    let mut owner = LearningArtifactOwnerService::open(config)?;
    let (snapshot, payload) = publisher.files(
        &owner,
        candidate_binding.spec.artifact_digest,
        clock.now_unix_ms()? / 1000,
    )?;
    let loaded = route
        .with_source(memory, consumer, budget, |source| -> PipelineResult<_> {
            let candidate =
                CompletedCellHeadPublicationV1::read_completed(source, publisher.pins())?;
            let published = candidate.publish(source, &mut owner, publish_request, clock)?;
            assert_eq!(published.receipt(), &original_ack);
            CellHeadColdStartPolicyV1::load(
                identity.clone(),
                published,
                source,
                &owner,
                snapshot,
                payload,
                clock,
                selection,
                Arc::clone(&selector.verifier),
                profile,
                CellHeadColdStartAuthorityV1 {
                    verifier: admin.verifier(),
                    lease_id: id("dev-next-start-model-use"),
                    revision: 1,
                },
            )
        })
        .await?;
    loaded.source_postcheck?;
    let policy = loaded.outcome??;
    assert_eq!(policy.binding(), &candidate_binding);
    Ok(Cold {
        policy,
        owner,
        qualification,
        measured_ece_ppm,
        measured_false_acceptance_ppm,
    })
}

pub(super) fn request_for(
    cold: &Cold,
    original: &CalibratedDecisionRequestV1,
) -> CalibratedDecisionRequestV1 {
    let profile = cold.policy.profile();
    let mut request = original.clone();
    request.policy_digest = profile.policy_digest;
    request.policy_generation = profile.generation;
    request.calibration.artifact_digest = profile.calibration_artifact_digest;
    request.calibration.policy_digest = profile.policy_digest;
    request.calibration.generation = profile.generation;
    request.calibration.measured_ece_ppm = cold.measured_ece_ppm;
    request.ood.artifact_digest = profile.ood_artifact_digest;
    request.ood.policy_digest = profile.policy_digest;
    request.ood.generation = profile.generation;
    request.ood.measured_false_acceptance_ppm = cold.measured_false_acceptance_ppm;
    request
}
