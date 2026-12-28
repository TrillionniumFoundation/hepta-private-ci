//! Direct action-head fitting from exact, globally merged Q24 moments.
//!
//! The objective is sum_i ||a_i W - t_i||^2 / (2 n)
//! plus lambda * ||W-W0||^2 / 2, including the bias. Floating-point Cholesky proposes coefficients; an exact
//! integer residual bounds their distance from the unique real minimizer.
//! The result is an immutable candidate in the source generation. Its owner
//! still supplies feature/target semantics and evaluates downstream behavior.
//! Separate SDD and integer-congruence entries solve checked convex quadratic
//! declarations without asserting that finite bounded rows jointly realize them.

use std::collections::BTreeSet;
use std::fmt;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::CellHeadError;
use crate::CellHeadV1;
use crate::HeadCharpolyPsdMomentsV1;
use crate::HeadCongruenceMomentsV1;
use crate::HeadExactPsdMomentsV1;
use crate::HeadLearningContractV1;
use crate::HeadLearningErrorV1;
use crate::HeadPsdMomentSumV1;
use crate::HeadSddMomentsV1;
use crate::HeadStatisticsV1;
use crate::MAX_CELL_HEAD_Q24_V1;
use crate::canonical_cell_head_digest_v1;

const Q24: i128 = 1 << 24;

/// Bounds are in parameter-word units, independently of floating-point rounding.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HeadRidgeConfigV1 {
    /// Strictly positive lambda = regularization_q24 / 2^24.
    pub regularization_q24: u32,
    /// Sum of squared Q24 action-weight and bias changes, across all actions.
    pub maximum_delta_squared_q48: u128,
    /// Upper bound on each action row's Euclidean error, in Q24 word units.
    pub maximum_per_action_error_q24: u64,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct HeadRidgeSolutionV1 {
    pub candidate: CellHeadV1,
    pub statistics_digest: Digest32,
    pub source_head_digest: Digest32,
    pub maximum_normal_residual_q72: u128,
    pub per_action_error_upper_q24: u128,
    pub delta_squared_q48: u128,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HeadRidgeErrorV1 {
    Contract(HeadLearningErrorV1),
    Head(CellHeadError),
    InvalidActionIds,
    ObjectiveMismatch,
    PriorMismatch,
    IllConditioned,
    Binding,
    InvalidRegularization,
    NumericallyUnresolved,
    ParameterRange,
    TrustRegion,
    ArithmeticOverflow,
}

impl fmt::Display for HeadRidgeErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{self:?}")
    }
}

impl std::error::Error for HeadRidgeErrorV1 {}

/// Pins mean normalization, bias regularization, and the actual lambda value.
pub fn head_ridge_objective_digest_v1(regularization_q24: u32) -> Digest32 {
    let mut bytes = b"hepta.head-ridge.mean-square.proximal.bias-regularized.v1\0".to_vec();
    bytes.extend_from_slice(&regularization_q24.to_be_bytes());
    Digest32::of_bytes(&bytes)
}

/// Pins actual prior parameters by action ID, independently of wire order.
/// Value/uncertainty rows and the abstention threshold are also bound.
pub fn head_ridge_prior_digest_v1(
    head: &CellHeadV1,
    action_ids: &[StableId],
) -> Result<Digest32, HeadRidgeErrorV1> {
    if action_ids.len() != head.action_width()
        || action_ids.iter().collect::<BTreeSet<_>>().len() != action_ids.len()
    {
        return Err(HeadRidgeErrorV1::Binding);
    }
    let mut bytes = b"hepta.head-ridge.prior.q24.v1\0".to_vec();
    let cell = head.cell_id().as_str().as_bytes();
    bytes.extend_from_slice(&(cell.len() as u64).to_be_bytes());
    bytes.extend_from_slice(cell);
    bytes.extend_from_slice(head.encoder_digest().as_array());
    bytes.extend_from_slice(&head.generation().get().to_be_bytes());
    bytes.extend_from_slice(&(head.input_width() as u64).to_be_bytes());
    bytes.extend_from_slice(&(action_ids.len() as u64).to_be_bytes());
    let mut actions: Vec<_> = action_ids.iter().enumerate().collect();
    actions.sort_unstable_by(|a, b| a.1.as_str().cmp(b.1.as_str()));
    for (row, id) in actions {
        let name = id.as_str().as_bytes();
        bytes.extend_from_slice(&(name.len() as u64).to_be_bytes());
        bytes.extend_from_slice(name);
        let start = row * head.input_width();
        for word in &head.weights_q24()[start..start + head.input_width()] {
            bytes.extend_from_slice(&word.to_be_bytes());
        }
        bytes.extend_from_slice(&head.bias_q24()[row].to_be_bytes());
    }
    for word in &head.weights_q24()[head.action_width() * head.input_width()..] {
        bytes.extend_from_slice(&word.to_be_bytes());
    }
    for word in &head.bias_q24()[head.action_width()..] {
        bytes.extend_from_slice(&word.to_be_bytes());
    }
    bytes.extend_from_slice(&head.abstain_threshold_q24().to_be_bytes());
    Ok(Digest32::of_bytes(&bytes))
}

