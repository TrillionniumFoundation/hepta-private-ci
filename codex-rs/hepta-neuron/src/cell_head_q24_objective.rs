//! Exact represented-parameter objective change for an existing ridge candidate.
//!
//! This checks the original unit-weight squared loss and one fixed source-head
//! prior. It does not replace the ridge words with polished words, measure task
//! quality, authenticate observations, or grant publication/use/reward authority.
//! The objective precedes the separate integer truncation in head inference.

use std::fmt;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;

use crate::AnchoredHeadPriorV1;
use crate::CellHeadRidgeCandidateV1;
use crate::CellHeadV1;
use crate::HeadStatisticsV1;
use crate::anchored_head_ridge_objective_v1;

const Q: i128 = 1 << 24;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CellHeadQ24ObjectiveErrorV1 {
    Binding,
    ArithmeticOverflow,
}

impl fmt::Display for CellHeadQ24ObjectiveErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{self:?}")
    }
}
impl std::error::Error for CellHeadQ24ObjectiveErrorV1 {}

/// A computed difference, with exact model/statistics identity and no authority.
/// A negative change is strict improvement; zero includes changed but tied heads.
/// Intermediate and final signed i128 capacity is checked. Overflow is rejected,
/// never saturated, rounded, or interpreted as evidence for a candidate.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadQ24ObjectiveChangeV1 {
    contract_digest: Digest32,
    statistics_digest: Digest32,
    source_head_digest: Digest32,
    candidate_head_digest: Digest32,
    candidate_digest: Digest32,
    change_q96: i128,
    digest: Digest32,
}

impl CellHeadQ24ObjectiveChangeV1 {
    pub fn contract_digest(&self) -> Digest32 { self.contract_digest }
    pub fn statistics_digest(&self) -> Digest32 { self.statistics_digest }
    pub fn source_head_digest(&self) -> Digest32 { self.source_head_digest }
    pub fn candidate_head_digest(&self) -> Digest32 { self.candidate_head_digest }
    pub fn candidate_digest(&self) -> Digest32 { self.candidate_digest }
    /// Q^4 times L(candidate)-L(source), without 1/2 or sample averaging.
    pub fn change_q96(&self) -> i128 { self.change_q96 }
    pub fn is_strict_decrease(&self) -> bool { self.change_q96 < 0 }
    pub fn digest(&self) -> Digest32 { self.digest }
    pub fn authority(&self) -> AuthorityPosture { AuthorityPosture::DENY_ALL }
}

/// Evaluate both represented heads on the same statistics and source prior.
///
/// With raw augmented feature x (bias Q), raw target y, prior a and candidate z:
/// Q^4 L(z) = sum (x*z-Q*y)^2 + lambda_q24*Q*sum(z-a)^2.
/// Subtracting L(a) cancels the target-square constant. No floating arithmetic
/// or continuous-solve residual is used to determine the sign.
pub fn cell_head_ridge_q24_objective_change_v1(
    source: &CellHeadV1,
    candidate: &CellHeadRidgeCandidateV1,
    statistics: &HeadStatisticsV1,
    lambda_q24: i64,
) -> Result<CellHeadQ24ObjectiveChangeV1, CellHeadQ24ObjectiveErrorV1> {
    use CellHeadQ24ObjectiveErrorV1 as E;
    let declaration = candidate.declaration();
    let contract = &declaration.contract;
    let head = candidate.head();
    contract.require_head(source).map_err(|_| E::Binding)?;
    let prior = AnchoredHeadPriorV1::from_cell_head(
        source, contract.action_ids.clone(), lambda_q24,
    ).map_err(|_| E::Binding)?;
    let contract_digest = contract.digest().map_err(|_| E::Binding)?;
    let statistics_digest = statistics.digest().map_err(|_| E::Binding)?;
    if declaration.semantic_owner_record_digest.is_zero()
        || declaration.source_head_digest != source.head_digest()
        || statistics.contract() != contract
        || contract.objective_digest != anchored_head_ridge_objective_v1()
        || contract.prior_digest != prior.digest()
        || candidate.solution().contract_digest != contract_digest
        || candidate.solution().statistics_digest != statistics_digest
        || head.cell_id() != source.cell_id()
        || head.encoder_digest() != source.encoder_digest()
        || head.input_width() != source.input_width()
        || head.action_width() != source.action_width()
        || source.generation().get().checked_add(1) != Some(head.generation().get())
        || head.abstain_threshold_q24() != source.abstain_threshold_q24()
    {
        return Err(E::Binding);
    }
    let feature_width = source.input_width();
    let actions = source.action_width();
    if source.weights_q24()[actions * feature_width..] != head.weights_q24()[actions * feature_width..]
        || source.bias_q24()[actions..] != head.bias_q24()[actions..]
    {
        return Err(E::Binding);
    }
    let words = |head: &CellHeadV1| -> Vec<i64> {
        head.weights_q24().chunks_exact(feature_width).zip(head.bias_q24())
            .take(actions).flat_map(|(row, bias)| row.iter().copied().chain([*bias])).collect()
    };
    let before = words(source);
    let after = words(head);
    let width = feature_width + 1;
    let penalty = i128::from(lambda_q24).checked_mul(Q).ok_or(E::ArithmeticOverflow)?;
    let mut change_q96 = 0_i128;
    let mut squared_edit = 0_u128;
    for action in 0..actions {
        for i in 0..width {
            let index = action * width + i;
            let delta = i128::from(after[index]) - i128::from(before[index]);
            squared_edit = squared_edit.checked_add(delta.unsigned_abs().pow(2))
                .ok_or(E::ArithmeticOverflow)?;
            // d' G (z+a) - 2 Q d' RHS + lambda*Q d'd.
            let mut bracket = statistics.rhs_q48()[index].checked_mul(-2 * Q)
                .ok_or(E::ArithmeticOverflow)?;
            for j in 0..width {
                let pair = i128::from(after[action * width + j])
                    + i128::from(before[action * width + j]);
                let product = statistics.gram_q48()[i * width + j].checked_mul(pair)
                    .ok_or(E::ArithmeticOverflow)?;
                bracket = bracket.checked_add(product).ok_or(E::ArithmeticOverflow)?;
            }
            bracket = bracket.checked_add(penalty.checked_mul(delta).ok_or(E::ArithmeticOverflow)?)
                .ok_or(E::ArithmeticOverflow)?;
            let term = delta.checked_mul(bracket).ok_or(E::ArithmeticOverflow)?;
            change_q96 = change_q96.checked_add(term).ok_or(E::ArithmeticOverflow)?;
        }
    }
    if squared_edit > u128::from(candidate.maximum_delta_l2_q24()).pow(2) {
        return Err(E::Binding);
    }
    let mut bytes = b"hepta.cell-head.original-objective-change.q24.v1\0".to_vec();
    for pin in [contract_digest, statistics_digest, source.head_digest(),
        head.head_digest(), candidate.candidate_digest()]
    {
        bytes.extend_from_slice(pin.as_array());
    }
    bytes.extend_from_slice(&change_q96.to_be_bytes());
    Ok(CellHeadQ24ObjectiveChangeV1 {
        contract_digest, statistics_digest, source_head_digest: source.head_digest(),
        candidate_head_digest: head.head_digest(), candidate_digest: candidate.candidate_digest(),
        change_q96, digest: Digest32::of_bytes(&bytes),
    })
}
