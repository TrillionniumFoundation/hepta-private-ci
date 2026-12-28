use pretty_assertions::assert_eq;

use super::*;

enum Prior {
    Zero,
    Nonzero,
}

fn dual_parent(width: usize, actions: usize, prior: Prior) -> TestResult<CellHeadV1> {
    let cell = StableId::new("cell:dual-profile")?;
    let generation = Generation::new(3)?;
    let encoder = Digest32::of_bytes(b"identity:dual-profile");
    let mut weights = vec![0; width * (actions + 2)];
    let mut bias = vec![0; actions + 2];
    if matches!(prior, Prior::Nonzero) {
        for row in 0..actions {
            weights[row * width] = (row as i64 + 1) * Q / 32;
            weights[(row + 1) * width - 1] += Q / 64;
            bias[row] = (row as i64 + 1) * Q / 32;
        }
    }
    weights[actions * width] = Q / 8;
    weights[(actions + 2) * width - 1] = Q / 16;
    bias[actions] = Q / 16;
    bias[actions + 1] = Q / 2;
    let digest = canonical_cell_head_digest_v1(
        &cell, generation, encoder, width, actions, &weights, &bias, Q,
    );
    Ok(CellHeadV1::new(
        cell, generation, encoder, digest, width, actions, weights, bias, Q,
    )?)
}

fn training(head: &CellHeadV1, rows: usize) -> TestResult<Vec<CellHeadFitSampleV1>> {
    (0..rows)
        .map(|i| {
            let values = (0..head.input_width())
                .map(|j| (((i * 13 + j * 7 + i * j) % 17) as i64 - 8) * (Q / 64))
                .collect();
            let mut targets = vec![0; head.action_width()];
            targets[i % head.action_width()] = Q;
            sample(head, &format!("dual-training-{i}"), values, targets)
        })
        .collect()
}

fn dual_plan() -> CellHeadRidgePlanV1 {
    CellHeadRidgePlanV1 {
        ridge: 2.0,
        ..plan()
    }
}

fn frozen_rows_equal(parent: &CellHeadV1, fitted: &CellHeadV1) {
    let first = parent.action_width() * parent.input_width();
    assert_eq!(
        &parent.weights_q24()[first..],
        &fitted.weights_q24()[first..]
    );
    assert_eq!(
        &parent.bias_q24()[parent.action_width()..],
        &fitted.bias_q24()[parent.action_width()..]
    );
    assert_eq!(
        parent.abstain_threshold_q24(),
        fitted.abstain_threshold_q24()
    );
}

