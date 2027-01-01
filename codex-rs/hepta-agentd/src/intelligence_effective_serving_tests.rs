//! Actual serving-entry branch controls with the existing durable writer and
//! three registered synthetic signer roles. These are not live-user qualification.
use super::*;
use crate::AgentdIntuitionPolicyHostV1;
use crate::AgentdIntuitionPolicyPinsV2;
use crate::AgentdIntuitionProductInvocationV1;
use crate::AgentdState;
use crate::intuition_policy::shared_terminal_runtime_tests::support::Fixture as OwnerFixture;
use crate::intuition_policy::shared_terminal_runtime_tests::support::WitnessMode;
use crate::intuition_policy_serving::ServingProfile;
use crate::intuition_policy_serving::authenticate_canonical_intuition;
use codex_hepta_intuition::canonical_completeness_evidence_payload_v1;
use codex_hepta_intuition::canonical_policy_profile_digest_v1;
use codex_hepta_intuition::canonical_profile_qualification_payload_v1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use std::sync::Arc;

#[tokio::test]
async fn serving_requires_the_consumed_request_before_any_durable_append() {
    let owner = OwnerFixture::new(WitnessMode::Writable).await;
    // Reopen only after the actual original Prompt owner has released its locks.
    assert_eq!(Arc::strong_count(&owner.state), 1);
    drop(owner.state);
    let mut request = fixture().inputs.intuition_request;
    request.objective_digest = owner.signing.verifier.objective_digest();
    let (profile, scoring, assignment) = commitments(&request);
    let completeness_evidence = owner.signing.sign(
        LearningEvidenceRoleV1::Generator,
        &canonical_completeness_evidence_payload_v1(&request).expect("original completeness"),
    );
    let profile_qualification_evidence = owner.signing.sign(
        LearningEvidenceRoleV1::Evaluator,
        &canonical_profile_qualification_payload_v1(&profile).expect("original profile"),
    );
    let runtime_evidence = owner.signing.sign(
        LearningEvidenceRoleV1::Observer,
        &canonical_runtime_commitment_payload_v2(&request, &profile, &scoring, &assignment)
            .expect("original V2 runtime bytes"),
    );
    let host = Arc::new(
        AgentdIntuitionPolicyHostV1::new_product(
            owner.identity.agent_id.clone(),
            owner.identity.spawn_generation,
            Arc::clone(&owner.signing.verifier),
            AgentdIntuitionPolicyPinsV2 {
                policy_profile_digest: canonical_policy_profile_digest_v1(&profile)
                    .expect("profile pin"),
                policy_digest: profile.policy_digest,
                policy_generation: PolicyGeneration::new(profile.generation).expect("generation"),
                objective_class_digest: profile.objective_class_digest,
                model_artifact_digest: profile.scorer.model_digest,
                scorer_contract_digest: profile.scorer.scorer_contract_digest,
                calibration_artifact_digest: profile.calibration_artifact_digest,
                ood_artifact_digest: profile.ood_artifact_digest,
                risk_rule_digest: crate::intuition_risk_rule_digest_v1(profile.risk_rule),
                rng_owner_digest: None,
            },
            Arc::clone(&owner.learning),
        )
        .expect("same activated trust and actual durable writer"),
    );
    let state = AgentdState::new_with_intuition_profile(
        owner.identity.clone(),
        owner.registry.clone(),
        /*event_capacity*/ 16,
        ServingProfile::Production,
    )
    .expect("production state");
    state
        .intuition_policy
        .set(Arc::clone(&host))
        .map_err(|_| "duplicate host")
        .expect("attach actual product host");
    state
        .require_intuition_host_configuration()
        .expect("real configured host");
    let episode = id("effective-serving:episode");
    let snapshot = digest("effective-serving:snapshot");
    let now = owner.signing.now;
    // Establish that the complete material passes the original host, pin,
    // independent-role and signature checks. Preparation does not append.
    let prepared = host
        .prepare_v3(
            &owner.identity.agent_id,
            owner.identity.spawn_generation,
            request,
            profile.clone(),
            scoring.clone(),
            assignment.clone(),
            codex_hepta_intelligence::IntuitionQualificationEvidenceV2 {
                completeness: &completeness_evidence,
                profile_qualification: &profile_qualification_evidence,
                runtime: &runtime_evidence,
            },
            episode.clone(),
            snapshot,
            now,
        )
        .expect("original qualified preparation");
    let decision_evidence = prepared
        .decision_signing_payload()
        .expect("original Decision bytes")
        .map(|bytes| {
            owner
                .signing
                .sign(LearningEvidenceRoleV1::Generator, &bytes)
        });
    let product = AgentdIntuitionProductInvocationV1 {
        profile,
        scoring,
        assignment,
        completeness_evidence,
        profile_qualification_evidence,
        runtime_evidence,
        expected_ledger_head: Digest32::ZERO,
        decision_evidence,
    };
    let before = owner
        .learning
        .with_writer(|writer| writer.snapshot())
        .expect("writer")
        .expect("snapshot");
    assert!(before.records().is_empty());
    let error = authenticate_canonical_intuition(
        &state,
        Some(product),
        /*request*/ None,
        episode,
        snapshot,
        &AgentdIntelligenceProductOutcomeV1::SlowPath,
        now,
    )
    .expect_err("missing consumed request must reject");
    assert!(matches!(
        error, crate::AgentdError::Protocol(ref code)
            if code == "agentd.intuition.service.scoring_stage_not_observed"
    ));
    let after = owner
        .learning
        .with_writer(|writer| writer.snapshot())
        .expect("same writer")
        .expect("snapshot");
    assert_eq!(after.records(), before.records());
}

#[tokio::test]
async fn serving_no_host_no_material_compatibility_is_explicit_and_production_remains_closed() {
    let owner = OwnerFixture::new(WitnessMode::Writable).await;
    // Reopen only after the actual original Prompt owner has released its locks.
    assert_eq!(Arc::strong_count(&owner.state), 1);
    drop(owner.state);
    for profile in [
        ServingProfile::Development,
        ServingProfile::Test,
        ServingProfile::Production,
    ] {
        let state = AgentdState::new_with_intuition_profile(
            owner.identity.clone(),
            owner.registry.clone(),
            /*event_capacity*/ 16,
            profile,
        )
        .expect("explicit state profile");
        let result = authenticate_canonical_intuition(
            &state,
            /*product*/ None,
            /*request*/ None,
            id("effective-serving:no-host"),
            digest("effective-serving:unexecuted"),
            &AgentdIntelligenceProductOutcomeV1::SlowPath,
            owner.signing.now,
        );
        match profile {
            ServingProfile::Development | ServingProfile::Test => {
                assert!(matches!(result, Ok(None)));
            }
            ServingProfile::Production => {
                assert!(matches!(
                    result, Err(crate::AgentdError::Invalid(ref code))
                        if code == "agentd.intuition.service.production_product_host_required"
                ));
            }
        }
    }
}
