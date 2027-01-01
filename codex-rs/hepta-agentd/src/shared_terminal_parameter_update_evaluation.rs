//! Run the original fenced holdout and sealed estimator before signing an update.
//! The behavioral rows are fixed qualification data, never claimed live outcomes.

use codex_hepta_infer_worker_host::model_worker::SequenceCellHeadV3;
use codex_hepta_intelligence::CandidateEvaluationAdmissionV1;
use codex_hepta_intelligence_eval::*;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

use super::cohort;
use super::head;
use super::native;
use crate::AgentdPlasticityAdmissionInputV1;

struct NumericHoldout {
    frozen_plan_digest: Digest32,
    releases: usize,
}

impl ProductArtifactHoldoutProviderV1 for NumericHoldout {
    fn manifest_digest(&mut self) -> Result<Digest32, ProductProviderErrorV1> {
        Ok(cohort::manifest())
    }

    fn release_after_consumption(
        &mut self,
        receipt: &FinalHoldoutJournalReceiptV1,
        artifacts: ProductArtifactPairV1<'_>,
    ) -> Result<ProductArtifactComparisonInputsV1, ProductProviderErrorV1> {
        if receipt.sequence != 1
            || self.releases != 0
            || receipt.use_receipt.plan_digest != self.frozen_plan_digest
        {
            return Err(ProductProviderErrorV1::Rejected);
        }
        self.releases += 1;
        let candidate = SequenceCellHeadV3::from_canonical_bytes_v1(artifacts.candidate.bytes())
            .map_err(|_| ProductProviderErrorV1::Rejected)?;
        let baseline = SequenceCellHeadV3::from_canonical_bytes_v1(artifacts.baseline.bytes())
            .map_err(|_| ProductProviderErrorV1::Rejected)?;
        // This raw threshold and the one-row zero input were frozen in the
        // adapter semantics before consumption. Both scores use original code.
        let candidate_action = if head::score(&candidate, &[0, 0]) >= 1 {
            "a"
        } else {
            "b"
        };
        let baseline_action = if head::score(&baseline, &[0, 0]) >= 1 {
            "a"
        } else {
            "b"
        };
        let half = ProbabilityQ32::from_raw(/*raw*/ 1_u64 << 31).expect("declared behavior");
        let mut candidate_observations = Vec::new();
        let mut baseline_observations = Vec::new();
        let mut assignments = Vec::new();
        let targets = cohort::targets();
        for (index, target) in targets.iter().enumerate() {
            let observed_action = if index % 2 == 0 { "a" } else { "b" };
            let make = |policy_action: &str| OpeRow {
                decision_id: target.decision_id.clone(),
                chosen_action: native::id(observed_action),
                complete_candidates: true,
                actions: ["a", "b"]
                    .iter()
                    .map(|action| OpeAction {
                        action_id: native::id(action),
                        behavior_probability: half,
                        evaluation_probability: if *action == policy_action {
                            ProbabilityQ32::ONE
                        } else {
                            ProbabilityQ32::ZERO
                        },
                        predicted_outcome: FixedQ32::ZERO,
                    })
                    .collect(),
                finalized_outcome: Some(if observed_action == "a" {
                    FixedQ32::ONE
                } else {
                    FixedQ32::ZERO
                }),
                outcome_observed_at: 50,
                outcome_evidence: cohort::manifest(),
                outcome_model_evidence: native::digest(
                    "ignored-predictions-rebuilt-by-original-fit",
                ),
            };
            candidate_observations.push(make(candidate_action));
            baseline_observations.push(make(baseline_action));
            assignments.push(ClusterAssignment {
                decision_id: target.decision_id.clone(),
                cluster_id: native::id(&format!("declared-qualification-cluster-{index}")),
            });
        }
        Ok(ProductArtifactComparisonInputsV1 {
            candidate: artifacts.candidate.identity(),
            baseline: artifacts.baseline.identity(),
            inputs: TemporalComparisonInputsV1 {
                training: cohort::training(),
                targets,
                candidate_observations,
                baseline_observations,
                assignments,
                snapshot_ids: vec![native::id("controlled-qualification-snapshot")],
                future_window_ids: vec![native::id("parameter-update-final-window")],
            },
        })
    }
}