/// Solve after merging unregularized moments; add the global prior exactly once.
///
/// With integer features a, targets t, and parameter words p, put
/// G=sum(a*a^T), b=sum(a*t), d=n*lambda_q24*2^24. Then H=G+dI and
/// h=2^24*b+d*p0. For g=Hp-h, H >= dI gives
/// ||p-p*||_2 <= sqrt(width)*max|g|/d <= width*max|g|/d.
/// Integer ceiling makes the reported row-error bound outward, even when
/// conversion of G to binary64 or rounding p loses information.
pub fn compile_head_ridge_v1(
    statistics: &HeadStatisticsV1,
    prior: &CellHeadV1,
    config: &HeadRidgeConfigV1,
) -> Result<HeadRidgeSolutionV1, HeadRidgeErrorV1> {
    compile_ridge_moments(
        RidgeMoments {
            contract: statistics.contract(),
            sample_count: statistics.sample_count(),
            gram_q48: statistics.gram_q48(),
            rhs_q48: statistics.rhs_q48(),
            digest: statistics.digest().map_err(|_| HeadRidgeErrorV1::Binding)?,
        },
        prior,
        config,
    )
}

/// Solve a checked convex quadratic declaration, without claiming honest rows.
/// The statistics digest uses the separate SDD-declaration identity domain.
pub fn compile_head_sdd_ridge_v1(
    moments: &HeadSddMomentsV1,
    prior: &CellHeadV1,
    config: &HeadRidgeConfigV1,
) -> Result<HeadRidgeSolutionV1, HeadRidgeErrorV1> {
    compile_ridge_moments(
        RidgeMoments {
            contract: moments.contract(),
            sample_count: moments.sample_count(),
            gram_q48: moments.gram_q48(),
            rhs_q48: moments.rhs_q48(),
            digest: moments.digest(),
        },
        prior,
        config,
    )
}

/// Solve original moments after an exact integer congruence proves Gram PSD.
/// The change of basis is used only for admission; the objective stays unchanged.
pub fn compile_head_congruence_ridge_v1(
    moments: &HeadCongruenceMomentsV1,
    prior: &CellHeadV1,
    config: &HeadRidgeConfigV1,
) -> Result<HeadRidgeSolutionV1, HeadRidgeErrorV1> {
    compile_ridge_moments(
        RidgeMoments {
            contract: moments.contract(),
            sample_count: moments.sample_count(),
            gram_q48: moments.gram_q48(),
            rhs_q48: moments.rhs_q48(),
            digest: moments.digest(),
        },
        prior,
        config,
    )
}

/// Solve a sum of independently checked PSD declarations in common coordinates.
/// Leaves may use different congruences; all retain their original coefficients.
/// The mean objective and prior are applied once using the union sample count.
pub fn compile_head_psd_sum_ridge_v1(
    moments: &HeadPsdMomentSumV1,
    prior: &CellHeadV1,
    config: &HeadRidgeConfigV1,
) -> Result<HeadRidgeSolutionV1, HeadRidgeErrorV1> {
    compile_ridge_moments(
        RidgeMoments {
            contract: moments.contract(),
            sample_count: moments.sample_count(),
            gram_q48: moments.gram_q48(),
            rhs_q48: moments.rhs_q48(),
            digest: moments.digest(),
        },
        prior,
        config,
    )
}

