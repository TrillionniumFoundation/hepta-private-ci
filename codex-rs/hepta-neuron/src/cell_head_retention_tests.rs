use pretty_assertions::assert_eq;

use super::*;
use crate::*;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

const Q: i64 = 1 << 24;
type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;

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

fn parent() -> TestResult<CellHeadV1> {
    let cell = StableId::new("cell:retained")?;
    let generation = Generation::new(/*value*/ 1)?;
    let encoder = Digest32::of_bytes(b"retention-test-identity");
    let weights = vec![Q, 0, 0];
    let bias = vec![0, 0, Q / 2];
    let digest = canonical_cell_head_digest_v1(
        &cell, generation, encoder, /*input_width*/ 1, /*action_width*/ 1, &weights,
        &bias, /*abstain_threshold_q24*/ Q,
    );
    Ok(CellHeadV1::new(
        cell, generation, encoder, digest, /*input_width*/ 1, /*action_width*/ 1,
        weights, bias, /*abstain_threshold_q24*/ Q,
    )?)
}

fn sample(head: &CellHeadV1, name: &str, x: i64, target: i64) -> TestResult<CellHeadFitSampleV1> {
    let mut owner =
        SharedEncoderOwnerV1::new(head.encoder_digest(), head.generation(), IdentityEncoder)?;
    let values = vec![x];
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
        source_digest: Digest32::of_bytes(b"test-declared-source"),
        features,
        targets_q24: vec![target, 0],
    })
}

fn anchors(head: &CellHeadV1) -> TestResult<Vec<CellHeadRetentionAnchorV1>> {
    let row = sample(head, "anchor", /*x*/ 0, /*target*/ 0)?;
    Ok(vec![CellHeadRetentionAnchorV1 {
        row_id: row.row_id,
        source_digest: row.source_digest,
        features: row.features,
    }])
}

fn plan() -> CellHeadRetentionPlanV1 {
    CellHeadRetentionPlanV1 {
        ridge: CellHeadRidgePlanV1 {
            ridge: 1.0,
            maximum_parameter_delta_q24: 16 * Q,
            maximum_solver_payload_bytes: 1_048_576,
            maximum_solver_multiply_adds: 100_000_000,
        },
        anchor_weight: 100.0,
    }
}

#[test]
fn retained_objective_solves_known_tradeoff_and_preserves_native_uncertainty() -> TestResult {
    let parent = parent()?;
    let original = parent.clone();
    let rows = [sample(&parent, "new", /*x*/ Q, /*target*/ 3 * Q)?];
    let plain = fit_cell_head_ridge(&parent, &plan().ridge, &rows)?;
    let retained = fit_cell_head_ridge_retained(&parent, &plan(), &rows, &anchors(&parent)?)?;
    let loaded = CellHeadArtifactV1::from_bytes(&retained.artifact().to_bytes()?)?.into_head();
    // H=[[2,1],[1,102]], b=[4,3]; exact FP64 solution is [405,2]/203.
    assert_eq!(
        loaded.weights_q24(),
        [(405.0_f64 / 203.0 * Q as f64).round() as i64, 0, 0].as_slice()
    );
    assert_eq!(
        loaded.bias_q24(),
        [(2.0_f64 / 203.0 * Q as f64).round() as i64, 0, Q / 2].as_slice()
    );
    assert!(loaded.bias_q24()[0].abs() * 20 < plain.artifact().head().bias_q24()[0].abs());
    let output =
        loaded.evaluate(&sample(&loaded, "new-inference", /*x*/ Q, /*target*/ 0)?.features)?;
    assert!(output.action_logits_q24[0] > Q);
    assert_eq!(
        (
            output.uncertainty_q24,
            output.abstain,
            loaded.abstain_threshold_q24()
        ),
        (Q / 2, false, Q)
    );
    assert_eq!(retained.receipt().authority, AuthorityPosture::DENY_ALL);
    assert_eq!(parent, original);
    assert_eq!(&loaded, retained.artifact().head());
    Ok(())
}

