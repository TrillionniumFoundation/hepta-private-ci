//! Current owner regression conditions applied to the explicit strict profile.
use super::*;
use pretty_assertions::assert_eq;

#[test]
fn strict_product_runner_never_releases_holdout_before_fenced_consumption() {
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
            .evaluate_temporal_comparison_strict_support_v3(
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
fn strict_product_runner_rejects_substitution_of_frozen_final_cohort() {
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
        let result = runner.evaluate_temporal_comparison_strict_support_v3(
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
fn strict_product_runner_accepts_reordered_frozen_cohort() {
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
    let result = ProductEvaluationRunnerV1::new(owner)
        .evaluate_temporal_comparison_strict_support_v3(
            &frozen,
            &fixture.candidate_plan,
            &fixture.baseline_plan,
            &mut fixture.provider,
        );
    assert!(result.is_ok(), "{result:?}");
}

#[test]
fn strict_product_runner_rejects_changed_plans_before_consuming_or_releasing_holdout() {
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
            let invalid = runner.evaluate_temporal_comparison_strict_support_v3(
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

            let valid = runner.evaluate_temporal_comparison_strict_support_v3(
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
