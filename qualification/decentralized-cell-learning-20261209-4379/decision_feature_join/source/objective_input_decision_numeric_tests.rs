//! Research-only numerical tests. This file is included by the test module,
//! not by the production API. Fixture Replay does not grant a model update.

use super::*;
use crate::ObjectiveDecisionStatisticsV1;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::MAX_CELL_HEAD_ACTION_WIDTH_V1;
use codex_hepta_neuron::MAX_CELL_HEAD_Q24_V1;
use codex_hepta_neuron::canonical_cell_head_digest_v1;
use std::assert_eq;

const Q: i128 = 1_i128 << 24;
const LAMBDA: i128 = 2;

/// A proposal is only a numerical intermediate. The exact integer residual
/// checks below, not a floating solver status, govern this fixture's claims.
fn propose(gram: &[Vec<i128>], cross: &[Vec<i128>]) -> Result<Vec<Vec<i64>>, &'static str> {
    let width = gram.len();
    let actions = cross.first().ok_or("missing target")?.len();
    if !(1..=32).contains(&width)
        || !(1..=MAX_CELL_HEAD_ACTION_WIDTH_V1).contains(&actions)
        || cross.len() != width
        || gram.iter().any(|row| row.len() != width)
        || cross.iter().any(|row| row.len() != actions)
    {
        return Err("shape");
    }
    let denominator = (Q * Q) as f64;
    let mut factor = vec![vec![0.0_f64; width]; width];
    for i in 0..width {
        for j in 0..=i {
            if gram[i][j] != gram[j][i] {
                return Err("asymmetric");
            }
            let mut entry = gram[i][j] as f64 / denominator;
            if i == j && i + 1 < width {
                entry += LAMBDA as f64;
            }
            for m in 0..j {
                entry -= factor[i][m] * factor[j][m];
            }
            if !entry.is_finite() || (i == j && entry <= 0.0) {
                return Err("nonpositive or nonfinite factor");
            }
            factor[i][j] = if i == j {
                entry.sqrt()
            } else {
                entry / factor[j][j]
            };
        }
    }
    let mut proposal = vec![vec![0_i64; actions]; width];
    for action in 0..actions {
        let mut column = vec![0.0_f64; width];
        for i in 0..width {
            let mut v = cross[i][action] as f64 / denominator;
            for j in 0..i {
                v -= factor[i][j] * column[j];
            }
            column[i] = v / factor[i][i];
        }
        for i in (0..width).rev() {
            let mut v = column[i];
            for j in i + 1..width {
                v -= factor[j][i] * column[j];
            }
            column[i] = v / factor[i][i];
            let quantized = (column[i] * Q as f64).round_ties_even();
            if !quantized.is_finite() || quantized.abs() > MAX_CELL_HEAD_Q24_V1 as f64 {
                return Err("unrepresentable parameter");
            }
            proposal[i][action] = quantized as i64;
        }
    }
    Ok(proposal)
}

/// Maximum exact normal-equation residual, in Q72 units. Its denominator is
/// Q^3. This checks the continuous affine finite SUM objective at the final
/// Q24 coefficients. It is not a discrete action or deployment guarantee.
fn max_residual_q72(
    gram: &[Vec<i128>],
    cross: &[Vec<i128>],
    theta: &[Vec<i64>],
) -> Result<i128, &'static str> {
    let mut maximum = 0_i128;
    for (i, row) in gram.iter().enumerate() {
        for (action, target) in cross[i].iter().enumerate() {
            let mut residual = target.checked_mul(-Q).ok_or("target product")?;
            for (j, coefficient) in row.iter().enumerate() {
                let mut entry = *coefficient;
                if i == j && i + 1 < gram.len() {
                    entry = entry.checked_add(LAMBDA * Q * Q).ok_or("regularizer")?;
                }
                let term = entry
                    .checked_mul(i128::from(theta[j][action]))
                    .ok_or("product")?;
                residual = residual.checked_add(term).ok_or("sum")?;
            }
            maximum = maximum.max(residual.checked_abs().ok_or("magnitude")?);
        }
    }
    Ok(maximum)
}

