//! Bounded exact integer improvement of a represented ridge solution.
//!
//! Only unit-coordinate steps that strictly reduce the same fixed objective are
//! accepted. This is separate from the V1 campaign replay/serialization path.
//! It grants no publication, adoption, training-data permission, or reward.

use super::AnchoredHeadPriorV1;
use super::AnchoredHeadRidgeErrorV1;
use super::AnchoredHeadSolutionV1;
use super::Q;
use super::solve_anchored_head_ridge_v1;
use crate::HeadStatisticsV1;
use crate::MAX_CELL_HEAD_Q24_V1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use std::fmt;

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum AnchoredHeadPolishErrorV1 {
    InvalidSweepLimit,
    Ridge(AnchoredHeadRidgeErrorV1),
    ArithmeticOverflow,
}

impl fmt::Display for AnchoredHeadPolishErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{self:?}")
    }
}
impl std::error::Error for AnchoredHeadPolishErrorV1 {}

/// A numerical proposal with its exact improvement over the initial Q24 words.
/// `initial_solution` retains the original continuous solve's residual report.
/// This type is intentionally distinct from an adopted head or V1 campaign.
#[derive(Clone, Debug, PartialEq)]
pub struct AnchoredHeadPolishV1 {
    pub initial_solution: AnchoredHeadSolutionV1,
    pub action_parameters_q24: Vec<i64>,
    pub normal_residual_q72: Vec<i128>,
    pub edit_squared_l2_q48: u128,
    /// Reduction of sum-squared error plus anchored penalty, scaled by Q^4.
    /// The objective uses a sum, with no factor of 1/2 and no sample averaging.
    pub objective_decrease_q96: u128,
    pub accepted_unit_steps: usize,
    pub completed_sweeps: u8,
    /// True only after a complete sweep with no improving feasible unit step.
    /// It is not a claim of global integer optimality.
    pub coordinatewise_stable: bool,
    pub candidate_digest: Digest32,
}

impl AnchoredHeadPolishV1 {
    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
}

/// Solve the fixed-prior objective, then perform at most 16 exact Q24 sweeps.
///
/// Each trial changes one represented word by one. Box bounds and the original
/// squared-L2 budget must both remain satisfied. No rejected or withdrawn data
/// is used as a fallback; every proposal starts from this input's original solve.
/// This does not change the V1 solver, campaign, or payload recomputation rules.
pub fn solve_anchored_head_polished_v1(
    statistics: &HeadStatisticsV1,
    prior: &AnchoredHeadPriorV1,
    maximum_delta_l2_q24: u64,
    maximum_sweeps: u8,
) -> Result<AnchoredHeadPolishV1, AnchoredHeadPolishErrorV1> {
    use AnchoredHeadPolishErrorV1 as E;
    if !(1..=16).contains(&maximum_sweeps) {
        return Err(E::InvalidSweepLimit);
    }
    let initial_solution = solve_anchored_head_ridge_v1(
        statistics,
        prior,
        maximum_delta_l2_q24,
    ).map_err(E::Ridge)?;
    let width = statistics.contract().feature_width + 1;
    let mut hessian = statistics.gram_q48().to_vec();
    for i in 0..width {
        hessian[i * width + i] += i128::from(prior.lambda_q24) * i128::from(Q);
    }
    let mut words = initial_solution.action_parameters_q24.clone();
    let mut residual = initial_solution.normal_residual_q72.clone();
    let mut edit_squared_l2_q48 = initial_solution.edit_squared_l2_q48;
    let budget_squared = u128::from(maximum_delta_l2_q24).pow(2);
    let mut objective_decrease_q96 = 0_u128;
    let mut accepted_unit_steps = 0;
    let mut completed_sweeps = 0;
    let mut coordinatewise_stable = false;
    for sweep in 0..maximum_sweeps {
        let accepted_before = accepted_unit_steps;
        for index in 0..words.len() {
            let coordinate = index % width;
            let step = -residual[index].signum();
            if step == 0 {
                continue;
            }
            let next = i128::from(words[index]) + step;
            if !(-i128::from(MAX_CELL_HEAD_Q24_V1)..=i128::from(MAX_CELL_HEAD_Q24_V1)).contains(&next) {
                continue;
            }
            // H=Gram+lambda*Q I, r=H*z-Q*RHS-lambda*Q*z0.
            // Q^4*(L(z+d e_i)-L(z))=2*d*r_i+H_ii for d in {-1,1}.
            let change = residual[index]
                .checked_mul(2 * step)
                .and_then(|value| value.checked_add(hessian[coordinate * width + coordinate]))
                .ok_or(E::ArithmeticOverflow)?;
            if change >= 0 {
                continue;
            }
            let anchor = i128::from(prior.parameters_q24[index]);
            let old_distance = (i128::from(words[index]) - anchor).unsigned_abs().pow(2);
            let new_distance = (next - anchor).unsigned_abs().pow(2);
            let next_edit = edit_squared_l2_q48
                .checked_sub(old_distance)
                .and_then(|value| value.checked_add(new_distance))
                .ok_or(E::ArithmeticOverflow)?;
            if next_edit > budget_squared {
                continue;
            }
            words[index] = next as i64;
            edit_squared_l2_q48 = next_edit;
            let action_start = index - coordinate;
            for row in 0..width {
                residual[action_start + row] = residual[action_start + row]
                    .checked_add(step * hessian[row * width + coordinate])
                    .ok_or(E::ArithmeticOverflow)?;
            }
            objective_decrease_q96 = objective_decrease_q96
                .checked_add(change.unsigned_abs())
                .ok_or(E::ArithmeticOverflow)?;
            accepted_unit_steps += 1;
        }
        completed_sweeps = sweep + 1;
        if accepted_before == accepted_unit_steps {
            coordinatewise_stable = true;
            break;
        }
    }
    // Valid moments <=2^70, words <=2^27, width <=65 imply |r|<2^104
    // and each unit change has magnitude <2^106. <=16*16*65 such changes
    // keep the accumulated exact decrease below 2^121.
    // The full objective can exceed i128, so it is never formed here.
    let mut bytes = b"hepta.head-ridge.exact-unit-polish.q24.v1\0".to_vec();
    bytes.extend_from_slice(initial_solution.candidate_digest.as_array());
    bytes.push(maximum_sweeps);
    for word in &words {
        bytes.extend_from_slice(&word.to_be_bytes());
    }
    Ok(AnchoredHeadPolishV1 {
        initial_solution,
        action_parameters_q24: words,
        normal_residual_q72: residual,
        edit_squared_l2_q48,
        objective_decrease_q96,
        accepted_unit_steps,
        completed_sweeps,
        coordinatewise_stable,
        candidate_digest: Digest32::of_bytes(&bytes),
    })
}

#[cfg(test)]
#[path = "anchored_head_polish_tests.rs"]
mod tests;
