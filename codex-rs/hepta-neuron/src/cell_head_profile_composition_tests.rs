//! A numerical artifact does not carry the objective that trained it.
//! These synthetic labels exercise the real combined APIs, not source consent.

use super::*;
use pretty_assertions::assert_eq;

#[test]
fn action_only_artifact_does_not_turn_legacy_statistics_into_an_action_only_certificate()
-> TestResult {
    let parent = parent(
        /*width*/ 1,
        /*generation*/ 1,
        "cell:profile-composition",
        b"identity",
    )?;
    let training = vec![
        sample(&parent, "negative", vec![-Q], vec![Q])?,
        sample(&parent, "positive", vec![Q], vec![Q])?,
    ];
    let mut plan = plan();
    plan.ridge = 2.0;
    let action_fit = fit_cell_head_action_only_ridge(&parent, &plan, &training)?;
    assert_eq!(
        CellHeadRidgeStatisticsV1::from_samples(&parent, &training),
        Err(CellHeadRidgeError::Samples)
    );

    // These are two explicit, different all-channel target datasets. Production
    // must not invent either value target when it only observed a teacher action.
    let mut zero_value_targets = training;
    for row in &mut zero_value_targets {
        row.targets_q24.push(0);
    }
    let zero_statistics = CellHeadRidgeStatisticsV1::from_samples(&parent, &zero_value_targets)?;
    let all_channel_fit = zero_statistics.fit(&parent, &plan)?;
    let bytes = action_fit.artifact().to_bytes()?;
    assert_eq!(bytes, all_channel_fit.artifact().to_bytes()?);
    assert_ne!(
        action_fit.receipt().fit.training_digest,
        all_channel_fit.receipt().training_digest
    );
    assert_ne!(
        action_fit.receipt().fit.plan_digest,
        all_channel_fit.receipt().plan_digest
    );

    // A caller can cold-load the same artifact and submit it to the old
    // certificate. This is a valid bound for that certificate's old objective,
    // not an ActionOnly certificate or a proof of useful work.
    let candidate = CellHeadArtifactV1::from_bytes(&bytes)?;
    let zero_bound = zero_statistics.certify_affine_gap(&candidate, 2 * Q as u64)?;
    assert_eq!(
        (
            zero_bound.profile,
            zero_bound.parent_head_digest,
            zero_bound.candidate_head_digest,
            zero_bound.statistics_digest,
            zero_bound.ridge_q24,
            zero_bound.training_rows,
            zero_bound.trained_outputs,
            zero_bound.authority,
        ),
        (
            CELL_HEAD_RIDGE_CERTIFICATE_PROFILE_V1,
            parent.head_digest(),
            candidate.head().head_digest(),
            zero_statistics.digest(),
            2 * Q as u64,
            2,
            parent.action_width() + 1,
            AuthorityPosture::DENY_ALL,
        )
    );
    assert!(
        zero_bound
            .gap_upper_bound
            .is_at_most(/*mantissa*/ 0, /*binary_exponent*/ 0)
    );
    assert_ne!(zero_bound.profile, action_fit.receipt().objective_profile);

    let mut varying_value_targets = zero_value_targets;
    for (row, value) in varying_value_targets.iter_mut().zip([-Q, Q]) {
        row.targets_q24[1] = value;
    }
    let varying_statistics =
        CellHeadRidgeStatisticsV1::from_samples(&parent, &varying_value_targets)?;
    let varying_bound = varying_statistics.certify_affine_gap(&candidate, 2 * Q as u64)?;
    assert_ne!(
        varying_bound.statistics_digest,
        zero_bound.statistics_digest
    );
    assert_eq!(
        varying_bound.candidate_head_digest,
        zero_bound.candidate_head_digest
    );
    assert_eq!(
        varying_bound.profile,
        CELL_HEAD_RIDGE_CERTIFICATE_PROFILE_V1
    );
    assert_eq!(varying_bound.trained_outputs, parent.action_width() + 1);
    assert_eq!(varying_bound.authority, AuthorityPosture::DENY_ALL);
    assert!(
        !varying_bound
            .gap_upper_bound
            .is_at_most(/*mantissa*/ 0, /*binary_exponent*/ 0)
    );
    assert_eq!(candidate.to_bytes()?, bytes);
    Ok(())
}
