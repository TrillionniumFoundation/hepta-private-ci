use super::*;
use pretty_assertions::assert_eq;

#[test]
fn one_hot_fit_freezes_nonzero_readouts_and_cold_scores_only_actions() -> TestResult {
    let base = parent(
        /*width*/ 1,
        /*generation*/ 1,
        "cell:action-only",
        b"identity",
    )?;
    let weights = vec![0, 0, Q / 3, 3];
    let bias = vec![0, 0, Q / 7, Q / 2];
    let digest = canonical_cell_head_digest_v1(
        base.cell_id(),
        base.generation(),
        base.encoder_digest(),
        /*input_width*/ 1,
        /*action_width*/ 2,
        &weights,
        &bias,
        /*abstain_threshold_q24*/ Q,
    );
    let parent = CellHeadV1::new(
        base.cell_id().clone(),
        base.generation(),
        base.encoder_digest(),
        digest,
        /*input_width*/ 1,
        /*action_width*/ 2,
        weights,
        bias,
        /*abstain_threshold_q24*/ Q,
    )?;
    let training = vec![
        sample(&parent, "negative", vec![-Q], vec![Q, 0])?,
        sample(&parent, "positive", vec![Q], vec![0, Q])?,
    ];
    let mut plan = plan();
    plan.ridge = 2.0;
    assert!(matches!(
        fit_cell_head_ridge(&parent, &plan, &training),
        Err(CellHeadRidgeError::Samples)
    ));
    let fit = fit_cell_head_action_only_ridge(&parent, &plan, &training)?;
    let loaded = CellHeadArtifactV1::from_bytes(&fit.artifact().to_bytes()?)?.into_head();
    assert_eq!(
        (&loaded.weights_q24()[..2], &loaded.bias_q24()[..2]),
        ([-Q / 4, Q / 4].as_slice(), [Q / 4, Q / 4].as_slice())
    );
    assert_eq!(
        (
            &loaded.weights_q24()[2..],
            &loaded.bias_q24()[2..],
            loaded.abstain_threshold_q24()
        ),
        (
            &parent.weights_q24()[2..],
            &parent.bias_q24()[2..],
            parent.abstain_threshold_q24()
        )
    );
    let heldout = vec![
        sample(&loaded, "unseen-negative", vec![-Q / 2], vec![Q, 0])?,
        sample(&loaded, "unseen-positive", vec![Q / 2], vec![0, Q])?,
    ];
    let evaluation = fit.evaluate_holdout(&loaded, &heldout)?;
    assert_eq!(
        (
            evaluation.rows,
            evaluation.target_values,
            evaluation.squared_error_q48
        ),
        (2, 4, 13 * (Q as u128).pow(2) / 16)
    );
    assert_eq!(
        (fit.receipt().objective_profile, fit.receipt().fit.authority),
        (
            CELL_HEAD_ACTION_ONLY_RIDGE_PROFILE_V1,
            AuthorityPosture::DENY_ALL
        )
    );
    for (row, x) in heldout.iter().zip([-Q / 2, Q / 2]) {
        let before = parent.evaluate(&sample(&parent, "paired", vec![x], vec![Q, 0])?.features)?;
        let after = loaded.evaluate(&row.features)?;
        assert_eq!(
            (after.value_q24, after.uncertainty_q24, after.abstain),
            (before.value_q24, before.uncertainty_q24, before.abstain)
        );
    }
    // Only actual labels are scored; no zero/parent value or soft distribution
    // is silently treated as missing supervision.
    for targets in [vec![0, 0], vec![Q, Q], vec![Q / 2, Q / 2], vec![Q, 0, 0]] {
        let mut bad = training.clone();
        bad[1].targets_q24 = targets;
        assert!(matches!(
            fit_cell_head_action_only_ridge(&parent, &plan, &bad),
            Err(CellHeadRidgeError::Samples)
        ));
    }
    let replayed = vec![sample(
        &loaded,
        "renamed-training-input",
        vec![Q],
        vec![0, Q],
    )?];
    assert_eq!(
        fit.evaluate_holdout(&loaded, &replayed),
        Err(CellHeadRidgeError::SplitOverlap)
    );
    Ok(())
}