/// Solve the unchanged original objective after deterministic exact PSD admission.
pub fn compile_head_exact_psd_ridge_v1(
    moments: &HeadExactPsdMomentsV1,
    prior: &CellHeadV1,
    config: &HeadRidgeConfigV1,
) -> Result<HeadRidgeSolutionV1, HeadRidgeErrorV1> {
    compile_ridge_moments(
        RidgeMoments {
            contract: moments.contract(),
            sample_count: moments.sample_count(),
            gram_q48: moments.gram_q48(),
            rhs_q48: moments.rhs_q48(),
            digest: moments.digest(),
        },
        prior,
        config,
    )
}

/// Solve the original objective after exact PSD verification without a witness.
pub fn compile_head_charpoly_psd_ridge_v1(
    moments: &HeadCharpolyPsdMomentsV1,
    prior: &CellHeadV1,
    config: &HeadRidgeConfigV1,
) -> Result<HeadRidgeSolutionV1, HeadRidgeErrorV1> {
    compile_ridge_moments(
        RidgeMoments {
            contract: moments.contract(),
            sample_count: moments.sample_count(),
            gram_q48: moments.gram_q48(),
            rhs_q48: moments.rhs_q48(),
            digest: moments.digest(),
        },
        prior,
        config,
    )
}

// Only the checked concrete types above can reach this private view.
struct RidgeMoments<'a> {
    contract: &'a HeadLearningContractV1,
    sample_count: usize,
    gram_q48: &'a [i128],
    rhs_q48: &'a [i128],
    digest: Digest32,
}