#[tokio::test]
async fn objective_decision_join_numeric_owner_statistics_to_real_q24_fixture_head() {
    let source = FeatureFixture::new(0).await;
    let profile = encoder_profile();
    let witness = source
        .replay
        .encode_semantic_body_for_cells(
            &source.store,
            source.request(),
            &profile,
            &mut fixture_encoder(&profile),
        )
        .await
        .unwrap();
    let mut learning = DecisionFixture::new(witness.objective_digest());
    let event = learning.append(witness.run_id().clone(), id("numeric-decision"));
    let projection = learning
        .writer
        .read_current_learning_decisions_v1(64)
        .unwrap();
    let signed = relation(&source, &learning, &projection, event, 0).await;
    let row = witness
        .join_learning_decision(
            &source.store,
            &learning.writer,
            &projection,
            &profile,
            event,
            &signed,
        )
        .await
        .unwrap();
    let roster = [id("abstain"), id("read")];
    let statistics = ObjectiveDecisionStatisticsV1::rebuild(
        &source.store,
        &learning.writer,
        &projection,
        profile.digest().unwrap(),
        &[0, 1],
        &roster,
        &[&row],
    )
    .await
    .unwrap();
    assert_eq!(statistics.authority(), AuthorityPosture::DENY_ALL);
    assert_eq!(statistics.n(), 1);
    let theta = propose(statistics.gram_q48(), statistics.cross_q48()).unwrap();
    assert_eq!(
        max_residual_q72(statistics.gram_q48(), statistics.cross_q48(), &theta),
        Ok(0)
    );
    // A single labeled row with an unpenalized intercept has a unique constant
    // solution. This is a plumbing check and cannot demonstrate generalization.
    assert_eq!(theta, vec![vec![0, 0], vec![0, 0], vec![0, 1_i64 << 24]]);
    let actions = statistics.roster().len();
    let width = row.features().feature_vector_q24().len();
    let mut weights = vec![0_i64; (actions + 2) * width];
    let mut bias = vec![0_i64; actions + 2];
    for action in 0..actions {
        for (i, &coordinate) in statistics.mask().iter().enumerate() {
            weights[action * width + coordinate] = theta[i][action];
        }
        bias[action] = theta[statistics.mask().len()][action];
    }
    // Synthetic, fixed auxiliary rows only. Neither reward nor uncertainty is
    // learned from a teacher label. The fixture never publishes the head.
    let cell_id = profile.ordered_cell_ids[0].clone();
    let digest = canonical_cell_head_digest_v1(
        &cell_id,
        profile.encoder_generation,
        profile.encoder_digest,
        width,
        actions,
        &weights,
        &bias,
        0,
    );
    let head = CellHeadV1::new(
        cell_id,
        profile.encoder_generation,
        profile.encoder_digest,
        digest,
        width,
        actions,
        weights,
        bias,
        0,
    )
    .unwrap();
    row.revalidate(&source.store, &learning.writer)
        .await
        .unwrap();
    let actual = head.evaluate(row.features()).unwrap();
    assert_eq!(actual.head_digest, digest);
    assert_eq!(actual.action_logits_q24.as_ref(), &[0, 1_i64 << 24]);
    assert_eq!(
        statistics.roster()[1],
        row.decision().teacher_decision().selected_candidate_id
    );
    assert_eq!(actual.value_q24, 0);
    assert_eq!(actual.uncertainty_q24, 0);
    assert!(!actual.abstain);
    assert_eq!(learning.writer.records().unwrap().len(), 1);
    source.finish().await;
}

#[test]
fn objective_decision_join_numeric_two_action_contrast_has_exact_nonconstant_solution() {
    // Analytic contrast, not a second user cohort: x=-1,+1, distinct one-hot
    // labels; lambda=2; J is SUM error and the last coordinate is bias.
    let q2 = Q * Q;
    let gram = vec![vec![2 * q2, 0], vec![0, 2 * q2]];
    let cross = vec![vec![-q2, q2], vec![q2, q2]];
    let mut theta = propose(&gram, &cross).unwrap();
    assert_eq!(
        theta,
        vec![
            vec![-(1_i64 << 22), 1_i64 << 22],
            vec![1_i64 << 23, 1_i64 << 23]
        ]
    );
    assert_eq!(max_residual_q72(&gram, &cross, &theta), Ok(0));
    theta[0][0] += 1;
    assert_eq!(max_residual_q72(&gram, &cross, &theta), Ok(4 * q2));
    let mut asymmetric = gram;
    asymmetric[0][1] = 1;
    assert_eq!(propose(&asymmetric, &cross), Err("asymmetric"));
    assert_eq!(
        propose(&[vec![0]], &[vec![0]]),
        Err("nonpositive or nonfinite factor")
    );
    assert_eq!(propose(&[vec![q2]], &[vec![q2; 17]]), Err("shape"));
}
