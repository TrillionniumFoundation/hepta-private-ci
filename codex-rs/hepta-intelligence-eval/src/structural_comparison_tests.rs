use super::*;
use codex_hepta_learning_ledger::AuthenticatedPrincipalV1;
use codex_hepta_learning_ledger::LearningEvidenceTrustV1;
use codex_hepta_learning_ledger::TrustedLearningSignerV1;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;

fn d(value: &[u8]) -> Digest32 {
    Digest32::of_bytes(value)
}

fn i(value: &str) -> StableId {
    StableId::new(value).unwrap()
}

fn plan() -> FrozenStructuralComparisonV1 {
    FrozenStructuralComparisonV1 {
        candidate_id: i("candidate:split"),
        predecessor_id: i("predecessor:current"),
        no_change_id: i("candidate:no-change"),
        mutation: StructuralMutationKindV1::Split,
        topology_admission_digest: d(b"admission"),
        objective_digest: d(b"objective"),
        rollback_plan_digest: d(b"rollback"),
        generation: 1,
        frozen_plan_digest: d(b"plan"),
        dataset_digest: d(b"dataset"),
        metric_policy_digest: d(b"policy"),
        frozen_at_unix_ms: 1,
        future_start_unix_ms: 2,
        future_end_unix_ms: 3,
        maximum_compute_increase_ppm: 0,
        maximum_latency_increase_ppm: 0,
        maximum_rss_increase_ppm: 0,
        maximum_negative_transfer_ppm: 0,
        maximum_retention_loss_ppm: 0,
        minimum_ablation_delta_q24: 1,
    }
}

fn result() -> StructuralComparisonObservationV1 {
    StructuralComparisonObservationV1 {
        candidate_utility_q24: 11,
        predecessor_utility_q24: 10,
        no_change_utility_q24: 10,
        ablated_utility_q24: 9,
        candidate_compute_units: 100,
        matched_baseline_compute_units: 100,
        candidate_latency_p95_us: 100,
        baseline_latency_p95_us: 100,
        candidate_rss_peak_bytes: 1_000,
        baseline_rss_peak_bytes: 1_000,
        candidate_throughput_q24: 20,
        baseline_throughput_q24: 20,
        negative_transfer_ppm: 0,
        retention_loss_ppm: 0,
        recovery_observation_digest: d(b"recovery"),
        rollback_observation_digest: d(b"rollback"),
        holdout_observation_digest: d(b"holdout"),
        rollback_verified: true,
        recovery_verified: true,
    }
}

#[test]
fn matched_compute_and_ablation_are_strict() {
    let plan = plan();
    let observed = result();
    assert!(passes(&plan, &observed));
    let mut changed = observed.clone();
    changed.candidate_compute_units += 1;
    assert!(!passes(&plan, &changed));
    let mut changed = observed.clone();
    changed.ablated_utility_q24 = observed.candidate_utility_q24;
    assert!(!passes(&plan, &changed));
    let mut changed = observed.clone();
    changed.retention_loss_ppm = 1;
    assert!(!passes(&plan, &changed));
    let mut changed = observed.clone();
    changed.recovery_verified = false;
    assert!(!passes(&plan, &changed));
}

#[test]
fn frozen_plan_future_window_and_observations_are_signed() {
    let plan = plan();
    let observed = result();
    let exact = structural_comparison_signing_payload_v1(&plan, &observed).unwrap();
    let mut changed = observed.clone();
    changed.candidate_utility_q24 += 1;
    assert_ne!(
        structural_comparison_signing_payload_v1(&plan, &changed).unwrap(),
        exact
    );
    let mut invalid = plan.clone();
    invalid.future_start_unix_ms = invalid.frozen_at_unix_ms;
    assert_eq!(
        structural_comparison_signing_payload_v1(&invalid, &observed),
        Err(StructuralComparisonErrorV1::InvalidDesign)
    );
}

