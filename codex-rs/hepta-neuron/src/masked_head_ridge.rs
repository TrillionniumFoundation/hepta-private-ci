//! A bounded numerical candidate followed by exact deployment-word verification.

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use crate::CellHeadV1;
use crate::MAX_CELL_HEAD_Q24_V1;
use crate::canonical_cell_head_digest_v1;
use super::MaskedHeadLearningErrorV1 as Error;
use super::MaskedHeadStatisticsV1;
use super::Q24;
use super::add_product;

#[path = "masked_head_single_row.rs"]
mod single_row;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct MaskedHeadRidgeConfigV1 {
    /// lambda = P / 2^24, with 1 <= P <= 8 * 2^24. Bias is regularized too.
    pub lambda_q24: u32,
    /// Maximum integer upper bound on the deployed row's Euclidean parameter
    /// error in Q24 raw units, relative to this exact empirical ridge minimizer.
    pub maximum_parameter_error_q24: u64,
}

/// How this new fit bounds the deployed action row's parameter error.
/// Historical v1 fit records are not reinterpreted or rewritten.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum MaskedHeadParameterErrorMethodV1 {
    ResidualL1,
    SingleRowExact,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct MaskedHeadActionFitV1 {
    pub action_id: StableId,
    pub sample_count: u32,
    /// None for an unobserved, byte-preserved prior row.
    pub residual_l1: Option<i128>,
    pub parameter_error_bound_q24: Option<u64>,
    /// None only when the action is unobserved and no solve was attempted.
    pub parameter_error_method: Option<MaskedHeadParameterErrorMethodV1>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct MaskedHeadRidgeFitV1 {
    pub candidate: CellHeadV1,
    pub statistics_digest: Digest32,
    pub config: MaskedHeadRidgeConfigV1,
    pub actions: Vec<MaskedHeadActionFitV1>,
    pub fit_digest: Digest32,
    pub authority: AuthorityPosture,
}

/// Per observed action, solve mean squared error plus lambda times distance to
/// the base row, including bias. The contract's prior digest must name that
/// exact base head. Only the A action rows may change; all other rows and the
/// abstain threshold are preserved. Returns a candidate, never a live update.
///
/// One sample uses the checked exact rank-one solution and direct Q24 error;
/// multiple samples retain the Cholesky proposal and integer residual bound.
/// Both paths preserve the actual deployment residual as a diagnostic. New
/// fits use the v2 digest domain, including the explicit error-bound method.
pub fn solve_masked_head_ridge_v1(
    statistics: &MaskedHeadStatisticsV1,
    base: &CellHeadV1,
    config: MaskedHeadRidgeConfigV1,
) -> Result<MaskedHeadRidgeFitV1, Error> {
    statistics.contract.require_head(base).map_err(Error::Contract)?;
    if statistics.contract.prior_digest != base.head_digest() { return Err(Error::InvalidPrior); }
    if config.lambda_q24 == 0 || u64::from(config.lambda_q24) > MAX_CELL_HEAD_Q24_V1 as u64
        || config.maximum_parameter_error_q24 > MAX_CELL_HEAD_Q24_V1 as u64
    { return Err(Error::InvalidConfig); }
    let generation = base.generation().next().map_err(|_| Error::GenerationOverflow)?;
    let width = base.input_width();
    let dimension = width + 1;
    let mut weights = base.weights_q24().to_vec();
    let mut bias = base.bias_q24().to_vec();
    let mut actions = Vec::with_capacity(base.action_width());
    for (action, count) in statistics.counts.iter().copied().enumerate() {
        let mut diagnostic = MaskedHeadActionFitV1 {
            action_id: statistics.contract.action_ids[action].clone(), sample_count: count,
            residual_l1: None, parameter_error_bound_q24: None, parameter_error_method: None,
        };
        if count != 0 {
            let prior: Vec<_> = base.weights_q24()[action * width..(action + 1) * width]
                .iter().copied().chain([base.bias_q24()[action]]).collect();
            let gram = &statistics.gram_q48[action * dimension * dimension..(action + 1) * dimension * dimension];
            let rhs = &statistics.rhs_q48[action * dimension..(action + 1) * dimension];
            let (deployed, direct_bound) = if count == 1 {
                let proposal = single_row::propose(gram, rhs, statistics.target_square_q48[action],
                    &prior, count, config.lambda_q24)?;
                (proposal.deployed, Some(proposal.parameter_error_bound_q24))
            } else {
                let normalization = f64::from(count) * (Q24 as f64) * (Q24 as f64);
                let lambda = f64::from(config.lambda_q24) / Q24 as f64;
                let mut matrix: Vec<f64> = gram.iter().map(|x| *x as f64 / normalization).collect();
                let mut target = Vec::with_capacity(dimension);
                for (i, h) in rhs.iter().enumerate() {
                    matrix[i * dimension + i] += lambda;
                    target.push(*h as f64 / normalization + lambda * prior[i] as f64 / Q24 as f64);
                }
                let solved = cholesky_solve(&matrix, target)?;
                let deployed = solved.iter().map(|x| {
                    let raw = (*x * Q24 as f64).round_ties_even();
                    if !raw.is_finite() || raw.abs() > MAX_CELL_HEAD_Q24_V1 as f64 {
                        Err(Error::ParameterRange)
                    } else { Ok(raw as i64) }
                }).collect::<Result<Vec<_>, _>>()?;
                (deployed, None)
            };
            let floor = i128::from(count).checked_mul(i128::from(config.lambda_q24))
                .and_then(|x| x.checked_mul(i128::from(Q24))).ok_or(Error::Arithmetic)?;
            if floor <= 0 { return Err(Error::InvalidConfig); }
            let residual = deployed_residual_l1(gram, rhs, &prior, &deployed, floor)?;
            let (bound, method) = if let Some(bound) = direct_bound {
                if bound > config.maximum_parameter_error_q24 { return Err(Error::ResidualBound); }
                (bound, MaskedHeadParameterErrorMethodV1::SingleRowExact)
            } else {
                let maximum = i128::from(config.maximum_parameter_error_q24).checked_mul(floor)
                    .ok_or(Error::Arithmetic)?;
                if residual > maximum { return Err(Error::ResidualBound); }
                // ceil(s/floor) without the potentially overflowing s + floor - 1.
                let bound = (residual / floor).checked_add(i128::from(residual % floor != 0))
                    .ok_or(Error::Arithmetic)?;
                (u64::try_from(bound).map_err(|_| Error::Arithmetic)?, MaskedHeadParameterErrorMethodV1::ResidualL1)
            };
            weights[action * width..(action + 1) * width].copy_from_slice(&deployed[..width]);
            bias[action] = deployed[width];
            diagnostic.residual_l1 = Some(residual);
            diagnostic.parameter_error_bound_q24 = Some(bound);
            diagnostic.parameter_error_method = Some(method);
        }
        actions.push(diagnostic);
    }
    let head_digest = canonical_cell_head_digest_v1(base.cell_id(), generation, base.encoder_digest(),
        width, base.action_width(), &weights, &bias, base.abstain_threshold_q24());
    let candidate = CellHeadV1::new(base.cell_id().clone(), generation, base.encoder_digest(),
        head_digest, width, base.action_width(), weights, bias, base.abstain_threshold_q24()).map_err(Error::Head)?;
    let statistics_digest = statistics.digest()?;
    let mut bytes = b"hepta.masked-head.ridge.mean-q24.bias-prior.v2".to_vec();
    for digest in [statistics_digest, base.head_digest(), head_digest] { bytes.extend_from_slice(digest.as_array()); }
    bytes.extend_from_slice(&config.lambda_q24.to_be_bytes());
    bytes.extend_from_slice(&config.maximum_parameter_error_q24.to_be_bytes());
    for action in &actions {
        bytes.extend_from_slice(&action.sample_count.to_be_bytes());
        bytes.push(match action.parameter_error_method {
            None => 0,
            Some(MaskedHeadParameterErrorMethodV1::ResidualL1) => 1,
            Some(MaskedHeadParameterErrorMethodV1::SingleRowExact) => 2,
        });
        if let (Some(residual), Some(bound)) = (action.residual_l1, action.parameter_error_bound_q24) {
            bytes.extend_from_slice(&residual.to_be_bytes());
            bytes.extend_from_slice(&bound.to_be_bytes());
        }
    }
    Ok(MaskedHeadRidgeFitV1 { candidate, statistics_digest, config, actions,
        fit_digest: Digest32::of_bytes(&bytes), authority: AuthorityPosture::DENY_ALL })
}

fn cholesky_solve(matrix: &[f64], mut rhs: Vec<f64>) -> Result<Vec<f64>, Error> {
    let n = rhs.len();
    let mut lower = vec![0.0; n * n];
    for i in 0..n {
        for j in 0..=i {
            let sum: f64 = (0..j).map(|k| lower[i * n + k] * lower[j * n + k]).sum();
            let remaining = matrix[i * n + j] - sum;
            if !remaining.is_finite() || (i == j && remaining <= 0.0) { return Err(Error::Numerical); }
            lower[i * n + j] = if i == j { remaining.sqrt() } else { remaining / lower[j * n + j] };
        }
    }
    for i in 0..n {
        let sum: f64 = (0..i).map(|j| lower[i * n + j] * rhs[j]).sum();
        rhs[i] = (rhs[i] - sum) / lower[i * n + i];
    }
    for i in (0..n).rev() {
        let sum: f64 = (i + 1..n).map(|j| lower[j * n + i] * rhs[j]).sum();
        rhs[i] = (rhs[i] - sum) / lower[i * n + i];
    }
    if rhs.iter().any(|x| !x.is_finite()) { return Err(Error::Numerical); }
    Ok(rhs)
}

fn deployed_residual_l1(
    gram: &[i128], rhs: &[i128], prior: &[i64], deployed: &[i64],
    floor: i128,
) -> Result<i128, Error> {
    // Integer normal equation: (G + NPQ I)t = Qh + NPQ t0.
    // The private Gram is PSD, so G + NPQ I has smallest eigenvalue >= NPQ.
    let n = deployed.len();
    let mut residual_l1 = 0_i128;
    for (i, h) in rhs.iter().copied().enumerate() {
        let mut residual = h.checked_mul(i128::from(Q24))
            .and_then(i128::checked_neg).ok_or(Error::Arithmetic)?;
        for (j, parameter) in deployed.iter().copied().enumerate() {
            add_product(&mut residual, gram[i * n + j], i128::from(parameter))?;
        }
        let delta = i128::from(deployed[i]).checked_sub(i128::from(prior[i])).ok_or(Error::Arithmetic)?;
        add_product(&mut residual, floor, delta)?;
        residual_l1 = residual.checked_abs().and_then(|x| residual_l1.checked_add(x))
            .ok_or(Error::Arithmetic)?;
    }
    Ok(residual_l1)
}
