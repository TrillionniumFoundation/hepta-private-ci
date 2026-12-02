use super::certificate::cold_parameters;
use super::certificate::two_rows;
use super::*;
use pretty_assertions::assert_eq;

#[test]
fn native_q24_integer_feature_replay_has_exact_zero_extra_allowance() -> TestResult {
    let f = Fixture::new()?;
    let training = two_rows(f.parent.head())?;
    let stats = f.stats(&training)?;
    let mut plan = plan();
    plan.ridge = 2.0;
    let fit = stats.fit(f.parent.head(), &plan)?;
    let cold = CellHeadArtifactV1::from_bytes(&fit.artifact().to_bytes()?)?;
    let batches = two_rows(cold.head())?
        .into_iter()
        .map(|s| s.features)
        .collect::<Vec<_>>();
    let certificate = stats.certify_native_gap(&cold, 2 * Q as u64, &training, &batches)?;
    assert_eq!(
        (
            certificate.profile,
            certificate.native_squared_error_q48,
            certificate.candidate_loss_increase_q96,
            certificate.comparator_rounding_allowance_q96,
            certificate.native_head_evaluations,
            certificate.moment_products,
            certificate.affine_replay_products,
            certificate.authority
        ),
        (
            CELL_HEAD_ACTION_ONLY_NATIVE_CERTIFICATE_PROFILE_V1,
            (Q as u128).pow(2) / 2,
            0,
            0,
            2,
            30,
            8,
            AuthorityPosture::DENY_ALL
        ),
    );
    assert!(certificate.native_gap_upper_bound.is_at_most(0, 0));
    assert_eq!(certificate.affine.statistics_digest, stats.digest());
    assert!(!certificate.native_replay_digest.is_zero());
    Ok(())
}

#[test]
fn native_q24_replay_exposes_sub_lsb_loss_and_action_tie() -> TestResult {
    let f = Fixture::new()?;
    let training = vec![sample(f.parent.head(), 60, [1, 0], vec![0, Q])?];
    let stats = f.stats(&training)?;
    let fitted = stats.fit(f.parent.head(), &plan())?;
    let template = fitted.artifact().head();
    let mut weights = template.weights_q24().to_vec();
    weights[..4].copy_from_slice(&[-1, 0, 1, 0]);
    let mut bias = template.bias_q24().to_vec();
    bias[..2].fill(0);
    let candidate = cold_parameters(template, weights, bias, template.abstain_threshold_q24())?;
    let batch = sample(candidate.head(), 60, [1, 0], vec![0, Q])?.features;
    let output = candidate.head().evaluate(&batch)?;
    // Exact affine accumulators are [-1,+1]. Actual logits collapse to a tie;
    // no chosen-action accuracy claim follows from a small objective allowance.
    assert_eq!(output.action_logits_q24.as_ref(), &[0, 0]);
    let certificate = stats.certify_native_gap(&candidate, 4 * Q as u64, &training, &[batch])?;
    let q = Q as u128;
    assert_eq!(
        (
            certificate.native_squared_error_q48,
            certificate.affine_squared_error_q96,
            certificate.candidate_loss_increase_q96,
            certificate.comparator_rounding_allowance_q96
        ),
        (
            q * q,
            q.pow(4) - 2 * q * q + 2,
            2 * q * q - 2,
            34 * (q - 1) * q * q + 2 * (q - 1) * (q - 1)
        ),
    );
    assert!(certificate.affine.gap_upper_bound.is_at_most(
        certificate.native_gap_upper_bound.mantissa(),
        certificate.native_gap_upper_bound.binary_exponent(),
    ));
    Ok(())
}

#[test]
fn native_q24_replay_rejects_altered_rows_wrong_generation_and_changed_features() -> TestResult {
    let f = Fixture::new()?;
    let training = two_rows(f.parent.head())?;
    let stats = f.stats(&training)?;
    let before = stats.clone();
    let fit = stats.fit(f.parent.head(), &plan())?;
    let candidate = fit.artifact();
    let batches = two_rows(candidate.head())?
        .into_iter()
        .map(|s| s.features)
        .collect::<Vec<_>>();
    let mut changed = training.clone();
    changed[0].source_digest = Digest32::of_bytes(b"different-source-assertion");
    assert!(matches!(
        stats.certify_native_gap(candidate, Q as u64, &changed, &batches),
        Err(CellHeadRidgeError::Binding)
    ));
    changed = training.clone();
    changed[0].targets_q24 = vec![0, Q];
    assert!(matches!(
        stats.certify_native_gap(candidate, Q as u64, &changed, &batches),
        Err(CellHeadRidgeError::Binding)
    ));
    let old_batches = training
        .iter()
        .map(|s| s.features.clone())
        .collect::<Vec<_>>();
    assert!(matches!(
        stats.certify_native_gap(candidate, Q as u64, &training, &old_batches),
        Err(CellHeadRidgeError::Head(CellHeadError::GenerationMismatch))
    ));
    let mut wrong = batches.clone();
    wrong[0] = sample(candidate.head(), 30, [0, 0], vec![Q, 0])?.features;
    assert!(matches!(
        stats.certify_native_gap(candidate, Q as u64, &training, &wrong),
        Err(CellHeadRidgeError::Binding)
    ));
    assert!(matches!(
        stats.certify_native_gap(candidate, Q as u64, &training, &[]),
        Err(CellHeadRidgeError::Samples)
    ));
    let mut changed_bias = candidate.head().bias_q24().to_vec();
    changed_bias[2] += 1;
    let tail_changed = cold_parameters(
        candidate.head(),
        candidate.head().weights_q24().to_vec(),
        changed_bias,
        candidate.head().abstain_threshold_q24(),
    )?;
    assert!(matches!(
        stats.certify_native_gap(&tail_changed, Q as u64, &training, &batches),
        Err(CellHeadRidgeError::Binding)
    ));
    assert_eq!(stats, before);
    Ok(())
}

#[test]
fn native_q24_replay_rejects_an_affine_certifiable_output_range_failure() -> TestResult {
    let f = Fixture::new()?;
    let training = vec![sample(f.parent.head(), 71, [Q, 0], vec![Q, 0])?];
    let stats = f.stats(&training)?;
    let fit = stats.fit(f.parent.head(), &plan())?;
    let template = fit.artifact().head();
    let mut weights = template.weights_q24().to_vec();
    let mut bias = template.bias_q24().to_vec();
    weights[0] = MAX_CELL_HEAD_Q24_V1;
    bias[0] = MAX_CELL_HEAD_Q24_V1;
    let candidate = cold_parameters(template, weights, bias, template.abstain_threshold_q24())?;
    stats.certify_affine_gap(&candidate, Q as u64)?;
    let batch = sample(candidate.head(), 71, [Q, 0], vec![Q, 0])?.features;
    assert!(matches!(
        stats.certify_native_gap(&candidate, Q as u64, &training, &[batch]),
        Err(CellHeadRidgeError::Head(
            CellHeadError::OutputRangeViolation
        ))
    ));
    Ok(())
}