#[test]
fn dual_1024_features_matches_closed_form_and_cold_loads() -> TestResult {
    let parent = dual_parent(/*width*/ 1024, /*actions*/ 2, Prior::Zero)?;
    let original = parent.clone();
    let mut left = vec![0; 1024];
    left[0] = -Q;
    left[1023] = -Q;
    let right = left.iter().map(|x| -*x).collect();
    let samples = vec![
        sample(&parent, "negative", left, vec![Q, 0])?,
        sample(&parent, "positive", right, vec![0, Q])?,
    ];
    let fit = fit_cell_head_action_only_dual_ridge(&parent, &dual_plan(), &samples)?;
    let loaded = CellHeadArtifactV1::from_bytes(&fit.artifact().to_bytes()?)?.into_head();
    assert_eq!(&loaded, fit.artifact().head());
    assert_eq!(parent, original);
    assert_eq!(loaded.generation(), parent.generation().next()?);
    let sixth = (Q as f64 / 6.0).round() as i64;
    assert_eq!(
        (loaded.weights_q24()[0], loaded.weights_q24()[1023]),
        (-sixth, -sixth)
    );
    assert_eq!(
        (loaded.weights_q24()[1024], loaded.weights_q24()[2047]),
        (sixth, sixth)
    );
    assert!(loaded.weights_q24()[1..1023].iter().all(|x| *x == 0));
    assert!(loaded.weights_q24()[1025..2047].iter().all(|x| *x == 0));
    assert_eq!(&loaded.bias_q24()[..2], &[Q / 4, Q / 4]);
    frozen_rows_equal(&parent, &loaded);
    let receipt = fit.receipt();
    assert_eq!((receipt.dual_system_width, receipt.input_width), (2, 1024));
    assert_eq!(
        receipt.objective_profile,
        CELL_HEAD_DUAL_ACTION_ONLY_RIDGE_PROFILE_V1
    );
    assert_eq!(receipt.fit.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(
        fit_cell_head_action_only_ridge(&parent, &dual_plan(), &samples).map(|_| ()),
        Err(CellHeadRidgeError::Plan)
    );
    let fresh = sample(&loaded, "fresh-quarter", vec![Q / 4; 1024], vec![0, Q])?;
    let evaluation = fit.evaluate_holdout(&loaded, &[fresh])?;
    assert_eq!((evaluation.rows, evaluation.target_values), (1, 2));
    assert_eq!(evaluation.authority, AuthorityPosture::DENY_ALL);
    Ok(())
}

#[test]
fn dual_matches_independent_primal_form_with_nonzero_parent_and_bias() -> TestResult {
    for width in [1, 7, 32, 64] {
        let parent = dual_parent(width, /*actions*/ 3, Prior::Nonzero)?;
        let samples = training(&parent, /*rows*/ 8)?;
        for ridge in [2.0, 10.0] {
            let plan = CellHeadRidgePlanV1 {
                ridge,
                ..dual_plan()
            };
            let dual = fit_cell_head_action_only_dual_ridge(&parent, &plan, &samples)?;
            let primal = fit_cell_head_action_only_ridge(&parent, &plan, &samples)?;
            let a = dual.artifact().head();
            let b = primal.artifact().head();
            for (x, y) in a
                .weights_q24()
                .iter()
                .chain(a.bias_q24())
                .zip(b.weights_q24().iter().chain(b.bias_q24()))
            {
                assert!(
                    (x - y).abs() <= 1,
                    "width={width}, ridge={ridge}, dual={x}, primal={y}"
                );
            }
            frozen_rows_equal(&parent, a);
            assert_ne!(
                dual.receipt().fit.training_digest,
                primal.receipt().fit.training_digest
            );
            assert_ne!(
                dual.receipt().fit.plan_digest,
                primal.receipt().fit.plan_digest
            );
            assert_eq!(dual.receipt().fit.training_rows, 8);
        }
    }
    Ok(())
}

#[test]
fn dual_admits_bounded_high_dimension_and_all_action_rows() -> TestResult {
    for (width, actions) in [(65, 2), (1024, 6), (4096, 16)] {
        let parent = dual_parent(width, actions, Prior::Zero)?;
        let samples = training(&parent, actions)?;
        let fit = fit_cell_head_action_only_dual_ridge(&parent, &dual_plan(), &samples)?;
        let loaded = CellHeadArtifactV1::from_bytes(&fit.artifact().to_bytes()?)?.into_head();
        assert_eq!(loaded.input_width(), width);
        assert_eq!(loaded.action_width(), actions);
        frozen_rows_equal(&parent, &loaded);
        let mut targets = vec![0; actions];
        targets[actions - 1] = Q;
        let fresh = sample(
            &loaded,
            "high-dimensional-fresh",
            vec![Q / 128; width],
            targets,
        )?;
        let output = loaded.evaluate(&fresh.features)?;
        assert_eq!(output.action_logits_q24.len(), actions);
        assert_eq!(
            fit.evaluate_holdout(&loaded, &[fresh])?.target_values,
            actions
        );
        assert_eq!(
            fit_cell_head_action_only_ridge(&parent, &dual_plan(), &samples).map(|_| ()),
            Err(CellHeadRidgeError::Plan)
        );
    }
    Ok(())
}

#[test]
fn dual_budget_bounds_are_checked_before_solver_allocation() -> TestResult {
    let parent = dual_parent(/*width*/ 1024, /*actions*/ 6, Prior::Nonzero)?;
    let samples = training(&parent, /*rows*/ 8)?;
    let initial = fit_cell_head_action_only_dual_ridge(&parent, &dual_plan(), &samples)?;
    let receipt = initial.receipt();
    let exact = CellHeadRidgePlanV1 {
        maximum_solver_payload_bytes: receipt.fit.solver_payload_bytes_bound,
        maximum_solver_multiply_adds: receipt.fit.solver_multiply_adds,
        ..dual_plan()
    };
    let fit = fit_cell_head_action_only_dual_ridge(&parent, &exact, &samples)?;
    assert_eq!(fit.artifact(), initial.artifact());
    let bytes_short = CellHeadRidgePlanV1 {
        maximum_solver_payload_bytes: exact.maximum_solver_payload_bytes - 1,
        ..exact
    };
    let terms_short = CellHeadRidgePlanV1 {
        maximum_solver_multiply_adds: exact.maximum_solver_multiply_adds - 1,
        ..exact
    };
    for limited in [&bytes_short, &terms_short] {
        assert_eq!(
            fit_cell_head_action_only_dual_ridge(&parent, limited, &samples).map(|_| ()),
            Err(CellHeadRidgeError::Budget)
        );
    }
    Ok(())
}

#[test]
fn dual_rejects_invalid_plan_labels_identity_and_generation() -> TestResult {
    let parent = dual_parent(/*width*/ 65, /*actions*/ 2, Prior::Zero)?;
    let samples = training(&parent, /*rows*/ 4)?;
    for ridge in [0.0, -1.0, f64::NAN, f64::INFINITY, 1_000_001.0] {
        let invalid = CellHeadRidgePlanV1 {
            ridge,
            ..dual_plan()
        };
        assert_eq!(
            fit_cell_head_action_only_dual_ridge(&parent, &invalid, &samples).map(|_| ()),
            Err(CellHeadRidgeError::Plan)
        );
    }
    for maximum_parameter_delta_q24 in [-1, 16 * Q + 1] {
        let invalid = CellHeadRidgePlanV1 {
            maximum_parameter_delta_q24,
            ..dual_plan()
        };
        assert_eq!(
            fit_cell_head_action_only_dual_ridge(&parent, &invalid, &samples).map(|_| ()),
            Err(CellHeadRidgeError::Plan)
        );
    }
    let no_change = CellHeadRidgePlanV1 {
        maximum_parameter_delta_q24: 0,
        ..dual_plan()
    };
    assert_eq!(
        fit_cell_head_action_only_dual_ridge(&parent, &no_change, &samples).map(|_| ()),
        Err(CellHeadRidgeError::Delta)
    );
    assert_eq!(
        fit_cell_head_action_only_dual_ridge(&parent, &dual_plan(), &[]).map(|_| ()),
        Err(CellHeadRidgeError::Samples)
    );
    for bad_labels in [vec![Q, Q], vec![Q / 2, Q / 2], vec![Q, 0, 0], vec![-Q, 0]] {
        let mut invalid = samples.clone();
        invalid[0].targets_q24 = bad_labels;
        assert_eq!(
            fit_cell_head_action_only_dual_ridge(&parent, &dual_plan(), &invalid).map(|_| ()),
            Err(CellHeadRidgeError::Samples)
        );
    }
    let duplicate = vec![samples[0].clone(), samples[0].clone()];
    assert_eq!(
        fit_cell_head_action_only_dual_ridge(&parent, &dual_plan(), &duplicate).map(|_| ()),
        Err(CellHeadRidgeError::Samples)
    );
    let fit = fit_cell_head_action_only_dual_ridge(&parent, &dual_plan(), &samples)?;
    assert_eq!(
        fit_cell_head_action_only_dual_ridge(fit.artifact().head(), &dual_plan(), &samples)
            .map(|_| ()),
        Err(CellHeadRidgeError::Binding)
    );
    Ok(())
}

#[test]
fn dual_holdout_rejects_renamed_training_input_and_wrong_binding() -> TestResult {
    let parent = dual_parent(/*width*/ 65, /*actions*/ 2, Prior::Zero)?;
    let training = training(&parent, /*rows*/ 4)?;
    let fit = fit_cell_head_action_only_dual_ridge(&parent, &dual_plan(), &training)?;
    let loaded = fit.artifact().head();
    let renamed = sample(
        loaded,
        "renamed-training",
        training[0].features.feature_vector_q24().to_vec(),
        training[0].targets_q24.clone(),
    )?;
    assert_eq!(
        fit.evaluate_holdout(loaded, &[renamed]).map(|_| ()),
        Err(CellHeadRidgeError::SplitOverlap)
    );
    assert_eq!(
        fit.evaluate_holdout(loaded, &training).map(|_| ()),
        Err(CellHeadRidgeError::Binding)
    );
    assert_eq!(
        fit.evaluate_holdout(&parent, &training).map(|_| ()),
        Err(CellHeadRidgeError::Binding)
    );
    Ok(())
}

#[test]
fn dual_exact_parent_residual_zero_preserves_parameters() -> TestResult {
    let base = dual_parent(/*width*/ 1024, /*actions*/ 2, Prior::Zero)?;
    let weights = base.weights_q24().to_vec();
    let mut bias = base.bias_q24().to_vec();
    bias[0] = Q;
    let digest = canonical_cell_head_digest_v1(
        base.cell_id(),
        base.generation(),
        base.encoder_digest(),
        1024,
        2,
        &weights,
        &bias,
        Q,
    );
    let parent = CellHeadV1::new(
        base.cell_id().clone(),
        base.generation(),
        base.encoder_digest(),
        digest,
        1024,
        2,
        weights,
        bias,
        Q,
    )?;
    let mut samples = training(&parent, /*rows*/ 4)?;
    for row in &mut samples {
        row.targets_q24 = vec![Q, 0];
    }
    let fit = fit_cell_head_action_only_dual_ridge(&parent, &dual_plan(), &samples)?;
    assert_eq!(fit.artifact().head().weights_q24(), parent.weights_q24());
    assert_eq!(fit.artifact().head().bias_q24(), parent.bias_q24());
    assert_eq!(fit.receipt().fit.maximum_parameter_delta_q24, 0);
    assert_ne!(fit.artifact().head().head_digest(), parent.head_digest());
    Ok(())
}

#[test]
fn dual_condition_guard_rejects_degenerate_tiny_regularization() -> TestResult {
    let parent = dual_parent(/*width*/ 1024, /*actions*/ 2, Prior::Zero)?;
    let samples = vec![
        sample(&parent, "same-a", vec![Q; 1024], vec![Q, 0])?,
        sample(&parent, "same-b", vec![Q; 1024], vec![0, Q])?,
    ];
    let plan = CellHeadRidgePlanV1 {
        ridge: 1e-8,
        ..dual_plan()
    };
    assert!(matches!(
        fit_cell_head_action_only_dual_ridge(&parent, &plan, &samples),
        Err(CellHeadRidgeError::Condition | CellHeadRidgeError::Numerical)
    ));
    Ok(())
}
