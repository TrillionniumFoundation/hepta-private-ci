//! Product composition fixtures, not independently collected scientific data.
use super::*;
use crate::DoublyRobustActionMassV1;
use crate::DoublyRobustPolicySourceV1;
use crate::DoublyRobustStructuralZeroV1;
use crate::EvaluationPolicySideV1;
use crate::TemporalNuisanceContractV1;
use pretty_assertions::assert_eq;

#[test]
fn frozen_structural_pair_reuses_one_receipt_and_rejects_released_source_changes() {
    for mutation in 0..3 {
        let mut f = fixture();
        let inputs = f.provider.inputs.as_mut().expect("fixture source");
        for target in &mut inputs.targets {
            target.actions.push(id("abstain"));
        }
        for row in inputs
            .candidate_observations
            .iter_mut()
            .chain(&mut inputs.baseline_observations)
        {
            row.actions.push(OpeAction {
                action_id: id("abstain"),
                behavior_probability: ProbabilityQ32::ZERO,
                evaluation_probability: ProbabilityQ32::ZERO,
                predicted_outcome: FixedQ32::ONE,
            });
        }
        inputs.current_policy_sources = inputs
            .candidate_observations
            .iter()
            .zip(&inputs.baseline_observations)
            .map(|(c, b)| DoublyRobustPolicySourceV1 {
                decision_id: c.decision_id.clone(),
                original_source_digest: digest(c.decision_id.as_str()),
                complete_candidates: true,
                actions: c
                    .actions
                    .iter()
                    .zip(&b.actions)
                    .map(|(c, b)| DoublyRobustActionMassV1 {
                        action_id: c.action_id.clone(),
                        behavior: c.behavior_probability,
                        baseline: b.evaluation_probability,
                        candidate: c.evaluation_probability,
                    })
                    .collect(),
            })
            .collect();
        let source = DoublyRobustStructuralZeroV1::freeze(&inputs.current_policy_sources)
            .expect("complete pair");
        f.candidate_plan.nuisance = TemporalNuisanceContractV1::DoublyRobustStructuralZeroV1 {
            source: source.clone(),
            side: EvaluationPolicySideV1::Candidate,
        };
        f.baseline_plan.nuisance = TemporalNuisanceContractV1::DoublyRobustStructuralZeroV1 {
            source,
            side: EvaluationPolicySideV1::Baseline,
        };
        f.candidate_plan.plan_digest = f.candidate_plan.canonical_digest().expect("candidate plan");
        f.baseline_plan.plan_digest = f.baseline_plan.canonical_digest().expect("baseline plan");
        let frozen = freeze_product_evaluation_plan_v1(
            f.cross_fold,
            f.roles,
            f.sources,
            &f.candidate_plan,
            &f.baseline_plan,
        )
        .expect("precommitted pair");
        if mutation == 1 {
            for target in &mut inputs.targets {
                target.actions.pop();
            }
            for row in inputs
                .candidate_observations
                .iter_mut()
                .chain(&mut inputs.baseline_observations)
            {
                row.actions.pop();
            }
        } else if mutation == 2 {
            inputs.current_policy_sources[0].original_source_digest =
                digest("changed-current-source");
        }
        let owner = FencedFinalHoldoutOwnerV1::initialize(
            MemoryCas::default(),
            digest("holdout-binding"),
            HoldoutWriterFenceV1 {
                owner_id: id("evaluation-owner"),
                generation: 1,
                lease_digest: digest("lease-1"),
            },
        )
        .expect("fenced owner");
        let mut runner = ProductEvaluationRunnerV1::new(owner);
        let result = runner.evaluate_temporal_comparison(
            &frozen,
            &f.candidate_plan,
            &f.baseline_plan,
            &mut f.provider,
        );
        if mutation == 0 {
            let receipt = result.expect("complete original candidate set");
            assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
            assert!(!receipt.candidate.model_digest.is_zero());
            receipt
                .validate_integrity()
                .expect("sealed model and metrics");
        } else {
            assert!(result.is_err());
        }
        assert_eq!(f.provider.release_count, 1);
        let anchor = runner.holdout_anchor();
        assert_eq!(anchor.record_count, 1);
        assert!(
            runner
                .evaluate_temporal_comparison(
                    &frozen,
                    &f.candidate_plan,
                    &f.baseline_plan,
                    &mut f.provider
                )
                .is_err()
        );
        // An identical request may recover the same consumed receipt. This
        // provider has already released its source, so no new data is returned.
        assert_eq!(runner.holdout_anchor(), anchor);
        assert_eq!(f.provider.release_count, 2);
        assert!(f.provider.inputs.is_none());
    }
}
