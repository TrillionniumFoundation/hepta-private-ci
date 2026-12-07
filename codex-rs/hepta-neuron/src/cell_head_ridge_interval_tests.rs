use super::Q;
use super::TestResult;
use super::parent;
use super::plan;
use super::sample;
use crate::*;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

#[test]
fn interval_fit_preserves_artifact_and_real_owner_holdout_boundaries() -> TestResult {
    let parent = parent(/*width*/ 2, /*generation*/ 1, b"interval-encoder")?;
    let rows = [(-Q, -Q), (-Q, Q), (Q, -Q), (Q, Q)]
        .into_iter()
        .enumerate()
        .map(|(id, (x, y))| sample(&parent, id, vec![x, y], vec![y + Q / 4, x / 2]))
        .collect::<TestResult<Vec<_>>>()?;
    let stats = CellHeadRidgeStatisticsV1::from_samples(&parent, &rows)?;
    let mut configured = plan();
    configured.ridge = 0.1;
    let original = stats.fit(&parent, &configured)?;
    let fit = stats.fit_interval(&parent, &configured)?;
    let receipt = fit.receipt();
    let CellHeadRidgeQualificationV1::IntervalCertified {
        condition_upper,
        maximum_relative_residual_upper,
    } = receipt.qualification
    else {
        panic!("well-conditioned rows must certify")
    };
    assert!(condition_upper.is_finite() && condition_upper <= 1e6);
    assert!(
        maximum_relative_residual_upper.is_finite() && maximum_relative_residual_upper <= 1e-10
    );
    assert_eq!(
        (
            receipt.profile,
            receipt.fit.training_digest,
            receipt.fit.authority
        ),
        (
            CELL_HEAD_RIDGE_INTERVAL_STATISTICS_PROFILE_V1,
            original.receipt().training_digest,
            AuthorityPosture::DENY_ALL
        )
    );
    assert_ne!(receipt.fit.plan_digest, original.receipt().plan_digest);
    let cold = CellHeadArtifactV1::from_bytes(&fit.artifact().to_bytes()?)?;
    assert_eq!(
        (&cold, fit.artifact()),
        (original.artifact(), original.artifact())
    );
    let holdout = [sample(
        cold.head(),
        /*id*/ 100,
        vec![Q / 2, -Q / 4],
        vec![0, Q / 4],
    )?];
    let evaluated = fit.evaluate_holdout(cold.head(), &holdout)?;
    let control = original.evaluate_holdout(cold.head(), &holdout)?;
    assert_eq!(
        (
            evaluated.evaluation_digest,
            evaluated.squared_error_q48,
            evaluated.authority
        ),
        (
            control.evaluation_digest,
            control.squared_error_q48,
            AuthorityPosture::DENY_ALL
        )
    );
    let replay = [sample(
        cold.head(),
        /*id*/ 101,
        vec![-Q, -Q],
        vec![0, 0],
    )?];
    assert_eq!(
        fit.evaluate_holdout(cold.head(), &replay).map(|_| ()),
        Err(CellHeadRidgeError::SplitOverlap)
    );
    let old_generation = [sample(
        &parent,
        /*id*/ 102,
        vec![Q / 2, -Q / 4],
        vec![0, 0],
    )?];
    assert!(fit.evaluate_holdout(cold.head(), &old_generation).is_err());
    Ok(())
}

#[test]
fn inconclusive_certificate_preserves_original_success_and_refusal() -> TestResult {
    let parent = parent(/*width*/ 2, /*generation*/ 1, b"interval-encoder")?;
    let rows = [(-Q, -Q), (-Q, Q), (Q, -Q), (Q, Q)]
        .into_iter()
        .enumerate()
        .map(|(id, (x, y))| sample(&parent, id, vec![x, y], vec![y, x / 2]))
        .collect::<TestResult<Vec<_>>>()?;
    let full_rank = CellHeadRidgeStatisticsV1::from_samples(&parent, &rows)?;
    let deficient = CellHeadRidgeStatisticsV1::from_samples(&parent, &rows[..1])?;
    for ridge in [f64::from_bits(/*bits*/ 1), f64::MIN_POSITIVE, 1e-12] {
        let configured = CellHeadRidgePlanV1 { ridge, ..plan() };
        let original = full_rank.fit(&parent, &configured)?;
        let fit = full_rank.fit_interval(&parent, &configured)?;
        assert_eq!(
            (fit.artifact(), fit.receipt().qualification),
            (
                original.artifact(),
                CellHeadRidgeQualificationV1::OriginalSolverFallback
            )
        );
        assert_ne!(
            fit.receipt().fit.plan_digest,
            original.receipt().plan_digest
        );
        let expected = deficient.fit(&parent, &configured).map(|_| ());
        assert!(expected.is_err());
        assert_eq!(
            deficient.fit_interval(&parent, &configured).map(|_| ()),
            expected
        );
    }
    Ok(())
}

