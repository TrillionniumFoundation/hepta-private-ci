use pretty_assertions::assert_eq;

use super::*;
use crate::*;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

const Q: i64 = 1 << 24;
type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;

#[path = "cell_head_ridge_action_only_tests.rs"]
mod action_only;
#[path = "cell_head_dual_ridge_tests.rs"]
mod dual_action_only;
#[path = "cell_head_profile_composition_tests.rs"]
mod profile_composition;

struct IdentityEncoder;
impl SharedEncoderDriver for IdentityEncoder {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        Ok(SharedEncoderOutputV1 {
            request_id: request.request_id.clone(),
            generation: request.generation,
            encoder_digest: request.encoder_digest,
            input_digest: request.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&request.input_features_q24),
            feature_vector_q24: request.input_features_q24.clone(),
        })
    }
}

fn parent(width: usize, generation: u64, cell: &str, encoder: &[u8]) -> TestResult<CellHeadV1> {
    let cell = StableId::new(cell)?;
    let generation = Generation::new(generation)?;
    let encoder = Digest32::of_bytes(encoder);
    let weights = vec![0; width * 3];
    let bias = vec![0, 0, Q / 2];
    let digest = canonical_cell_head_digest_v1(
        &cell, generation, encoder, width, /*action_width*/ 1, &weights, &bias,
        /*abstain_threshold_q24*/ Q,
    );
    Ok(CellHeadV1::new(
        cell, generation, encoder, digest, width, /*action_width*/ 1, weights, bias,
        /*abstain_threshold_q24*/ Q,
    )?)
}

fn sample(
    head: &CellHeadV1,
    name: &str,
    values: Vec<i64>,
    targets_q24: Vec<i64>,
) -> TestResult<CellHeadFitSampleV1> {
    let mut owner =
        SharedEncoderOwnerV1::new(head.encoder_digest(), head.generation(), IdentityEncoder)?;
    let features = owner.encode_for_cells(
        &SharedEncoderRequestV1 {
            request_id: StableId::new(format!("execution:{name}"))?,
            generation: head.generation(),
            encoder_digest: head.encoder_digest(),
            input_digest: canonical_shared_encoder_input_digest_v1(&values),
            input_features_q24: values,
        },
        std::slice::from_ref(head.cell_id()),
    )?;
    Ok(CellHeadFitSampleV1 {
        row_id: Digest32::of_bytes(name.as_bytes()),
        source_digest: Digest32::of_bytes(b"caller-supplied-test-source"),
        features,
        targets_q24,
    })
}

fn plan() -> CellHeadRidgePlanV1 {
    CellHeadRidgePlanV1 {
        ridge: 1e-6,
        maximum_parameter_delta_q24: 16 * Q,
        maximum_solver_payload_bytes: 1_048_576,
        maximum_solver_multiply_adds: 100_000_000,
    }
}

fn corners(head: &CellHeadV1) -> TestResult<Vec<CellHeadFitSampleV1>> {
    [-Q, Q]
        .into_iter()
        .flat_map(|x| [-Q, Q].map(move |y| (x, y)))
        .enumerate()
        .map(|(index, (x, y))| {
            sample(
                head,
                &format!("train-{index}"),
                vec![x, y],
                vec![y + Q / 4, x / 2],
            )
        })
        .collect()
}

#[test]
fn ridge_learns_cross_coordinate_bias_and_value_then_cold_loads_on_unseen_inputs() -> TestResult {
    let parent = parent(
        /*width*/ 2,
        /*generation*/ 1,
        "cell:ridge",
        b"identity",
    )?;
    let original = parent.clone();
    let training = corners(&parent)?;
    let fit = fit_cell_head_ridge(&parent, &plan(), &training)?;
    let bytes = fit.artifact().to_bytes()?;
    let loaded = CellHeadArtifactV1::from_bytes(&bytes)?.into_head();
    assert_eq!(parent, original);
    assert_eq!(&loaded, fit.artifact().head());
    assert_eq!(loaded.generation(), parent.generation().next()?);
    assert_eq!(
        (
            &loaded.weights_q24()[4..],
            loaded.bias_q24()[2],
            loaded.abstain_threshold_q24()
        ),
        (
            &parent.weights_q24()[4..],
            parent.bias_q24()[2],
            parent.abstain_threshold_q24()
        )
    );
    let heldout = vec![
        sample(&loaded, "heldout-a", vec![0, -Q / 2], vec![-Q / 4, 0])?,
        sample(&loaded, "heldout-b", vec![Q / 4, 3 * Q / 4], vec![Q, Q / 8])?,
    ];
    let evaluation = fit.evaluate_holdout(&loaded, &heldout)?;
    assert!(evaluation.maximum_absolute_error_q24 <= 8);
    assert_eq!((evaluation.rows, evaluation.target_values), (2, 4));
    assert_ne!(loaded.head_digest(), parent.head_digest());
    assert_eq!(fit.receipt().authority, AuthorityPosture::DENY_ALL);
    for row in &heldout {
        let output = loaded.evaluate(&row.features)?;
        assert_eq!((output.uncertainty_q24, output.abstain), (Q / 2, false));
    }
    assert_eq!(
        fit.evaluate_holdout(&loaded, &training).map(|_| ()),
        Err(CellHeadRidgeError::Binding)
    );
    Ok(())
}

