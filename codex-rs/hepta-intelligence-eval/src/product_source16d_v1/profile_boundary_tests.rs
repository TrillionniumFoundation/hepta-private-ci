//! Persisted protocol identities stay separated even when the public frozen
//! cross-fold receipt and original evaluator are identical.

use super::*;
use pretty_assertions::assert_eq;

fn current_plan(test: &Harness) -> crate::ProductFrozenEvaluationPlanV1 {
    let sources = test
        .fixture
        .sources
        .iter()
        .map(|row| crate::ProductMetricSourceContractV1 {
            metric_id: row.metric_id.clone(),
            source: match row.source {
                ProductMetricSourceV1::Ips => crate::ProductMetricSourceV1::Ips,
                ProductMetricSourceV1::Snips => crate::ProductMetricSourceV1::Snips,
                ProductMetricSourceV1::DoublyRobust => crate::ProductMetricSourceV1::DoublyRobust,
            },
        })
        .collect();
    crate::freeze_product_evaluation_plan_v1(
        test.fixture.cross_fold.clone(),
        test.fixture.roles.clone(),
        sources,
        &test.fixture.candidate_plan,
        &test.fixture.baseline_plan,
    )
    .expect("Current plan from the same declared original cross-fold inputs")
}

#[test]
fn original_source_key_does_not_alias_current_cohort_plan_key() {
    let test = Harness::new();
    let current = current_plan(&test);
    assert_eq!(current.frozen_plan, test.frozen.frozen_plan);
    assert_eq!(current.metric_roles, test.frozen.metric_roles);
    assert_eq!(current.metric_contracts, test.frozen.metric_contracts);
    let original_key = crate::product_source16d_v1::product_evaluation_execution_key_v1(
        &test.frozen,
        digest("holdout-binding"),
        &test.context.evaluator,
    )
    .expect("original Source16d persisted identity");
    let current_key = crate::product_evaluation_execution_key_v1(
        &current,
        digest("holdout-binding"),
        &test.context.evaluator,
    )
    .expect("Current exact-cohort persisted identity");
    assert_eq!(original_key.plan_id, current_key.plan_id);
    assert_ne!(original_key.binding_digest, current_key.binding_digest);
    assert_eq!(test.executions.state, None);
    assert_eq!(
        (test.fixture.provider.release_count, test.attestor.calls),
        (0, 0)
    );
}

#[test]
fn current_readback_rejects_original_key_without_changing_legacy_completion() {
    let mut test = Harness::new();
    let current_plan = current_plan(&test);
    let mut original = test.run().expect("original Source16d signed completion");
    original.execution_evaluator = Some(test.context.evaluator.clone());
    let retained = test.executions.state.clone();
    let before = test.runner.holdout_anchor();
    let mut current = crate::ProductEvaluationRunnerV1::new(test.runner.holdout);
    let current_clock = || Ok(test.now);
    assert_eq!(
        current.readback_temporal_comparison(
            &crate::ProductEvaluationExecutionRequestV1 {
                plan: &current_plan,
                candidate_plan: &test.fixture.candidate_plan,
                baseline_plan: &test.fixture.baseline_plan,
                evaluator: &test.context.evaluator,
                verifier: &test.verifier,
                clock: &current_clock,
            },
            &mut test.executions,
        ),
        Err(crate::ProductEvaluationExecutionErrorV1::Store(
            StoreError::Conflict
        ))
    );
    assert_eq!(test.executions.state, retained);
    assert_eq!(current.holdout_anchor(), before);
    assert_eq!(
        (test.fixture.provider.release_count, test.attestor.calls),
        (1, 1)
    );
    drop(current);

    let owner = FencedFinalHoldoutOwnerV1::recover_source16d_v1(
        test.cas.clone(),
        digest("holdout-binding"),
        HoldoutWriterFenceV1 {
            owner_id: id("evaluation-owner"),
            generation: 2,
            lease_digest: digest("lease-2"),
        },
    )
    .expect("explicit original owner recovery with the retained CAS history");
    let mut source = ProductEvaluationRunnerV1::new(owner);
    let recovered_anchor = source.holdout_anchor();
    let source_clock = || Ok(test.now);
    assert_eq!(
        source.readback_temporal_comparison(
            &ProductEvaluationExecutionRequestV1 {
                plan: &test.frozen,
                candidate_plan: &test.fixture.candidate_plan,
                baseline_plan: &test.fixture.baseline_plan,
                evaluator: &test.context.evaluator,
                verifier: &test.verifier,
                clock: &source_clock,
            },
            &mut test.executions,
        ),
        Ok(original)
    );
    assert_eq!(test.executions.state, retained);
    assert_eq!(source.holdout_anchor(), recovered_anchor);
    assert_eq!(
        (test.fixture.provider.release_count, test.attestor.calls),
        (1, 1)
    );
}