#[test]
fn independent_signatures_bind_the_same_structural_design_and_later_observation() {
    let mut plan = plan();
    plan.frozen_at_unix_ms = 20_000;
    plan.future_start_unix_ms = 21_000;
    plan.future_end_unix_ms = 30_000;
    let observed = result();
    let scope = d(b"structural-scope");
    let generator_key = SigningKey::from_bytes(&[33; 32]);
    let evaluator_key = SigningKey::from_bytes(&[49; 32]);
    let signer = |name: &str, role, key: &SigningKey| {
        let verifying_key = key.verifying_key().to_bytes();
        TrustedLearningSignerV1 {
            principal: AuthenticatedPrincipalV1 {
                principal_id: i(name),
                credential_chain_digest: d(name.as_bytes()),
                signing_key_digest: d(&verifying_key),
                scope_digest: scope,
                authority_epoch: 1,
                authenticated_at: 10,
                expires_at: 90,
            },
            controller_id: i(name),
            verifying_key,
            roles: vec![role],
            revoked_at: None,
        }
    };
    let generator = signer(
        "generator",
        LearningEvidenceRoleV1::Generator,
        &generator_key,
    );
    let evaluator = signer(
        "evaluator",
        LearningEvidenceRoleV1::Evaluator,
        &evaluator_key,
    );
    let verifier = LearningEvidenceVerifierV1::new(LearningEvidenceTrustV1 {
        scope_digest: scope,
        objective_digest: plan.objective_digest,
        authority_epoch: 1,
        signers: vec![generator.clone(), evaluator.clone()],
    })
    .unwrap();
    let sign = |signer: &TrustedLearningSignerV1, key: &SigningKey, issued_at, payload: &[u8]| {
        let mut evidence = SignedLearningEvidenceV1 {
            evidence_id: i(signer.principal.principal_id.as_str()),
            principal_id: signer.principal.principal_id.clone(),
            role: signer.roles[0],
            trust_digest: verifier.trust_digest(),
            scope_digest: scope,
            objective_digest: verifier.objective_digest(),
            authority_epoch: 1,
            issued_at,
            expires_at: 80,
            payload_digest: d(payload),
            signature: [0; 64],
        };
        evidence.signature = key.sign(&evidence.signing_bytes()).to_bytes();
        evidence
    };
    let plan_bytes = structural_comparison_plan_signing_payload_v1(&plan).unwrap();
    let observed_bytes = structural_comparison_signing_payload_v1(&plan, &observed).unwrap();
    let mut evidence = SignedStructuralComparisonV1 {
        generator_plan: sign(
            &generator,
            &generator_key,
            /*issued_at*/ 20,
            &plan_bytes,
        ),
        evaluator_observation: sign(
            &evaluator,
            &evaluator_key,
            /*issued_at*/ 30,
            &observed_bytes,
        ),
    };
    let screened = assess_signed_structural_comparison_v1(
        &plan, &observed, &evidence, &verifier, /*now*/ 35,
    )
    .unwrap();
    assert_eq!(
        screened.disposition,
        StructuralComparisonDispositionV1::EligibleForIndependentStatisticalReview
    );

    evidence.evaluator_observation = sign(
        &evaluator,
        &evaluator_key,
        /*issued_at*/ 29,
        &observed_bytes,
    );
    assert_eq!(
        assess_signed_structural_comparison_v1(
            &plan, &observed, &evidence, &verifier, /*now*/ 35
        ),
        Err(StructuralComparisonErrorV1::InvalidObservation)
    );

    plan.generation += 1;
    let changed_observation = structural_comparison_signing_payload_v1(&plan, &observed).unwrap();
    evidence.evaluator_observation = sign(
        &evaluator,
        &evaluator_key,
        /*issued_at*/ 30,
        &changed_observation,
    );
    assert!(matches!(
        assess_signed_structural_comparison_v1(
            &plan, &observed, &evidence, &verifier, /*now*/ 35
        ),
        Err(StructuralComparisonErrorV1::Authentication(_))
    ));
}