#[test]
fn ridge_uses_the_parent_prior_and_regularizes_bias_on_rank_deficient_data() -> TestResult {
    let base = parent(
        /*width*/ 1,
        /*generation*/ 1,
        "cell:prior",
        b"identity",
    )?;
    let weights = vec![Q / 2, 0, 0];
    let bias = vec![Q / 2, 0, Q / 2];
    let digest = canonical_cell_head_digest_v1(
        base.cell_id(),
        base.generation(),
        base.encoder_digest(),
        /*input_width*/ 1,
        /*action_width*/ 1,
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
        /*action_width*/ 1,
        weights,
        bias,
        /*abstain_threshold_q24*/ Q,
    )?;
    let mut specification = plan();
    specification.ridge = 1.0;
    let fit = fit_cell_head_ridge(
        &parent,
        &specification,
        &[sample(&parent, "one", vec![0], vec![3 * Q / 2, 0])?],
    )?;
    assert_eq!(
        (
            fit.artifact().head().weights_q24(),
            fit.artifact().head().bias_q24()
        ),
        ([Q / 2, 0, 0].as_slice(), [Q, 0, Q / 2].as_slice())
    );
    Ok(())
}

#[test]
fn correlated_equal_diagonals_fail_the_full_matrix_condition_check() -> TestResult {
    let parent = parent(
        /*width*/ 2,
        /*generation*/ 1,
        "cell:condition",
        b"identity",
    )?;
    let data = vec![
        sample(&parent, "minus", vec![-Q, -Q], vec![-Q, 0])?,
        sample(&parent, "plus", vec![Q, Q], vec![Q, 0])?,
    ];
    assert_eq!(
        fit_cell_head_ridge(&parent, &plan(), &data).map(|_| ()),
        Err(CellHeadRidgeError::Condition)
    );
    let mut regularized = plan();
    regularized.ridge = 1.0;
    assert!(
        fit_cell_head_ridge(&parent, &regularized, &data)?
            .receipt()
            .condition_estimate
            < 6.0
    );
    Ok(())
}

#[test]
fn exact_solver_budget_boundaries_and_parameter_delta_are_enforced() -> TestResult {
    let parent = parent(
        /*width*/ 2,
        /*generation*/ 1,
        "cell:budget",
        b"identity",
    )?;
    let data = corners(&parent)?;
    let fit = fit_cell_head_ridge(&parent, &plan(), &data)?;
    let mut exact = plan();
    exact.maximum_solver_payload_bytes = fit.receipt().solver_payload_bytes_bound;
    exact.maximum_solver_multiply_adds = fit.receipt().solver_multiply_adds;
    assert_eq!(
        fit_cell_head_ridge(&parent, &exact, &data)?.artifact(),
        fit.artifact()
    );
    let mut short = exact.clone();
    short.maximum_solver_payload_bytes -= 1;
    assert_eq!(
        fit_cell_head_ridge(&parent, &short, &data).map(|_| ()),
        Err(CellHeadRidgeError::Budget)
    );
    short = exact;
    short.maximum_solver_multiply_adds -= 1;
    assert_eq!(
        fit_cell_head_ridge(&parent, &short, &data).map(|_| ()),
        Err(CellHeadRidgeError::Budget)
    );
    let mut fixed = plan();
    fixed.maximum_parameter_delta_q24 = 0;
    assert_eq!(
        fit_cell_head_ridge(&parent, &fixed, &data).map(|_| ()),
        Err(CellHeadRidgeError::Delta)
    );
    Ok(())
}

#[test]
fn nonfinite_plans_bad_targets_duplicates_and_oversized_samples_fail() -> TestResult {
    let parent = parent(
        /*width*/ 2,
        /*generation*/ 1,
        "cell:invalid",
        b"identity",
    )?;
    let data = corners(&parent)?;
    for ridge in [f64::NAN, f64::INFINITY, 0.0, -1.0, 1e6 + 1.0] {
        let mut invalid = plan();
        invalid.ridge = ridge;
        assert_eq!(
            fit_cell_head_ridge(&parent, &invalid, &data).map(|_| ()),
            Err(CellHeadRidgeError::Plan)
        );
    }
    for invalid in [
        Vec::new(),
        vec![data[0].clone(); 2],
        vec![data[0].clone(); 257],
    ] {
        assert_eq!(
            fit_cell_head_ridge(&parent, &plan(), &invalid).map(|_| ()),
            Err(CellHeadRidgeError::Samples)
        );
    }
    for targets in [vec![0], vec![MAX_CELL_HEAD_Q24_V1 + 1, 0]] {
        let mut invalid = data.clone();
        invalid[0].targets_q24 = targets;
        assert_eq!(
            fit_cell_head_ridge(&parent, &plan(), &invalid).map(|_| ()),
            Err(CellHeadRidgeError::Samples)
        );
    }
    Ok(())
}