pub(super) struct EvaluatedUpdate {
    pub admission: CandidateEvaluationAdmissionV1,
    pub temporal: ProductTemporalEvaluationReceiptV1,
}

pub(super) fn evaluate(
    fixture: &native::Fixture,
    input: &AgentdPlasticityAdmissionInputV1,
    candidate_id: &StableId,
    baseline_bytes: &[u8],
    candidate_bytes: &[u8],
) -> EvaluatedUpdate {
    let runtime = native::digest("original-bounded-sequence-v3-reader");
    let semantics = cohort::manifest();
    let pair = ProductArtifactPairV1 {
        candidate: ProductArtifactPayloadV1::new(
            candidate_bytes,
            input.candidate_generation,
            runtime,
            semantics,
        )
        .expect("exact candidate bytes and generation"),
        baseline: ProductArtifactPayloadV1::new(
            baseline_bytes,
            input.baseline_generation,
            runtime,
            semantics,
        )
        .expect("exact baseline bytes and generation"),
    };
    let candidate_temporal = cohort::temporal("parameter-update-candidate", input.objective_digest);
    let baseline_temporal = cohort::temporal("parameter-update-baseline", input.objective_digest);
    let plan = freeze_product_artifact_evaluation_plan_v1(
        cohort::cross_fold(input, candidate_id, &candidate_temporal),
        cohort::roles(),
        cohort::sources(),
        &candidate_temporal,
        &baseline_temporal,
        pair,
    )
    .expect("original frozen byte-bound plan before holdout release");
    let generator_plan = fixture.signing.sign(
        LearningEvidenceRoleV1::Generator,
        plan.product_plan().frozen_plan.plan_digest.as_array(),
    );
    let binding = native::digest("parameter-update-file-holdout-binding");
    let store = LockedFileFinalHoldoutCasStoreV1::create(
        tempfile::tempfile().expect("actual independent holdout file"),
        binding,
    )
    .expect("original locked-file holdout store");
    let mut issuer = HoldoutFenceIssuerV1::resume(
        native::id("parameter-update-holdout-owner"),
        native::digest("parameter-update-holdout-authority"),
        /*minimum*/ None,
    )
    .expect("original holdout fence issuer");
    let fence = issuer
        .issue(native::digest("parameter-update-holdout-lease"))
        .expect("original exclusive writer fence");
    let owner = FencedFinalHoldoutOwnerV1::initialize(store, binding, fence)
        .expect("original durable holdout owner");
    let mut runner = ProductEvaluationRunnerV1::new(owner);
    let initial = runner.holdout_state_digest();
    let mut provider = NumericHoldout {
        frozen_plan_digest: plan.product_plan().frozen_plan.plan_digest,
        releases: 0,
    };
    let temporal = runner
        .evaluate_artifact_temporal_comparison(
            &plan,
            &candidate_temporal,
            &baseline_temporal,
            pair,
            &mut provider,
        )
        .expect("actual fitted OPE intervals and original private receipt seal");
    assert_eq!(provider.releases, 1);
    assert_ne!(runner.holdout_state_digest(), initial);
    assert_eq!(temporal.authority, AuthorityPosture::DENY_ALL);
    assert!(temporal.metrics[0].candidate.lower > temporal.metrics[0].baseline.upper);
    let bundle = runner
        .qualification_bundle(
            &temporal,
            &ProductQualificationContextV1 {
                generator: fixture.signing.principals[0].clone(),
                evaluator: fixture.signing.principals[2].clone(),
                retention_receipt_digests: Vec::new(),
                unlearning_receipt_digest: Digest32::ZERO,
            },
        )
        .expect("original bundle derived from the actual sealed temporal receipt");
    let metric_roles = plan.product_plan().metric_roles.clone();
    let evaluator_bundle = fixture.signing.sign(
        LearningEvidenceRoleV1::Evaluator,
        &evaluation_signing_payload_v2(&bundle, &metric_roles)
            .expect("original exact independent evaluation signing payload"),
    );
    EvaluatedUpdate {
        admission: CandidateEvaluationAdmissionV1 {
            bundle,
            metric_roles,
            evidence: SignedEvaluationEvidenceV1 {
                generator_plan,
                evaluator_bundle,
            },
        },
        temporal,
    }
}