#[test]
fn unit_anchor_weight_matches_explicit_parent_targets_but_has_distinct_plan() -> TestResult {
    let parent = parent()?;
    let rows = [sample(&parent, "new", /*x*/ Q, /*target*/ 3 * Q)?];
    let mut specification = plan();
    specification.anchor_weight = 1.0;
    let retained =
        fit_cell_head_ridge_retained(&parent, &specification, &rows, &anchors(&parent)?)?;
    let explicit = [
        rows[0].clone(),
        sample(&parent, "anchor", /*x*/ 0, /*target*/ 0)?,
    ];
    let ordinary = fit_cell_head_ridge(&parent, &specification.ridge, &explicit)?;
    assert_eq!(retained.artifact(), ordinary.artifact());
    assert_eq!(
        retained.receipt().training_digest,
        ordinary.receipt().training_digest
    );
    assert_ne!(
        retained.receipt().plan_digest,
        ordinary.receipt().plan_digest
    );
    assert!(retained.receipt().solver_multiply_adds > ordinary.receipt().solver_multiply_adds);
    Ok(())
}

#[test]
fn anchors_are_training_data_and_cannot_reappear_as_holdout() -> TestResult {
    let parent = parent()?;
    let rows = [sample(&parent, "new", /*x*/ Q, /*target*/ 3 * Q)?];
    let fit = fit_cell_head_ridge_retained(&parent, &plan(), &rows, &anchors(&parent)?)?;
    let head = fit.artifact().head();
    for row in [
        sample(head, "anchor", /*x*/ Q / 2, /*target*/ 0)?,
        sample(head, "fresh-id", /*x*/ 0, /*target*/ 0)?,
    ] {
        assert_eq!(
            fit.evaluate_holdout(head, &[row]).map(|_| ()),
            Err(CellHeadRidgeError::SplitOverlap)
        );
    }
    assert!(
        fit.evaluate_holdout(head, &[sample(head, "unseen", /*x*/ Q / 2, /*target*/ Q)?])
            .is_ok()
    );
    Ok(())
}

#[test]
fn anchor_weight_provenance_and_actual_compute_are_bound() -> TestResult {
    let parent = parent()?;
    let rows = [sample(&parent, "new", /*x*/ Q, /*target*/ 3 * Q)?];
    let mut old = anchors(&parent)?;
    let first = fit_cell_head_ridge_retained(&parent, &plan(), &rows, &old)?;
    old[0].source_digest = Digest32::of_bytes(b"different-source-assertion");
    let second = fit_cell_head_ridge_retained(&parent, &plan(), &rows, &old)?;
    assert_eq!(first.artifact(), second.artifact());
    assert_ne!(
        first.receipt().training_digest,
        second.receipt().training_digest
    );
    let mut changed = plan();
    changed.anchor_weight = 10.0;
    assert_ne!(
        first.receipt().plan_digest,
        fit_cell_head_ridge_retained(&parent, &changed, &rows, &old)?
            .receipt()
            .plan_digest
    );
    changed = plan();
    changed.ridge.maximum_solver_multiply_adds = first.receipt().solver_multiply_adds;
    assert_eq!(
        fit_cell_head_ridge_retained(&parent, &changed, &rows, &old)?.artifact(),
        first.artifact()
    );
    changed.ridge.maximum_solver_multiply_adds -= 1;
    assert_eq!(
        fit_cell_head_ridge_retained(&parent, &changed, &rows, &old).map(|_| ()),
        Err(CellHeadRidgeError::Budget)
    );
    Ok(())
}

#[test]
fn invalid_or_relabelled_anchors_fail_without_mutating_parent() -> TestResult {
    let parent = parent()?;
    let original = parent.clone();
    let rows = [sample(&parent, "new", /*x*/ Q, /*target*/ 3 * Q)?];
    let old = anchors(&parent)?;
    for weight in [f64::NAN, f64::INFINITY, 0.0, -1.0, 1e-7, 1e6 + 1.0] {
        let mut invalid = plan();
        invalid.anchor_weight = weight;
        assert_eq!(
            fit_cell_head_ridge_retained(&parent, &invalid, &rows, &old).map(|_| ()),
            Err(CellHeadRidgeError::Plan)
        );
    }
    for invalid in [Vec::new(), vec![old[0].clone(); 256]] {
        assert_eq!(
            fit_cell_head_ridge_retained(&parent, &plan(), &rows, &invalid).map(|_| ()),
            Err(CellHeadRidgeError::Samples)
        );
    }
    let mut duplicate = old;
    duplicate[0].row_id = rows[0].row_id;
    assert_eq!(
        fit_cell_head_ridge_retained(&parent, &plan(), &rows, &duplicate).map(|_| ()),
        Err(CellHeadRidgeError::Samples)
    );
    let first = fit_cell_head_ridge(&parent, &plan().ridge, &rows)?;
    assert!(
        fit_cell_head_ridge_retained(&parent, &plan(), &rows, &anchors(first.artifact().head())?)
            .is_err()
    );
    assert_eq!(parent, original);
    Ok(())
}
