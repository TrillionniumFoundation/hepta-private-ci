use super::*;
use crate::revalidate_product_qualification_v1;

use std::sync::Arc;
use std::sync::Mutex;

use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LearningEvidenceTrustV1;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_learning_ledger::TrustedLearningSignerV1;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::ProbabilityQ32;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;

use crate::ClusterConfidencePlan;
use crate::CrossFoldPartitionV1;
use crate::EvaluationDirectionV1;
use crate::HoldoutWriterFenceV1;
use crate::IndependentEvaluationDispositionV1 as Disposition;
use crate::MetricContractV1;
use crate::OpeAction;
use crate::OpePlan;
use crate::TemporalFoldPlan;

#[path = "product_publication_runner_tests.rs"]
mod publication_tests;

fn id(value: &str) -> StableId {
    match StableId::new(value) {
        Ok(value) => value,
        Err(error) => panic!("invalid id {value}: {error}"),
    }
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

#[derive(Clone, Default)]
struct MemoryCas(Arc<Mutex<Option<crate::FinalHoldoutCasRecordV1>>>);

impl FinalHoldoutCasStoreV1 for MemoryCas {
    fn load(
        &mut self,
        binding: Digest32,
    ) -> Result<Option<crate::FinalHoldoutCasRecordV1>, crate::FinalHoldoutCasStoreError> {
        let state = match self.0.lock() {
            Ok(state) => state,
            Err(_) => return Err(crate::FinalHoldoutCasStoreError::Indeterminate),
        };
        if state
            .as_ref()
            .is_some_and(|record| record.binding != binding)
        {
            return Err(crate::FinalHoldoutCasStoreError::Conflict);
        }
        Ok(state.clone())
    }

    fn compare_and_swap(
        &mut self,
        binding: Digest32,
        expected: Option<Digest32>,
        next: &crate::FinalHoldoutCasRecordV1,
    ) -> Result<(), crate::FinalHoldoutCasStoreError> {
        let mut state = match self.0.lock() {
            Ok(state) => state,
            Err(_) => return Err(crate::FinalHoldoutCasStoreError::Indeterminate),
        };
        if next.binding != binding || state.as_ref().map(|record| record.state_digest) != expected {
            return Err(crate::FinalHoldoutCasStoreError::Conflict);
        }
        *state = Some(next.clone());
        Ok(())
    }
}

struct Provider {
    manifest: Digest32,
    inputs: Option<TemporalComparisonInputsV1>,
    release_count: usize,
}

impl FinalHoldoutProviderV1 for Provider {
    fn manifest_digest(&mut self) -> Result<Digest32, ProductProviderErrorV1> {
        Ok(self.manifest)
    }

    fn release_after_consumption(
        &mut self,
        receipt: &FinalHoldoutJournalReceiptV1,
    ) -> Result<TemporalComparisonInputsV1, ProductProviderErrorV1> {
        if receipt.sequence == 0 {
            return Err(ProductProviderErrorV1::Rejected);
        }
        self.release_count += 1;
        self.inputs.take().ok_or(ProductProviderErrorV1::Rejected)
    }
}

#[derive(Default)]
struct Sink {
    persisted: Vec<Digest32>,
}

impl ProductQualificationEvidenceSinkV1 for Sink {
    fn persist(
        &mut self,
        execution_digest: Digest32,
        decision: &SignedEvaluationDecisionV1,
    ) -> Result<Digest32, ProductEvidenceSinkErrorV1> {
        let mut bytes = b"test.product-evidence-sink".to_vec();
        bytes.extend_from_slice(execution_digest.as_array());
        bytes.extend_from_slice(decision.decision.evidence_digest.as_array());
        let digest = Digest32::of_bytes(&bytes);
        self.persisted.push(digest);
        Ok(digest)
    }
}

struct Fixture {
    cross_fold: CrossFoldPlanV1,
    roles: Vec<MetricRoleContractV2>,
    sources: Vec<ProductMetricSourceContractV1>,
    candidate_plan: TemporalEvaluationPlan,
    baseline_plan: TemporalEvaluationPlan,
    provider: Provider,
}

fn temporal_plan(name: &str, objective: Digest32) -> TemporalEvaluationPlan {
    let mut plan = TemporalEvaluationPlan {
        plan_digest: Digest32::ZERO,
        evaluation_id: id(name),
        objective_digest: objective,
        fold: TemporalFoldPlan {
            plan_digest: digest(&format!("{name}-fold-plan")),
            fold_id: id(&format!("{name}-fold")),
            training_watermark: 10,
            evaluation_start: 20,
            minimum_per_action: 2,
        },
        ope: OpePlan {
            plan_digest: digest(&format!("{name}-ope-plan")),
            outcome_watermark: 100,
            minimum_rows: 2,
            minimum_ess: FixedQ32::ONE,
            maximum_weight: FixedQ32::from_raw(4_i64 << 32),
        },
        confidence: ClusterConfidencePlan {
            plan_digest: digest(&format!("{name}-confidence-plan")),
            assumptions_digest: digest("independent-clusters"),
            family_alpha_ppm: 50_000,
            simultaneous_comparisons: 1,
            minimum_clusters: 2,
        },
    };
    plan.plan_digest = match plan.canonical_digest() {
        Ok(digest) => digest,
        Err(error) => panic!("canonical temporal plan: {error}"),
    };
    plan
}

fn fixture() -> Fixture {
    let objective = digest("objective");
    let manifest = digest("final-holdout");
    let candidate_plan = temporal_plan("candidate-evaluation", objective);
    let baseline_plan = temporal_plan("baseline-evaluation", objective);
    let mut cross_fold = CrossFoldPlanV1 {
        plan_id: id("product-plan"),
        claim_scope: EvaluationClaimScopeV1::Qualification,
        candidate_id: id("candidate"),
        baseline_id: id("baseline"),
        objective_digest: objective,
        dataset_digest: digest("dataset"),
        estimand_digest: digest("task-success-estimand"),
        metric_contracts: vec![MetricContractV1 {
            metric_id: id("task-success"),
            direction: EvaluationDirectionV1::Maximize,
            safety_floor: Some(FixedQ32::ZERO),
        }],
        family_alpha_ppm: 50_000,
        simultaneous_comparisons: 1,
        folds: vec![
            CrossFoldPartitionV1 {
                fold_id: id("fold-a"),
                training_principals: vec![id("train-principal-a")],
                training_episodes: vec![id("train-episode-a")],
                training_windows: vec![id("past-a")],
                holdout_principals: vec![id("holdout-principal-a")],
                holdout_episodes: vec![id("holdout-episode-a")],
                holdout_windows: vec![id("final-window")],
                model_digest: digest("model-a"),
                predictions_digest: digest("predictions-a"),
            },
            CrossFoldPartitionV1 {
                fold_id: id("fold-b"),
                training_principals: vec![id("train-principal-b")],
                training_episodes: vec![id("train-episode-b")],
                training_windows: vec![id("past-b")],
                holdout_principals: vec![id("holdout-principal-b")],
                holdout_episodes: vec![id("holdout-episode-b")],
                holdout_windows: vec![id("other-window")],
                model_digest: digest("model-b"),
                predictions_digest: digest("predictions-b"),
            },
        ],
        final_holdout_window_id: id("final-window"),
        final_holdout_digest: manifest,
    };
    let roles = vec![MetricRoleContractV2 {
        metric_id: id("task-success"),
        role: MetricRoleV2::PrimarySuperiority {
            minimum_improvement: FixedQ32::ZERO,
        },
    }];
    let sources = vec![ProductMetricSourceContractV1 {
        metric_id: id("task-success"),
        source: ProductMetricSourceV1::DoublyRobust,
    }];

    let mut training = Vec::new();
    for action in ["a", "b"] {
        for index in 0..2 {
            training.push(OutcomeTrainingSample {
                decision_id: id(&format!("train-{action}-{index}")),
                principal_lineage: id(&format!("train-principal-{action}-{index}")),
                episode_lineage: id(&format!("train-episode-{action}-{index}")),
                window_id: id(&format!("train-window-{action}-{index}")),
                action_id: id(action),
                outcome: if action == "a" {
                    FixedQ32::ONE
                } else {
                    FixedQ32::ZERO
                },
                observed_at: 5,
                evidence_digest: digest("training-evidence"),
            });
        }
    }

    let mut targets = Vec::new();
    let mut candidate_observations = Vec::new();
    let mut baseline_observations = Vec::new();
    let mut assignments = Vec::new();
    for index in 0..128 {
        let decision = id(&format!("decision-{index}"));
        targets.push(HeldOutTarget {
            decision_id: decision.clone(),
            principal_lineage: id(&format!("principal-{index}")),
            episode_lineage: id(&format!("episode-{index}")),
            window_id: id("final-window"),
            decision_at: 20,
            actions: vec![id("a"), id("b")],
        });
        let make = |candidate: bool| OpeRow {
            decision_id: decision.clone(),
            chosen_action: id("a"),
            complete_candidates: true,
            actions: vec![
                OpeAction {
                    action_id: id("a"),
                    behavior_probability: match ProbabilityQ32::from_raw(1 << 31) {
                        Ok(value) => value,
                        Err(error) => panic!("behavior probability: {error}"),
                    },
                    evaluation_probability: match ProbabilityQ32::from_raw(if candidate {
                        3 << 30
                    } else {
                        1 << 31
                    }) {
                        Ok(value) => value,
                        Err(error) => panic!("evaluation probability: {error}"),
                    },
                    predicted_outcome: FixedQ32::ZERO,
                },
                OpeAction {
                    action_id: id("b"),
                    behavior_probability: match ProbabilityQ32::from_raw(1 << 31) {
                        Ok(value) => value,
                        Err(error) => panic!("behavior probability: {error}"),
                    },
                    evaluation_probability: match ProbabilityQ32::from_raw(if candidate {
                        1 << 30
                    } else {
                        1 << 31
                    }) {
                        Ok(value) => value,
                        Err(error) => panic!("evaluation probability: {error}"),
                    },
                    predicted_outcome: FixedQ32::ZERO,
                },
            ],
            finalized_outcome: Some(FixedQ32::ONE),
            outcome_observed_at: 50,
            outcome_evidence: digest("heldout-outcome"),
            outcome_model_evidence: digest("ignored-model"),
        };
        candidate_observations.push(make(true));
        baseline_observations.push(make(false));
        assignments.push(ClusterAssignment {
            decision_id: decision,
            cluster_id: id(&format!("cluster-{index}")),
        });
    }
    let final_fold = &mut cross_fold.folds[0];
    final_fold.training_principals = training
        .iter()
        .map(|row| row.principal_lineage.clone())
        .collect();
    final_fold.training_episodes = training
        .iter()
        .map(|row| row.episode_lineage.clone())
        .collect();
    final_fold.training_windows = training.iter().map(|row| row.window_id.clone()).collect();
    final_fold.holdout_principals = targets
        .iter()
        .map(|row| row.principal_lineage.clone())
        .collect();
    final_fold.holdout_episodes = targets
        .iter()
        .map(|row| row.episode_lineage.clone())
        .collect();
    Fixture {
        cross_fold,
        roles,
        sources,
        candidate_plan,
        baseline_plan,
        provider: Provider {
            manifest,
            inputs: Some(TemporalComparisonInputsV1 {
                training,
                targets,
                candidate_observations,
                baseline_observations,
                assignments,
                snapshot_ids: vec![id("snapshot-1")],
                future_window_ids: vec![id("final-window")],
            }),
            release_count: 0,
        },
    }
}

fn signed_context(
    bundle: &IndependentEvaluationBundleV1,
    roles: &[MetricRoleContractV2],
) -> (
    ProductQualificationContextV1,
    SignedEvaluationEvidenceV1,
    LearningEvidenceVerifierV1,
) {
    let generator_key = SigningKey::from_bytes(&[41; 32]);
    let evaluator_key = SigningKey::from_bytes(&[42; 32]);
    let scope = digest("product-eval-scope");
    let principal = |name: &str, key: &SigningKey| AuthenticatedPrincipalV1 {
        principal_id: id(name),
        credential_chain_digest: digest(&format!("{name}-credential")),
        signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
        scope_digest: scope,
        authority_epoch: 7,
        authenticated_at: 1,
        expires_at: 100,
    };
    let generator = principal("generator", &generator_key);
    let evaluator = principal("evaluator", &evaluator_key);
    let verifier = match LearningEvidenceVerifierV1::new(LearningEvidenceTrustV1 {
        scope_digest: scope,
        objective_digest: bundle.objective_digest,
        authority_epoch: 7,
        signers: vec![
            TrustedLearningSignerV1 {
                principal: generator.clone(),
                controller_id: id("generator-controller"),
                verifying_key: generator_key.verifying_key().to_bytes(),
                roles: vec![LearningEvidenceRoleV1::Generator],
                revoked_at: None,
            },
            TrustedLearningSignerV1 {
                principal: evaluator.clone(),
                controller_id: id("evaluator-controller"),
                verifying_key: evaluator_key.verifying_key().to_bytes(),
                roles: vec![LearningEvidenceRoleV1::Evaluator],
                revoked_at: None,
            },
        ],
    }) {
        Ok(value) => value,
        Err(error) => panic!("trust: {error}"),
    };
    let sign = |principal: &AuthenticatedPrincipalV1,
                key: &SigningKey,
                role: LearningEvidenceRoleV1,
                payload: &[u8]| {
        let mut evidence = SignedLearningEvidenceV1 {
            evidence_id: principal.principal_id.clone(),
            principal_id: principal.principal_id.clone(),
            role,
            trust_digest: verifier.trust_digest(),
            scope_digest: scope,
            objective_digest: bundle.objective_digest,
            authority_epoch: 7,
            issued_at: 10,
            expires_at: 90,
            payload_digest: Digest32::of_bytes(payload),
            signature: [0; 64],
        };
        evidence.signature = key.sign(&evidence.signing_bytes()).to_bytes();
        evidence
    };
    let payload = match crate::evaluation_signing_payload_v2(bundle, roles) {
        Ok(value) => value,
        Err(error) => panic!("evaluation payload: {error}"),
    };
    let evidence = SignedEvaluationEvidenceV1 {
        generator_plan: sign(
            &generator,
            &generator_key,
            LearningEvidenceRoleV1::Generator,
            bundle.frozen_plan.plan_digest.as_array(),
        ),
        evaluator_bundle: sign(
            &evaluator,
            &evaluator_key,
            LearningEvidenceRoleV1::Evaluator,
            &payload,
        ),
    };
    (
        ProductQualificationContextV1 {
            generator,
            evaluator,
            retention_receipt_digests: Vec::new(),
            unlearning_receipt_digest: Digest32::ZERO,
        },
        evidence,
        verifier,
    )
}

#[test]
fn product_runner_binds_estimator_receipts_and_persists_signed_decision() {
    let mut fixture = fixture();
    let frozen = match freeze_product_evaluation_plan_v1(
        fixture.cross_fold.clone(),
        fixture.roles.clone(),
        fixture.sources.clone(),
        &fixture.candidate_plan,
        &fixture.baseline_plan,
    ) {
        Ok(value) => value,
        Err(error) => panic!("freeze product plan: {error}"),
    };
    let store = MemoryCas::default();
    let owner = match FencedFinalHoldoutOwnerV1::initialize(
        store,
        digest("holdout-binding"),
        HoldoutWriterFenceV1 {
            owner_id: id("evaluation-owner"),
            generation: 1,
            lease_digest: digest("lease-1"),
        },
    ) {
        Ok(value) => value,
        Err(error) => panic!("fenced owner: {error}"),
    };
    let mut runner = ProductEvaluationRunnerV1::new(owner);
    let temporal = match runner.evaluate_temporal_comparison(
        &frozen,
        &fixture.candidate_plan,
        &fixture.baseline_plan,
        &mut fixture.provider,
    ) {
        Ok(value) => value,
        Err(error) => panic!("product evaluation: {error}"),
    };
    assert_eq!(fixture.provider.release_count, 1);
    assert_eq!(temporal.metrics.len(), 1);
    assert_eq!(
        temporal.metrics[0].candidate,
        EvaluationIntervalV1 {
            lower: temporal.candidate.estimate.doubly_robust.lower,
            upper: temporal.candidate.estimate.doubly_robust.upper,
        }
    );

    let placeholder = ProductQualificationContextV1 {
        generator: AuthenticatedPrincipalV1 {
            principal_id: id("placeholder-generator"),
            credential_chain_digest: digest("placeholder-generator-credential"),
            signing_key_digest: digest("placeholder-generator-key"),
            scope_digest: digest("placeholder-scope"),
            authority_epoch: 7,
            authenticated_at: 1,
            expires_at: 100,
        },
        evaluator: AuthenticatedPrincipalV1 {
            principal_id: id("placeholder-evaluator"),
            credential_chain_digest: digest("placeholder-evaluator-credential"),
            signing_key_digest: digest("placeholder-evaluator-key"),
            scope_digest: digest("placeholder-scope"),
            authority_epoch: 7,
            authenticated_at: 1,
            expires_at: 100,
        },
        retention_receipt_digests: Vec::new(),
        unlearning_receipt_digest: Digest32::ZERO,
    };
    let template = match runner.qualification_bundle(&temporal, &placeholder) {
        Ok(value) => value,
        Err(error) => panic!("template bundle: {error}"),
    };
    let (context, _, _) = signed_context(&template, &fixture.roles);
    let bundle = match runner.qualification_bundle(&temporal, &context) {
        Ok(value) => value,
        Err(error) => panic!("qualification bundle: {error}"),
    };
    let (_, evidence, verifier) = signed_context(&bundle, &fixture.roles);
    let mut sink = Sink::default();
    let qualified = match runner.qualify_and_persist(
        &temporal,
        &context,
        &evidence,
        ProductTimingEvidenceV1::Qualification,
        &verifier,
        /*now*/ 50,
        &mut sink,
    ) {
        Ok(value) => value,
        Err(error) => panic!("qualification: {error}"),
    };
    assert!(!qualified.evidence_digest.is_zero());
    assert_eq!(sink.persisted, vec![qualified.publication_digest]);
    assert!(!qualified.authority.grants_any());
    assert!(qualified.validate_integrity().is_ok());

    let mut changed_decision = qualified.clone();
    changed_decision.decision.decision.evaluation_id = id("substituted-evaluation");
    assert!(changed_decision.validate_integrity().is_err());

    let mut changed_baseline = qualified.clone();
    changed_baseline.decision.decision.baseline_id = id("substituted-baseline");
    assert!(changed_baseline.validate_integrity().is_err());

    let mut changed_disposition = qualified.clone();
    let disposition = &mut changed_disposition.decision.decision.disposition;
    *disposition = match *disposition {
        Disposition::EligibleForIndependentSelection => Disposition::Ineligible,
        Disposition::Ineligible | Disposition::InsufficientEvidence => {
            Disposition::EligibleForIndependentSelection
        }
    };
    assert!(changed_disposition.validate_integrity().is_err());

    let mut changed_metrics = qualified.clone();
    changed_metrics
        .decision
        .decision
        .failed_metrics
        .push(id("substituted-metric"));
    assert!(changed_metrics.validate_integrity().is_err());

    let mut changed_generator = qualified;
    changed_generator.generator.principal_id = id("substituted-generator");
    assert!(changed_generator.validate_integrity().is_err());

    let mut tampered = temporal.clone();
    tampered.metrics[0].candidate.lower = FixedQ32::ZERO;
    assert!(runner.qualification_bundle(&tampered, &context).is_err());
}

#[test]
fn product_runner_never_releases_holdout_before_fenced_consumption() {
    let mut fixture = fixture();
    fixture.provider.manifest = digest("wrong-final-holdout");
    let frozen = match freeze_product_evaluation_plan_v1(
        fixture.cross_fold.clone(),
        fixture.roles.clone(),
        fixture.sources.clone(),
        &fixture.candidate_plan,
        &fixture.baseline_plan,
    ) {
        Ok(value) => value,
        Err(error) => panic!("freeze product plan: {error}"),
    };
    let owner = match FencedFinalHoldoutOwnerV1::initialize(
        MemoryCas::default(),
        digest("holdout-binding-2"),
        HoldoutWriterFenceV1 {
            owner_id: id("evaluation-owner"),
            generation: 1,
            lease_digest: digest("lease-1"),
        },
    ) {
        Ok(value) => value,
        Err(error) => panic!("fenced owner: {error}"),
    };
    let mut runner = ProductEvaluationRunnerV1::new(owner);
    assert!(
        runner
            .evaluate_temporal_comparison(
                &frozen,
                &fixture.candidate_plan,
                &fixture.baseline_plan,
                &mut fixture.provider,
            )
            .is_err()
    );
    assert_eq!(fixture.provider.release_count, 0);
}

#[test]
fn product_runner_rejects_substitution_of_frozen_final_cohort() {
    let mut rejected = Vec::new();
    for change in [
        "training principal",
        "training episode",
        "training window",
        "holdout principal",
        "holdout episode",
        "holdout window",
        "removed target",
    ] {
        let mut fixture = fixture();
        let frozen = freeze_product_evaluation_plan_v1(
            fixture.cross_fold,
            fixture.roles,
            fixture.sources,
            &fixture.candidate_plan,
            &fixture.baseline_plan,
        )
        .expect("frozen original cohort");
        let inputs = fixture.provider.inputs.as_mut().expect("unreleased data");
        match change {
            "training principal" => {
                inputs.training[0].principal_lineage = id("substitute-principal")
            }
            "training episode" => inputs.training[0].episode_lineage = id("substitute-episode"),
            "training window" => inputs.training[0].window_id = id("substitute-window"),
            "holdout principal" => inputs.targets[0].principal_lineage = id("substitute-principal"),
            "holdout episode" => inputs.targets[0].episode_lineage = id("substitute-episode"),
            "holdout window" => inputs.targets[0].window_id = id("substitute-window"),
            "removed target" => {
                inputs.targets.remove(/*index*/ 0);
                inputs.candidate_observations.remove(/*index*/ 0);
                inputs.baseline_observations.remove(/*index*/ 0);
                inputs.assignments.remove(/*index*/ 0);
            }
            _ => unreachable!("enumerated mutation"),
        }
        let owner = FencedFinalHoldoutOwnerV1::initialize(
            MemoryCas::default(),
            digest("cohort-regression-owner"),
            HoldoutWriterFenceV1 {
                owner_id: id("evaluation-owner"),
                generation: 1,
                lease_digest: digest("cohort-regression-lease"),
            },
        )
        .expect("fresh fenced owner");
        let mut runner = ProductEvaluationRunnerV1::new(owner);
        let result = runner.evaluate_temporal_comparison(
            &frozen,
            &fixture.candidate_plan,
            &fixture.baseline_plan,
            &mut fixture.provider,
        );
        eprintln!(
            "cohort_mutation={change}; frozen_plan={:?}; result={:?}",
            frozen.frozen_plan.plan_digest,
            result.as_ref().map(|receipt| receipt.execution_digest)
        );
        rejected.push(result.is_err());
        assert_eq!(fixture.provider.release_count, 1);
    }
    assert_eq!(rejected, vec![true; 7]);
}

#[test]
fn product_runner_accepts_reordered_frozen_cohort() {
    let mut fixture = fixture();
    for fold in &mut fixture.cross_fold.folds {
        fold.training_principals.reverse();
        fold.training_episodes.reverse();
        fold.training_windows.reverse();
        fold.holdout_principals.reverse();
        fold.holdout_episodes.reverse();
        fold.holdout_windows.reverse();
    }
    let frozen = freeze_product_evaluation_plan_v1(
        fixture.cross_fold,
        fixture.roles,
        fixture.sources,
        &fixture.candidate_plan,
        &fixture.baseline_plan,
    )
    .expect("frozen reordered cohort");
    let inputs = fixture.provider.inputs.as_mut().expect("unreleased data");
    inputs.training.reverse();
    inputs.targets.reverse();
    inputs.candidate_observations.reverse();
    inputs.baseline_observations.reverse();
    inputs.assignments.reverse();
    let owner = FencedFinalHoldoutOwnerV1::initialize(
        MemoryCas::default(),
        digest("reordered-cohort-owner"),
        HoldoutWriterFenceV1 {
            owner_id: id("evaluation-owner"),
            generation: 1,
            lease_digest: digest("reordered-cohort-lease"),
        },
    )
    .expect("fresh fenced owner");
    let result = ProductEvaluationRunnerV1::new(owner).evaluate_temporal_comparison(
        &frozen,
        &fixture.candidate_plan,
        &fixture.baseline_plan,
        &mut fixture.provider,
    );
    assert!(result.is_ok(), "{result:?}");
}

#[test]
fn product_freeze_rejects_a_multiwindow_final_fold() {
    let mut fixture = fixture();
    fixture.cross_fold.folds[0]
        .holdout_windows
        .push(id("third-window"));
    let result = freeze_product_evaluation_plan_v1(
        fixture.cross_fold,
        fixture.roles,
        fixture.sources,
        &fixture.candidate_plan,
        &fixture.baseline_plan,
    );
    assert!(matches!(
        result,
        Err(ProductEvaluationError::Binding(
            "final holdout cohort window"
        ))
    ));
}

#[test]
fn product_cohort_respects_the_existing_temporal_row_limit() {
    let mut fixture = fixture();
    let frozen = freeze_product_evaluation_plan_v1(
        fixture.cross_fold,
        fixture.roles,
        fixture.sources,
        &fixture.candidate_plan,
        &fixture.baseline_plan,
    )
    .expect("frozen product cohort");
    let inputs = fixture.provider.inputs.as_mut().expect("unreleased data");
    inputs
        .training
        .resize(MAX_TEMPORAL_ROWS + 1, inputs.training[0].clone());
    assert!(matches!(
        validate_released_inputs(&frozen, inputs),
        Err(ProductEvaluationError::Temporal(
            TemporalEvaluationError::Fold(crate::TemporalFoldError::RowLimit)
        ))
    ));
}
#[path = "artifact_product_runner_tests.rs"]
mod artifact_tests;

#[path = "risk_budget_tests.rs"]
mod risk_budget_tests;

#[path = "product_consumption_tests.rs"]
mod consumption_tests;

#[test]
fn product_runner_rejects_changed_plans_before_consuming_or_releasing_holdout() {
    let changes: [fn(&mut TemporalEvaluationPlan); 3] = [
        |plan| plan.fold.training_watermark += 1,
        |plan| plan.ope.outcome_watermark += 1,
        |plan| plan.confidence.family_alpha_ppm += 1,
    ];
    for change in changes {
        for change_candidate in [true, false] {
            let mut fixture = fixture();
            let frozen = match freeze_product_evaluation_plan_v1(
                fixture.cross_fold.clone(),
                fixture.roles.clone(),
                fixture.sources.clone(),
                &fixture.candidate_plan,
                &fixture.baseline_plan,
            ) {
                Ok(value) => value,
                Err(error) => panic!("freeze product plan: {error}"),
            };
            let owner = match FencedFinalHoldoutOwnerV1::initialize(
                MemoryCas::default(),
                digest("holdout-plan-integrity-binding"),
                HoldoutWriterFenceV1 {
                    owner_id: id("evaluation-owner"),
                    generation: 1,
                    lease_digest: digest("lease-1"),
                },
            ) {
                Ok(value) => value,
                Err(error) => panic!("fenced owner: {error}"),
            };
            let mut runner = ProductEvaluationRunnerV1::new(owner);
            let original_anchor = runner.holdout_anchor();
            let mut candidate = fixture.candidate_plan.clone();
            let mut baseline = fixture.baseline_plan.clone();
            change(if change_candidate {
                &mut candidate
            } else {
                &mut baseline
            });
            let invalid = runner.evaluate_temporal_comparison(
                &frozen,
                &candidate,
                &baseline,
                &mut fixture.provider,
            );
            assert_eq!(
                (runner.holdout_anchor(), fixture.provider.release_count),
                (original_anchor, 0)
            );
            assert!(matches!(
                invalid,
                Err(ProductEvaluationError::Binding("temporal execution plan"))
            ));

            let valid = runner.evaluate_temporal_comparison(
                &frozen,
                &fixture.candidate_plan,
                &fixture.baseline_plan,
                &mut fixture.provider,
            );
            assert!(valid.is_ok(), "unchanged frozen plan: {valid:?}");
            assert_eq!(fixture.provider.release_count, 1);
        }
    }
}

#[path = "product_execution_tests.rs"]
mod execution_tests;
#[path = "product_holdout_release_tests.rs"]
mod original_release;

#[test]
fn product_runner_binds_estimator_receipts_and_persists_signed_decision_with_original_revalidation()
{
    let mut fixture = fixture();
    let frozen = match freeze_product_evaluation_plan_v1(
        fixture.cross_fold.clone(),
        fixture.roles.clone(),
        fixture.sources.clone(),
        &fixture.candidate_plan,
        &fixture.baseline_plan,
    ) {
        Ok(value) => value,
        Err(error) => panic!("freeze product plan: {error}"),
    };
    let store = MemoryCas::default();
    let owner = match FencedFinalHoldoutOwnerV1::initialize(
        store,
        digest("holdout-binding"),
        HoldoutWriterFenceV1 {
            owner_id: id("evaluation-owner"),
            generation: 1,
            lease_digest: digest("lease-1"),
        },
    ) {
        Ok(value) => value,
        Err(error) => panic!("fenced owner: {error}"),
    };
    let mut runner = ProductEvaluationRunnerV1::new(owner);
    let temporal = match runner.evaluate_temporal_comparison(
        &frozen,
        &fixture.candidate_plan,
        &fixture.baseline_plan,
        &mut fixture.provider,
    ) {
        Ok(value) => value,
        Err(error) => panic!("product evaluation: {error}"),
    };
    assert_eq!(fixture.provider.release_count, 1);
    assert_eq!(temporal.metrics.len(), 1);
    assert_eq!(
        temporal.metrics[0].candidate,
        EvaluationIntervalV1 {
            lower: temporal.candidate.estimate.doubly_robust.lower,
            upper: temporal.candidate.estimate.doubly_robust.upper,
        }
    );

    let placeholder = ProductQualificationContextV1 {
        generator: AuthenticatedPrincipalV1 {
            principal_id: id("placeholder-generator"),
            credential_chain_digest: digest("placeholder-generator-credential"),
            signing_key_digest: digest("placeholder-generator-key"),
            scope_digest: digest("placeholder-scope"),
            authority_epoch: 7,
            authenticated_at: 1,
            expires_at: 100,
        },
        evaluator: AuthenticatedPrincipalV1 {
            principal_id: id("placeholder-evaluator"),
            credential_chain_digest: digest("placeholder-evaluator-credential"),
            signing_key_digest: digest("placeholder-evaluator-key"),
            scope_digest: digest("placeholder-scope"),
            authority_epoch: 7,
            authenticated_at: 1,
            expires_at: 100,
        },
        retention_receipt_digests: Vec::new(),
        unlearning_receipt_digest: Digest32::ZERO,
    };
    let template = match runner.qualification_bundle(&temporal, &placeholder) {
        Ok(value) => value,
        Err(error) => panic!("template bundle: {error}"),
    };
    let (context, _, _) = signed_context(&template, &fixture.roles);
    let bundle = match runner.qualification_bundle(&temporal, &context) {
        Ok(value) => value,
        Err(error) => panic!("qualification bundle: {error}"),
    };
    let (_, evidence, verifier) = signed_context(&bundle, &fixture.roles);
    let mut sink = Sink::default();
    let qualified = match runner.qualify_and_persist(
        &temporal,
        &context,
        &evidence,
        ProductTimingEvidenceV1::Qualification,
        &verifier,
        50,
        &mut sink,
    ) {
        Ok(value) => value,
        Err(error) => panic!("qualification: {error}"),
    };
    assert!(!qualified.evidence_digest.is_zero());
    assert_eq!(sink.persisted, vec![qualified.publication_digest]);
    assert!(!qualified.authority.grants_any());

    let revalidate = |receipt: &ProductQualificationReceiptV1,
                      bundle: &IndependentEvaluationBundleV1,
                      roles: &[MetricRoleContractV2],
                      evidence: &SignedEvaluationEvidenceV1,
                      now: u64| {
        revalidate_product_qualification_v1(
            receipt,
            bundle.clone(),
            roles.to_vec(),
            evidence,
            ProductTimingEvidenceV1::Qualification,
            &verifier,
            now,
        )
    };
    assert_eq!(
        revalidate(
            &qualified,
            &bundle,
            &fixture.roles,
            &evidence,
            /*now*/ 50
        )
        .unwrap(),
        qualified.decision
    );

    // A second, valid evaluator signature with the same disposition is still
    // not the estimator evidence that this terminal publication qualified.
    let mut changed_bundle = bundle.clone();
    changed_bundle.metrics[0].candidate.upper =
        FixedQ32::from_raw(changed_bundle.metrics[0].candidate.upper.raw() + 1);
    let (_, changed_evidence, _) = signed_context(&changed_bundle, &fixture.roles);
    let independently_signed = crate::decide_with_signed_evidence_v2(
        changed_bundle.clone(),
        fixture.roles.clone(),
        &changed_evidence,
        &verifier,
        /*now*/ 50,
    )
    .unwrap();
    assert_eq!(
        independently_signed.decision.disposition,
        qualified.decision.decision.disposition
    );
    assert!(matches!(
        revalidate(
            &qualified,
            &changed_bundle,
            &fixture.roles,
            &changed_evidence,
            /*now*/ 50
        ),
        Err(ProductEvaluationError::Binding(
            "qualification use evidence"
        ))
    ));

    // Reissuing the exact same metric payload changes authenticated evidence
    // identity even when the entire inner decision remains equal.
    let mut reissued = evidence.clone();
    reissued.evaluator_bundle.evidence_id = id("reissued-evaluator-evidence");
    reissued.evaluator_bundle.signature = SigningKey::from_bytes(&[42; 32])
        .sign(&reissued.evaluator_bundle.signing_bytes())
        .to_bytes();
    let reissued_decision = crate::decide_with_signed_evidence_v2(
        bundle.clone(),
        fixture.roles.clone(),
        &reissued,
        &verifier,
        /*now*/ 50,
    )
    .unwrap();
    assert_eq!(reissued_decision.decision, qualified.decision.decision);
    assert!(matches!(
        revalidate(
            &qualified,
            &bundle,
            &fixture.roles,
            &reissued,
            /*now*/ 50
        ),
        Err(ProductEvaluationError::Binding(
            "qualification use evidence"
        ))
    ));

    let mut changed_roles = fixture.roles.clone();
    changed_roles[0].role = MetricRoleV2::PrimarySuperiority {
        minimum_improvement: FixedQ32::from_raw(1),
    };
    let (_, changed_role_evidence, _) = signed_context(&bundle, &changed_roles);
    assert!(
        revalidate(
            &qualified,
            &bundle,
            &changed_roles,
            &changed_role_evidence,
            /*now*/ 50,
        )
        .is_err()
    );
    assert!(
        revalidate(
            &qualified,
            &bundle,
            &fixture.roles,
            &evidence,
            /*now*/ 91
        )
        .is_err()
    );
    let mut changed_publication = qualified.clone();
    changed_publication.publication_digest = digest("different-publication");
    assert!(
        revalidate(
            &changed_publication,
            &bundle,
            &fixture.roles,
            &evidence,
            /*now*/ 50,
        )
        .is_err()
    );
    assert_eq!(sink.persisted, vec![qualified.publication_digest]);
    assert_eq!(fixture.provider.release_count, 1);

    let decision_mutations: [fn(&mut ProductQualificationReceiptV1); 9] = [
        |receipt| receipt.decision.decision.evaluation_id = id("substituted-evaluation"),
        |receipt| receipt.decision.decision.candidate_id = id("substituted-candidate"),
        |receipt| receipt.decision.decision.baseline_id = id("substituted-baseline"),
        |receipt| {
            receipt.decision.decision.disposition = match receipt.decision.decision.disposition {
                IndependentEvaluationDispositionV1::EligibleForIndependentSelection => {
                    IndependentEvaluationDispositionV1::Ineligible
                }
                IndependentEvaluationDispositionV1::Ineligible
                | IndependentEvaluationDispositionV1::InsufficientEvidence => {
                    IndependentEvaluationDispositionV1::EligibleForIndependentSelection
                }
            };
        },
        |receipt| {
            receipt.decision.decision.disposition = match receipt.decision.decision.disposition {
                IndependentEvaluationDispositionV1::InsufficientEvidence => {
                    IndependentEvaluationDispositionV1::Ineligible
                }
                IndependentEvaluationDispositionV1::EligibleForIndependentSelection
                | IndependentEvaluationDispositionV1::Ineligible => {
                    IndependentEvaluationDispositionV1::InsufficientEvidence
                }
            };
        },
        |receipt| receipt.decision.decision.failed_metrics = vec![id("substituted-failed-metric")],
        |receipt| {
            receipt.decision.decision.evidence_digest = digest("substituted-decision-evidence")
        },
        |receipt| receipt.decision.trust_digest = digest("substituted-trust"),
        |receipt| receipt.decision.authentication_digest = digest("substituted-authentication"),
    ];
    for mutate in decision_mutations {
        let mut changed = qualified.clone();
        mutate(&mut changed);
        assert!(changed.validate_integrity().is_err());
    }

    let mut changed_generator = qualified;
    changed_generator.generator.principal_id = id("substituted-generator");
    assert!(changed_generator.validate_integrity().is_err());

    let mut tampered = temporal.clone();
    tampered.metrics[0].candidate.lower = FixedQ32::ZERO;
    assert!(runner.qualification_bundle(&tampered, &context).is_err());
}

#[path = "product_resource_tests.rs"]
mod resource_tests;

#[path = "product_input_codec_tests.rs"]
mod retained_input_codec_tests;
#[path = "product_runner_retention_tests.rs"]
mod retained_input_tests;
#[path = "product_runner_strict_support_tests.rs"]
mod strict_support_tests;

#[path = "product_runner_result_codec_tests.rs"]
mod result_codec;

#[path = "product_runner_qualification_codec_tests.rs"]
mod qualification_codec_tests;
