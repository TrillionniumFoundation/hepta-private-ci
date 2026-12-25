//! Normal product producer-to-Agentd consumption test.
//!
//! Observation fixture adapted from product_runner_tests.rs at 3437790263;
//! actual estimates and sealed receipts are produced by the product APIs.
//! Memory CAS and publication sink are fixtures, not host durability evidence.

use super::*;

use std::sync::Arc;
use std::sync::Mutex;

use codex_hepta_intelligence_eval::product_source16d_v1::FinalHoldoutProviderV1;
use codex_hepta_intelligence_eval::product_source16d_v1::ProductEvaluationRunnerV1;
use codex_hepta_intelligence_eval::product_source16d_v1::ProductEvidenceSinkErrorV1;
use codex_hepta_intelligence_eval::product_source16d_v1::ProductMetricSourceContractV1;
use codex_hepta_intelligence_eval::product_source16d_v1::ProductMetricSourceV1;
use codex_hepta_intelligence_eval::product_source16d_v1::ProductProviderErrorV1;
use codex_hepta_intelligence_eval::product_source16d_v1::ProductQualificationContextV1;
use codex_hepta_intelligence_eval::product_source16d_v1::ProductQualificationEvidenceSinkV1;
use codex_hepta_intelligence_eval::product_source16d_v1::ProductTimingEvidenceV1;
use codex_hepta_intelligence_eval::product_source16d_v1::TemporalComparisonInputsV1;
use codex_hepta_intelligence_eval::product_source16d_v1::freeze_product_evaluation_plan_v1;
use codex_hepta_intelligence_eval::*;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn product_qualification_reaches_normal_agentd_preparation_and_admission() {
    let (mut value, _) = signed::signed_fixture();
    let context = compile(value.inputs.context_request.clone()).expect("context compilation");
    let legal =
        codex_hepta_intelligence::build_legal_candidates(value.request.legal_candidates.clone())
            .expect("legal action set");
    let binding = AgentdEvaluationBindingV1 {
        run_id: value.request.run_id.clone(),
        objective_digest: value.request.snapshot.objective_digest(),
        snapshot_digest: value.request.snapshot.digest(),
        context_receipt_digest: context.context_digest,
        candidate_set_digest: legal.candidate_set_digest,
        selected_candidate_id: value.inputs.evaluation_request.candidate_id.clone(),
    };
    let now = wall_clock_ms().expect("clock");
    // Reuse test trust identities only. None of the old asserted metric
    // intervals enters the product evaluation or qualification below.
    let (trust, identity_fixture) = super::super::evaluation_tests::evidence_fixture(&binding, now);
    let mut data = evaluation_fixture(binding.objective_digest);
    let frozen = freeze_product_evaluation_plan_v1(
        data.cross_fold,
        data.roles.clone(),
        data.sources,
        &data.candidate_plan,
        &data.baseline_plan,
    )
    .expect("frozen product plan");
    let holdout = FencedFinalHoldoutOwnerV1::initialize_source16d_v1(
        MemoryCas::default(),
        digest("normal-product-holdout"),
        HoldoutWriterFenceV1 {
            owner_id: id("learning.eval"),
            generation: 1,
            lease_digest: digest("normal-product-lease"),
        },
    )
    .expect("fenced holdout owner");
    let mut evaluator = ProductEvaluationRunnerV1::new(holdout);
    let temporal = evaluator
        .evaluate_temporal_comparison(
            &frozen,
            &data.candidate_plan,
            &data.baseline_plan,
            &mut data.provider,
        )
        .expect("actual estimator comparison");
    let context = ProductQualificationContextV1 {
        generator: identity_fixture.bundle.generator,
        evaluator: identity_fixture.bundle.evaluator,
        retention_receipt_digests: Vec::new(),
        unlearning_receipt_digest: Digest32::ZERO,
    };
    let bundle = evaluator
        .qualification_bundle(&temporal, &context)
        .expect("actual product bundle");
    let mut generator = identity_fixture.evidence.generator_plan;
    generator.payload_digest = Digest32::of_bytes(bundle.frozen_plan.plan_digest.as_array());
    generator.signature = SigningKey::from_bytes(&[31; 32])
        .sign(&generator.signing_bytes())
        .to_bytes();
    let mut evaluator_bundle = identity_fixture.evidence.evaluator_bundle;
    evaluator_bundle.payload_digest = Digest32::of_bytes(
        &evaluation_signing_payload_v2(&bundle, &data.roles).expect("product signing payload"),
    );
    let evaluator_key = SigningKey::from_bytes(&[47; 32]);
    evaluator_bundle.signature = evaluator_key
        .sign(&evaluator_bundle.signing_bytes())
        .to_bytes();
    let evidence = SignedEvaluationEvidenceV1 {
        generator_plan: generator,
        evaluator_bundle,
    };
    let mut sink = Sink::default();
    let qualification = evaluator
        .qualify_and_persist(
            &temporal,
            &context,
            &evidence,
            ProductTimingEvidenceV1::Qualification,
            trust.verifier(),
            now,
            &mut sink,
        )
        .expect("actual product qualification");
    assert_ne!(qualification.candidate_id, binding.selected_candidate_id);
    assert_eq!(sink.persisted, vec![qualification.publication_digest]);
    let mut legacy_use_attestation = identity_fixture.use_attestation.clone();
    let legacy_payload = intelligence_evaluation_binding_payload_v1(&binding, &evidence)
        .expect("legacy action-use payload");
    legacy_use_attestation.payload_digest = Digest32::of_bytes(&legacy_payload);
    legacy_use_attestation.signature = evaluator_key
        .sign(&legacy_use_attestation.signing_bytes())
        .to_bytes();
    let mut product = AgentdSignedProductEvaluationV2 {
        temporal,
        qualification,
        bundle,
        roles: data.roles,
        evidence,
        candidate_bytes: b"intuition-policy".to_vec(),
        generation: value.inputs.intuition_request.policy_generation,
        use_attestation: identity_fixture.use_attestation,
    };
    let payload = intelligence_product_evaluation_binding_payload_v2(&binding, &product)
        .expect("product use payload");
    product.use_attestation.payload_digest = Digest32::of_bytes(&payload);
    product.use_attestation.signature = evaluator_key
        .sign(&product.use_attestation.signing_bytes())
        .to_bytes();
    let valid_product = product.clone();
    let expected_qualification = product.qualification.clone();
    value.inputs.signed_evaluation = None;
    let directory = authority_test_directory().expect("directory");
    let authority = directory.path().join("authority.json");
    write_authority_file(
        &authority,
        &value.owners,
        value.request.snapshot.revocation_frontier_digest(),
    );
    let runner = fixture_runner(authority, authority_verifier())
        .expect("normal runner")
        .with_evaluation_trust(trust)
        .expect("host-root activated trust");
    #[derive(Clone, Copy, Debug)]
    enum Substitution {
        Artifact,
        Generation,
        LegacyUseDomain,
        QualificationReceipt,
        ExecutionReceipt,
    }
    for substitution in [
        Substitution::Artifact,
        Substitution::Generation,
        Substitution::LegacyUseDomain,
        Substitution::QualificationReceipt,
        Substitution::ExecutionReceipt,
    ] {
        let mut substituted = valid_product.clone();
        match substitution {
            Substitution::Artifact => substituted.candidate_bytes = b"other-policy".to_vec(),
            Substitution::Generation => substituted.generation += 1,
            Substitution::LegacyUseDomain => {
                substituted.use_attestation = legacy_use_attestation.clone();
            }
            Substitution::QualificationReceipt => {
                substituted.qualification.publication_digest = digest("foreign-publication");
            }
            Substitution::ExecutionReceipt => {
                substituted.temporal.execution_digest = digest("foreign-execution");
            }
        }
        if matches!(
            substitution,
            Substitution::Artifact | Substitution::Generation
        ) {
            // A valid fresh V2 signature cannot substitute the host's actual policy.
            let payload =
                intelligence_product_evaluation_binding_payload_v2(&binding, &substituted)
                    .expect("valid substituted use payload");
            substituted.use_attestation.payload_digest = Digest32::of_bytes(&payload);
            substituted.use_attestation.signature = evaluator_key
                .sign(&substituted.use_attestation.signing_bytes())
                .to_bytes();
        }
        let (mut rejected, _) = signed::signed_fixture();
        rejected.inputs.signed_evaluation = None;
        assert!(
            matches!(
                runner
                    .prepare_with_evaluation_input_v2(
                        &product_test_coordinator(),
                        rejected.request,
                        rejected.inputs,
                        substituted.into(),
                    )
                    .await,
                Err(AgentdIntelligenceProductError::Canonical(
                    CanonicalIntelligenceError::PortFailure {
                        stage: CanonicalStageV1::EvaluationAdmitted,
                        ..
                    }
                ))
            ),
            "product substitution must fail at evaluation admission: {substitution:?}"
        );
    }
    let mut coordinator = product_test_coordinator();
    let outcome = runner
        .prepare_and_admit_with_evaluation_input_v2(
            &mut coordinator,
            value.request,
            value.inputs,
            product.into(),
        )
        .await
        .expect("product preparation and admission");
    let AgentdIntelligenceAdmittedOutcomeV1::Ready {
        prepared,
        run_receipt,
    } = outcome
    else {
        panic!("qualified product must reach the normal ready outcome");
    };
    assert_eq!(
        prepared.consumed_product_qualification(),
        Some(&expected_qualification)
    );
    assert_eq!(data.provider.release_count, 1);
    assert!(!prepared.envelope.evaluation_receipt_digest.is_zero());
    assert!(!prepared.envelope.authority.grants_any());
    assert_eq!(run_receipt.phase, crate::RunPhase::ContextAttached);
    assert_eq!(run_receipt.run_id, prepared.run_snapshot().run_id);
}