#[test]
fn both_worst_case_budgets_are_admitted_before_fit_without_mutation() -> TestResult {
    let parent = parent(/*width*/ 1, /*generation*/ 1, b"interval-encoder")?;
    let stats = CellHeadRidgeStatisticsV1::from_samples(
        &parent,
        &[sample(&parent, /*id*/ 1, vec![Q], vec![Q, 0])?],
    )?;
    let saved = stats.clone();
    let fit = stats.fit_interval(&parent, &plan())?;
    let receipt = fit.receipt();
    let exact = CellHeadRidgePlanV1 {
        maximum_solver_payload_bytes: receipt.fit.solver_payload_bytes_bound,
        maximum_solver_multiply_adds: receipt.fit.solver_multiply_adds,
        ..plan()
    };
    assert_eq!(
        stats.fit_interval(&parent, &exact)?.artifact(),
        fit.artifact()
    );
    for limited in [
        CellHeadRidgePlanV1 {
            maximum_solver_payload_bytes: exact.maximum_solver_payload_bytes - 1,
            ..exact.clone()
        },
        CellHeadRidgePlanV1 {
            maximum_solver_multiply_adds: exact.maximum_solver_multiply_adds - 1,
            ..exact
        },
    ] {
        assert_eq!(
            stats.fit_interval(&parent, &limited).map(|_| ()),
            Err(CellHeadRidgeError::Budget)
        );
        assert_eq!(&stats, &saved);
    }
    let original = stats.fit(&parent, &plan())?;
    let original_budget = CellHeadRidgePlanV1 {
        maximum_solver_payload_bytes: original.receipt().solver_payload_bytes_bound,
        maximum_solver_multiply_adds: original.receipt().solver_multiply_adds,
        ..plan()
    };
    assert!(stats.fit(&parent, &original_budget).is_ok());
    assert_eq!(
        stats.fit_interval(&parent, &original_budget).map(|_| ()),
        Err(CellHeadRidgeError::Budget)
    );
    assert_eq!(stats, saved);
    Ok(())
}

#[test]
fn interval_api_keeps_plan_parent_and_parameter_gates() -> TestResult {
    let parent = parent(/*width*/ 1, /*generation*/ 1, b"interval-encoder")?;
    let stats = CellHeadRidgeStatisticsV1::from_samples(
        &parent,
        &[sample(&parent, /*id*/ 1, vec![Q], vec![Q, 0])?],
    )?;
    for ridge in [0.0, -1.0, f64::NAN, f64::INFINITY, 1_000_001.0] {
        let invalid = CellHeadRidgePlanV1 { ridge, ..plan() };
        assert_eq!(
            stats.fit_interval(&parent, &invalid).map(|_| ()),
            Err(CellHeadRidgeError::Plan)
        );
    }
    let other = self::parent(/*width*/ 1, /*generation*/ 2, b"interval-encoder")?;
    assert_eq!(
        stats.fit_interval(&other, &plan()).map(|_| ()),
        Err(CellHeadRidgeError::Binding)
    );
    let no_delta = CellHeadRidgePlanV1 {
        maximum_parameter_delta_q24: 0,
        ..plan()
    };
    assert_eq!(
        stats.fit_interval(&parent, &no_delta).map(|_| ()),
        Err(CellHeadRidgeError::Delta)
    );
    Ok(())
}

#[test]
fn maximum_private_statistics_shape_and_exact_subtraction_match_original() -> TestResult {
    let width = 64;
    let action_width = 16;
    let cell = StableId::new("cell:interval-max")?;
    let initial_generation = 1;
    let generation = Generation::new(initial_generation)?;
    let encoder = Digest32::of_bytes(b"interval-encoder");
    let weights = vec![0; width * (action_width + 2)];
    let mut bias = vec![0; action_width + 2];
    bias[action_width + 1] = Q / 2;
    let digest = canonical_cell_head_digest_v1(
        &cell,
        generation,
        encoder,
        width,
        action_width,
        &weights,
        &bias,
        /*abstain_threshold_q24*/ Q,
    );
    let parent = CellHeadV1::new(
        cell,
        generation,
        encoder,
        digest,
        width,
        action_width,
        weights,
        bias,
        /*abstain_threshold_q24*/ Q,
    )?;
    let mut state = 7_u64;
    let multiplier = 6364136223846793005;
    let increment = 1442695040888963407;
    let mut rows = Vec::new();
    for id in 0..256 {
        let values = (0..width)
            .map(|_| {
                state = state.wrapping_mul(multiplier).wrapping_add(increment);
                (state % (2 * Q + 1) as u64) as i64 - Q
            })
            .collect();
        let targets = (0..=action_width)
            .map(|channel| ((id + channel) % 3) as i64 * Q / 3)
            .collect();
        rows.push(sample(&parent, id, values, targets)?);
    }
    let full = CellHeadRidgeStatisticsV1::from_samples(&parent, &rows)?;
    let left = CellHeadRidgeStatisticsV1::from_samples(&parent, &rows[..128])?;
    let right = CellHeadRidgeStatisticsV1::from_samples(&parent, &rows[128..])?;
    let mut merged = left.clone();
    merged.merge(&right)?;
    assert_eq!(&merged, &full);
    assert_eq!(merged.subtract(&right)?, Some(left.clone()));
    let configured = CellHeadRidgePlanV1 {
        ridge: std::f64::consts::PI,
        ..plan()
    };
    for statistics in [&full, &left] {
        let fit = statistics.fit_interval(&parent, &configured)?;
        let original = statistics.fit(&parent, &configured)?;
        assert_eq!(fit.artifact(), original.artifact());
        assert_eq!(fit.receipt().fit.authority, AuthorityPosture::DENY_ALL);
    }
    Ok(())
}
