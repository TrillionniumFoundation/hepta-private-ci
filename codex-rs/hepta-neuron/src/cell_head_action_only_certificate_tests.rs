use super::*;
use pretty_assertions::assert_eq;

fn cold_parameters(
    template: &CellHeadV1,
    weights: Vec<i64>,
    bias: Vec<i64>,
    threshold: i64,
) -> TestResult<CellHeadArtifactV1> {
    let digest = canonical_cell_head_digest_v1(
        template.cell_id(),
        template.generation(),
        template.encoder_digest(),
        template.input_width(),
        template.action_width(),
        &weights,
        &bias,
        threshold,
    );
    let artifact = CellHeadArtifactV1::from_head(CellHeadV1::new(
        template.cell_id().clone(),
        template.generation(),
        template.encoder_digest(),
        digest,
        template.input_width(),
        template.action_width(),
        weights,
        bias,
        threshold,
    )?);
    Ok(CellHeadArtifactV1::from_bytes(&artifact.to_bytes()?)?)
}

fn two_rows(head: &CellHeadV1) -> TestResult<Vec<CellHeadFitSampleV1>> {
    Ok(vec![
        sample(head, /*id*/ 30, [-Q, 0], vec![Q, 0])?,
        sample(head, /*id*/ 31, [Q, 0], vec![0, Q])?,
    ])
}

#[test]
fn same_cold_artifact_has_distinct_action_and_full_target_certificates() -> TestResult {
    let f = Fixture::new()?;
    let training = two_rows(f.parent.head())?;
    let stats = f.stats(&training)?;
    let mut plan = plan();
    plan.ridge = 2.0;
    let fit = stats.fit(f.parent.head(), &plan)?;
    let cold = CellHeadArtifactV1::from_bytes(&fit.artifact().to_bytes()?)?;
    let action = stats.certify_affine_gap(&cold, 2 * Q as u64)?;
    assert_eq!(
        (
            action.profile,
            action.context_digest,
            action.parent_head_digest,
            action.candidate_head_digest,
            action.statistics_digest,
            action.ridge_q24,
            action.training_rows,
            action.trained_outputs,
            action.residual_product_count,
            action.bound_square_count,
            action.authority
        ),
        (
            CELL_HEAD_ACTION_ONLY_CERTIFICATE_PROFILE_V1,
            stats.context_digest(),
            f.parent.head().head_digest(),
            cold.head().head_digest(),
            stats.digest(),
            2 * Q as u64,
            2,
            2,
            30,
            6,
            AuthorityPosture::DENY_ALL
        )
    );
    assert_eq!(
        (
            action.gap_upper_bound.mantissa(),
            action.gap_upper_bound.binary_exponent()
        ),
        (0, 0)
    );

    // An explicit synthetic FULL-target oracle: y_v = (Q/3)*x + Q/7.
    // This is a separate dataset, never a production substitute for missing labels.
    let mut full = training;
    for (row, sign) in full.iter_mut().zip([-1, 1]) {
        row.targets_q24.push(sign * (Q / 3) + Q / 7);
    }
    let full_stats = CellHeadRidgeStatisticsV1::from_samples(f.parent.head(), &full)?;
    let full_fit = full_stats.fit(f.parent.head(), &plan)?;
    assert_eq!(full_fit.artifact().to_bytes()?, cold.to_bytes()?);
    let full_zero = full_stats.certify_affine_gap(&cold, 2 * Q as u64)?;
    assert!(
        full_zero
            .gap_upper_bound
            .is_at_most(/*mantissa*/ 0, /*binary_exponent*/ 0)
    );
    assert_ne!(full_zero.profile, action.profile);
    assert_ne!(full_zero.statistics_digest, action.statistics_digest);
    assert_ne!(
        full_fit.receipt().plan_digest,
        fit.receipt().fit.plan_digest
    );
    assert_eq!(full_zero.trained_outputs, 3);

    // Change only the declared full-target oracle to y_v + x. For the same
    // bytes: true full-objective gap = 1 and conservative residual bound = 2.
    // The action-only objective still has exact gap zero. Fraction oracle in
    // qualification/cell_action_only_statistics_17dd supplies this closed form.
    for (row, shift) in full.iter_mut().zip([-Q, Q]) {
        row.targets_q24[2] += shift;
    }
    let different = CellHeadRidgeStatisticsV1::from_samples(f.parent.head(), &full)?;
    let full_gap = different.certify_affine_gap(&cold, 2 * Q as u64)?;
    assert_eq!(
        (
            full_gap.gap_upper_bound.mantissa(),
            full_gap.gap_upper_bound.binary_exponent()
        ),
        (1, 1)
    );
    assert_eq!(full_gap.candidate_head_digest, action.candidate_head_digest);
    assert_ne!(full_gap.statistics_digest, full_zero.statistics_digest);
    Ok(())
}

#[test]
fn exact_tick_bound_and_frozen_tail_checks_apply_to_real_cold_candidate_bytes() -> TestResult {
    let f = Fixture::new()?;
    let stats = f.stats(&two_rows(f.parent.head())?)?;
    let mut plan = plan();
    plan.ridge = 2.0;
    let fit = stats.fit(f.parent.head(), &plan)?;
    let head = fit.artifact().head();
    let mut weights = head.weights_q24().to_vec();
    weights[0] += 1;
    let tick = cold_parameters(
        head,
        weights,
        head.bias_q24().to_vec(),
        head.abstain_threshold_q24(),
    )?;
    let bound = stats
        .certify_affine_gap(&tick, 2 * Q as u64)?
        .gap_upper_bound;
    // H_xx=4 and one Q24 tick: exact affine gap=2^-46, residual bound=2^-45.
    assert_eq!((bound.mantissa(), bound.binary_exponent()), (1, -45));
    assert!(bound.is_at_most(/*mantissa*/ 1, /*binary_exponent*/ -45));
    assert!(!bound.is_at_most(/*mantissa*/ 1, /*binary_exponent*/ -46));

    enum Change {
        ValueWeight,
        ValueBias,
        Uncertainty,
        Threshold,
    }
    for change in [
        Change::ValueWeight,
        Change::ValueBias,
        Change::Uncertainty,
        Change::Threshold,
    ] {
        let mut weights = head.weights_q24().to_vec();
        let mut bias = head.bias_q24().to_vec();
        let mut threshold = head.abstain_threshold_q24();
        match change {
            Change::ValueWeight => weights[4] += 1,
            Change::ValueBias => bias[2] += 1,
            Change::Uncertainty => weights[6] += 1,
            Change::Threshold => threshold += 1,
        }
        let changed = cold_parameters(head, weights, bias, threshold)?;
        assert_eq!(
            stats.certify_affine_gap(&changed, 2 * Q as u64),
            Err(CellHeadRidgeError::Binding)
        );
    }
    assert_eq!(
        stats.certify_affine_gap(&f.parent, 2 * Q as u64),
        Err(CellHeadRidgeError::Binding)
    );
    assert_eq!(
        stats.certify_affine_gap(&tick, /*ridge_q24*/ 0),
        Err(CellHeadRidgeError::Plan)
    );
    Ok(())
}