#[test]
fn sample_encoder_generation_cell_width_and_overflow_are_bound() -> TestResult {
    let original = parent(
        /*width*/ 2,
        /*generation*/ 1,
        "cell:bindings",
        b"identity",
    )?;
    for other in [
        parent(
            /*width*/ 2,
            /*generation*/ 2,
            "cell:bindings",
            b"identity",
        )?,
        parent(
            /*width*/ 2,
            /*generation*/ 1,
            "cell:other",
            b"identity",
        )?,
        parent(
            /*width*/ 2,
            /*generation*/ 1,
            "cell:bindings",
            b"other-encoder",
        )?,
        parent(
            /*width*/ 1,
            /*generation*/ 1,
            "cell:bindings",
            b"identity",
        )?,
    ] {
        let data = [sample(
            &other,
            "wrong",
            vec![0; other.input_width()],
            vec![0, 0],
        )?];
        assert_eq!(
            fit_cell_head_ridge(&original, &plan(), &data).map(|_| ()),
            Err(CellHeadRidgeError::Binding)
        );
    }
    let exhausted = parent(
        /*width*/ 2,
        /*generation*/ u64::MAX,
        "cell:bindings",
        b"identity",
    )?;
    assert_eq!(
        fit_cell_head_ridge(&exhausted, &plan(), &corners(&exhausted)?).map(|_| ()),
        Err(CellHeadRidgeError::Generation)
    );
    Ok(())
}

#[test]
fn heldout_rejects_training_identity_or_input_and_wrong_candidate() -> TestResult {
    let parent = parent(
        /*width*/ 2,
        /*generation*/ 1,
        "cell:split",
        b"identity",
    )?;
    let data = corners(&parent)?;
    let fit = fit_cell_head_ridge(&parent, &plan(), &data)?;
    let candidate = fit.artifact().head();
    for overlap in [
        sample(candidate, "train-0", vec![0, 0], vec![0, 0])?,
        sample(candidate, "new-id", vec![-Q, -Q], vec![0, 0])?,
    ] {
        assert_eq!(
            fit.evaluate_holdout(candidate, &[overlap]).map(|_| ()),
            Err(CellHeadRidgeError::SplitOverlap)
        );
    }
    assert_eq!(
        fit.evaluate_holdout(&parent, &data).map(|_| ()),
        Err(CellHeadRidgeError::Binding)
    );
    Ok(())
}

#[test]
fn provenance_binds_caller_source_even_when_the_frozen_model_is_identical() -> TestResult {
    let parent = parent(
        /*width*/ 2,
        /*generation*/ 1,
        "cell:source",
        b"identity",
    )?;
    let mut data = corners(&parent)?;
    let first = fit_cell_head_ridge(&parent, &plan(), &data)?;
    data[0].source_digest = Digest32::of_bytes(b"different-caller-assertion");
    let second = fit_cell_head_ridge(&parent, &plan(), &data)?;
    assert_eq!(first.artifact(), second.artifact());
    assert_ne!(
        first.receipt().training_digest,
        second.receipt().training_digest
    );
    Ok(())
}

#[test]
fn coefficients_outside_q24_bounds_fail_without_clipping() -> TestResult {
    let parent = parent(
        /*width*/ 1,
        /*generation*/ 1,
        "cell:range",
        b"identity",
    )?;
    let mut specification = plan();
    specification.ridge = 1e-3;
    let data = [
        sample(&parent, "negative", vec![-Q / 16], vec![-Q, 0])?,
        sample(&parent, "positive", vec![Q / 16], vec![Q, 0])?,
    ];
    assert_eq!(
        fit_cell_head_ridge(&parent, &specification, &data).map(|_| ()),
        Err(CellHeadRidgeError::Parameter)
    );
    Ok(())
}

#[test]
fn largest_admitted_feature_and_row_counts_work_but_wider_heads_reject() -> TestResult {
    let large = parent(
        /*width*/ 64,
        /*generation*/ 1,
        "cell:large",
        b"identity",
    )?;
    let data: Vec<_> = (0..256)
        .map(|i| sample(&large, &format!("row-{i}"), vec![0; 64], vec![0, 0]))
        .collect::<TestResult<_>>()?;
    let mut specification = plan();
    specification.ridge = 1.0;
    let fit = fit_cell_head_ridge(&large, &specification, &data)?;
    assert_eq!(fit.artifact().head().weights_q24(), large.weights_q24());
    let wide = parent(
        /*width*/ 65,
        /*generation*/ 1,
        "cell:large",
        b"identity",
    )?;
    assert_eq!(
        fit_cell_head_ridge(&wide, &plan(), &[]).map(|_| ()),
        Err(CellHeadRidgeError::Plan)
    );
    Ok(())
}
