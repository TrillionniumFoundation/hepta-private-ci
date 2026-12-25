use super::*;
use crate::encode_cell_head_policy_v1;
use codex_hepta_intelligence_eval::*;
use pretty_assertions::assert_eq;

#[path = "cell_head_holdout_test_support.rs"]
mod support;
use crate::cell_head_evaluation_test_support::*;
use support::*;

#[test]
fn file_owner_consumes_then_real_artifact_forwards_drive_existing_estimator() -> TestResult {
    let candidate = encode_cell_head_policy_v1(&policy(
        [Q, 0, 0, 0],
        /*uncertainty*/ 0,
        /*margin*/ 0,
    )?);
    let baseline = encode_cell_head_policy_v1(&policy(
        [0, 0, Q, 0],
        /*uncertainty*/ 0,
        /*margin*/ 0,
    )?);
    let artifacts = pair(&candidate, &baseline)?;
    let observed = cohort()?;
    let mut provider =
        CellHeadArtifactHoldoutProviderV1::new(observed, digest("test-rust-runtime"))?;
    let (plan, candidate_plan, baseline_plan) = plans(&mut provider, artifacts)?;
    let mut runner = runner()?;
    let before = runner.holdout_state_digest();
    let result = runner.evaluate_artifact_temporal_comparison(
        &plan,
        &candidate_plan,
        &baseline_plan,
        artifacts,
        &mut provider,
    )?;
    assert_ne!(before, runner.holdout_state_digest());
    assert_eq!(provider.forward_counts(), (4, 4));
    assert_eq!(
        (
            result.candidate.estimate.point.ips,
            result.baseline.estimate.point.ips
        ),
        (FixedQ32::ONE, FixedQ32::ZERO)
    );
    assert!(
        provider
            .last_execution()
            .iter()
            .all(|row| row.candidate_action == id("a") && row.baseline_action == id("b"))
    );
    let replay = runner.evaluate_artifact_temporal_comparison(
        &plan,
        &candidate_plan,
        &baseline_plan,
        artifacts,
        &mut provider,
    )?;
    assert_eq!(
        replay.holdout.disposition,
        HoldoutUseDispositionV1::IdempotentReplay
    );
    assert_eq!(provider.forward_counts(), (8, 8));
    assert_eq!(result.candidate, replay.candidate);
    assert_eq!(result.baseline, replay.baseline);
    Ok(())
}

#[test]
fn corrupted_model_is_rejected_after_consumption_without_any_head_call() -> TestResult {
    let mut candidate = encode_cell_head_policy_v1(&policy(
        [Q, 0, 0, 0],
        /*uncertainty*/ 0,
        /*margin*/ 0,
    )?);
    let baseline = candidate.clone();
    let last = candidate.len() - 1;
    candidate[last] ^= 1;
    let artifacts = pair(&candidate, &baseline)?;
    let mut provider =
        CellHeadArtifactHoldoutProviderV1::new(cohort()?, digest("test-rust-runtime"))?;
    let (plan, candidate_plan, baseline_plan) = plans(&mut provider, artifacts)?;
    let mut runner = runner()?;
    let before = runner.holdout_state_digest();
    let result = runner.evaluate_artifact_temporal_comparison(
        &plan,
        &candidate_plan,
        &baseline_plan,
        artifacts,
        &mut provider,
    );
    assert!(matches!(
        result,
        Err(ProductEvaluationError::Provider(
            ProductProviderErrorV1::Rejected
        ))
    ));
    assert_ne!(before, runner.holdout_state_digest());
    assert_eq!(provider.forward_counts(), (0, 0));
    assert!(provider.last_execution().is_empty());
    Ok(())
}

#[test]
fn missing_behavior_support_is_not_invented_for_real_abstention() -> TestResult {
    let candidate = encode_cell_head_policy_v1(&policy(
        [Q, 0, Q, 0],
        /*uncertainty*/ 0,
        /*margin*/ 0,
    )?);
    let baseline = encode_cell_head_policy_v1(&policy(
        [0, 0, Q, 0],
        /*uncertainty*/ 0,
        /*margin*/ 0,
    )?);
    let artifacts = pair(&candidate, &baseline)?;
    let mut provider =
        CellHeadArtifactHoldoutProviderV1::new(cohort()?, digest("test-rust-runtime"))?;
    let (plan, candidate_plan, baseline_plan) = plans(&mut provider, artifacts)?;
    let result = runner()?.evaluate_artifact_temporal_comparison(
        &plan,
        &candidate_plan,
        &baseline_plan,
        artifacts,
        &mut provider,
    );
    assert!(matches!(
        result,
        Err(ProductEvaluationError::Temporal(
            TemporalEvaluationError::Confidence(ClusterConfidenceError::Ope(
                OpeError::UnsupportedAction
            ))
        ))
    ));
    assert_eq!(provider.forward_counts(), (4, 4));
    assert!(
        provider
            .last_execution()
            .iter()
            .all(|row| row.candidate_action == id("abstain"))
    );
    Ok(())
}

#[test]
fn future_features_and_incomplete_behavior_distribution_are_rejected() -> TestResult {
    let mut future = cohort()?;
    future.features[0].available_at = 21;
    assert!(matches!(
        CellHeadArtifactHoldoutProviderV1::new(future, digest("test-rust-runtime")),
        Err(ProductProviderErrorV1::Rejected)
    ));
    let mut unknown = cohort()?;
    unknown.observations[0].actions.pop();
    assert!(matches!(
        CellHeadArtifactHoldoutProviderV1::new(unknown, digest("test-rust-runtime")),
        Err(ProductProviderErrorV1::Rejected)
    ));
    let original = cohort()?;
    let mut reversed = original.clone();
    reversed.targets.reverse();
    reversed.observations.reverse();
    reversed.features.reverse();
    reversed.assignments.reverse();
    let first = CellHeadArtifactHoldoutProviderV1::new(original, digest("test-rust-runtime"))?
        .manifest_digest()?;
    let second = CellHeadArtifactHoldoutProviderV1::new(reversed, digest("test-rust-runtime"))?
        .manifest_digest()?;
    assert_eq!(first, second);
    Ok(())
}