#[derive(Clone, Default)]
struct MemoryCas(Arc<Mutex<Option<codex_hepta_intelligence_eval::FinalHoldoutCasRecordV1>>>);

impl FinalHoldoutCasStoreV1 for MemoryCas {
    fn load(
        &mut self,
        binding: Digest32,
    ) -> Result<
        Option<codex_hepta_intelligence_eval::FinalHoldoutCasRecordV1>,
        codex_hepta_intelligence_eval::FinalHoldoutCasStoreError,
    > {
        let state = match self.0.lock() {
            Ok(state) => state,
            Err(_) => {
                return Err(
                    codex_hepta_intelligence_eval::FinalHoldoutCasStoreError::Indeterminate,
                );
            }
        };
        if state
            .as_ref()
            .is_some_and(|record| record.binding != binding)
        {
            return Err(codex_hepta_intelligence_eval::FinalHoldoutCasStoreError::Conflict);
        }
        Ok(state.clone())
    }

    fn compare_and_swap(
        &mut self,
        binding: Digest32,
        expected: Option<Digest32>,
        next: &codex_hepta_intelligence_eval::FinalHoldoutCasRecordV1,
    ) -> Result<(), codex_hepta_intelligence_eval::FinalHoldoutCasStoreError> {
        let mut state = match self.0.lock() {
            Ok(state) => state,
            Err(_) => {
                return Err(
                    codex_hepta_intelligence_eval::FinalHoldoutCasStoreError::Indeterminate,
                );
            }
        };
        if next.binding != binding || state.as_ref().map(|record| record.state_digest) != expected {
            return Err(codex_hepta_intelligence_eval::FinalHoldoutCasStoreError::Conflict);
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

struct EvaluationFixture {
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
            maximum_weight: FixedQ32::from_raw(2_i64 << 32),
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

fn evaluation_fixture(objective: Digest32) -> EvaluationFixture {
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
    // Prespecified fixture: target/behavior ratios never exceed 1.5.
    // The stricter ceiling 2 and 8192 independent fixture clusters give
    // separated DR intervals under the unchanged product confidence rule.
    for index in 0..8192 {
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
        candidate_observations.push(make(/*candidate*/ true));
        baseline_observations.push(make(/*candidate*/ false));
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
    EvaluationFixture {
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