fn compile_ridge_moments(
    statistics: RidgeMoments<'_>,
    prior: &CellHeadV1,
    config: &HeadRidgeConfigV1,
) -> Result<HeadRidgeSolutionV1, HeadRidgeErrorV1> {
    use HeadRidgeErrorV1 as E;
    let contract = statistics.contract;
    contract.require_head(prior).map_err(|_| E::Binding)?;
    if config.regularization_q24 == 0 {
        return Err(E::InvalidRegularization);
    }
    if contract.objective_digest != head_ridge_objective_digest_v1(config.regularization_q24)
        || contract.prior_digest != head_ridge_prior_digest_v1(prior, &contract.action_ids)?
    {
        return Err(E::Binding);
    }
    let width = contract.feature_width + 1;
    let diagonal = (statistics.sample_count as i128)
        .checked_mul(i128::from(config.regularization_q24))
        .and_then(|value| value.checked_mul(Q24))
        .ok_or(E::ArithmeticOverflow)?;
    let mut hessian = statistics.gram_q48.to_vec();
    for index in 0..width {
        let entry = &mut hessian[index * width + index];
        *entry = entry.checked_add(diagonal).ok_or(E::ArithmeticOverflow)?;
    }
    let scale = (0..width)
        .map(|index| hessian[index * width + index])
        .max()
        .ok_or(E::NumericallyUnresolved)? as f64;
    let mut lower = vec![0.0; width * width];
    for row in 0..width {
        for col in 0..=row {
            let mut value = hessian[row * width + col] as f64 / scale;
            for inner in 0..col {
                value -= lower[row * width + inner] * lower[col * width + inner];
            }
            if row == col {
                if !value.is_finite() || value <= 0.0 {
                    return Err(E::NumericallyUnresolved);
                }
                lower[row * width + col] = value.sqrt();
            } else {
                lower[row * width + col] = value / lower[col * width + col];
            }
        }
    }
    let mut weights = prior.weights_q24().to_vec();
    let mut bias = prior.bias_q24().to_vec();
    let mut maximum_residual = 0_u128;
    let mut maximum_error = 0_u128;
    let mut delta_squared = 0_u128;
    for (action, bias_word) in bias.iter_mut().enumerate().take(prior.action_width()) {
        let start = action * prior.input_width();
        let original: Vec<_> = prior.weights_q24()[start..start + prior.input_width()]
            .iter()
            .copied()
            .chain([prior.bias_q24()[action]])
            .collect();
        let rhs: Vec<_> = statistics.rhs_q48[action * width..(action + 1) * width]
            .iter()
            .zip(&original)
            .map(|(target, word)| {
                target
                    .checked_mul(Q24)
                    .and_then(|value| value.checked_add(diagonal * i128::from(*word)))
                    .ok_or(E::ArithmeticOverflow)
            })
            .collect::<Result<_, _>>()?;
        let mut proposed: Vec<_> = rhs.iter().map(|value| *value as f64 / scale).collect();
        solve_factor(&lower, &mut proposed);
        let mut accepted = None;
        for _ in 0..4 {
            let words: Vec<_> = proposed
                .iter()
                .map(|value| {
                    let rounded = value.round();
                    if !rounded.is_finite() || rounded.abs() > MAX_CELL_HEAD_Q24_V1 as f64 {
                        return Err(E::ParameterRange);
                    }
                    Ok(rounded as i64)
                })
                .collect::<Result<_, _>>()?;
            let mut residuals = Vec::with_capacity(width);
            for (row, target) in hessian.chunks_exact(width).zip(&rhs) {
                let mut residual = target.checked_neg().ok_or(E::ArithmeticOverflow)?;
                for (value, word) in row.iter().zip(&words) {
                    residual = value
                        .checked_mul(i128::from(*word))
                        .and_then(|product| residual.checked_add(product))
                        .ok_or(E::ArithmeticOverflow)?;
                }
                residuals.push(residual);
            }
            let residual = residuals
                .iter()
                .map(|v| v.unsigned_abs())
                .max()
                .unwrap_or(0);
            let numerator = residual
                .checked_mul(width as u128)
                .ok_or(E::ArithmeticOverflow)?;
            let error = numerator.div_ceil(diagonal as u128);
            if error <= u128::from(config.maximum_per_action_error_q24) {
                accepted = Some((words, residual, error));
                break;
            }
            let mut correction: Vec<_> = residuals.iter().map(|v| *v as f64 / scale).collect();
            solve_factor(&lower, &mut correction);
            proposed = words
                .iter()
                .zip(correction)
                .map(|(p, g)| *p as f64 - g)
                .collect();
        }
        let (words, residual, error) = accepted.ok_or(E::NumericallyUnresolved)?;
        maximum_residual = maximum_residual.max(residual);
        maximum_error = maximum_error.max(error);
        for (word, old) in words.iter().zip(&original) {
            let delta = (i128::from(*word) - i128::from(*old)).unsigned_abs();
            delta_squared = delta_squared
                .checked_add(delta.checked_mul(delta).ok_or(E::ArithmeticOverflow)?)
                .ok_or(E::ArithmeticOverflow)?;
        }
        weights[start..start + prior.input_width()].copy_from_slice(&words[..width - 1]);
        *bias_word = words[width - 1];
    }
    if delta_squared > config.maximum_delta_squared_q48 {
        return Err(E::TrustRegion);
    }
    let digest = canonical_cell_head_digest_v1(
        prior.cell_id(),
        prior.generation(),
        prior.encoder_digest(),
        prior.input_width(),
        prior.action_width(),
        &weights,
        &bias,
        prior.abstain_threshold_q24(),
    );
    let candidate = CellHeadV1::new(
        prior.cell_id().clone(),
        prior.generation(),
        prior.encoder_digest(),
        digest,
        prior.input_width(),
        prior.action_width(),
        weights,
        bias,
        prior.abstain_threshold_q24(),
    )
    .map_err(|_| E::ParameterRange)?;
    Ok(HeadRidgeSolutionV1 {
        candidate,
        statistics_digest: statistics.digest,
        source_head_digest: prior.head_digest(),
        maximum_normal_residual_q72: maximum_residual,
        per_action_error_upper_q24: maximum_error,
        delta_squared_q48: delta_squared,
    })
}

fn solve_factor(lower: &[f64], rhs: &mut [f64]) {
    let width = rhs.len();
    for row in 0..width {
        for col in 0..row {
            rhs[row] -= lower[row * width + col] * rhs[col];
        }
        rhs[row] /= lower[row * width + row];
    }
    for row in (0..width).rev() {
        for col in row + 1..width {
            rhs[row] -= lower[col * width + row] * rhs[col];
        }
        rhs[row] /= lower[row * width + row];
    }
}

#[cfg(test)]
#[path = "head_ridge_tests.rs"]
mod tests;
