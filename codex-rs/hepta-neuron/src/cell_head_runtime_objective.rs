//! Exact actual-output loss over retained, bounded trajectory rows.
//! Uses the same native row arithmetic as CellHeadV1::evaluate, without
//! manufacturing a feature batch or granting inference/publication authority.
//! The source-head prior is fixed for this one-generation comparison.

use std::fmt;
use std::time::Instant;
use codex_hepta_types::{AuthorityPosture, Digest32, Digest32Builder};
use crate::{AnchoredHeadPriorV1, CellHeadError, CellHeadQ24ObjectiveChangeV1,
    CellHeadRidgeCandidateV1, CellHeadV1, HeadTrainingRowV1, TrajectoryHeadBatchV1};

const Q: i128 = 1 << 24;

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CellHeadRuntimeObjectiveErrorV1 {
    Binding,
    ArithmeticOverflow,
    Head(CellHeadError),
}
impl fmt::Display for CellHeadRuntimeObjectiveErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result { write!(f, "{self:?}") }
}
impl std::error::Error for CellHeadRuntimeObjectiveErrorV1 {}

/// Same actual rows, exact source/candidate identities, and no authority.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadRuntimeObjectiveChangeV1 {
    dataset_digest: Digest32,
    rows_digest: Digest32,
    source_head_digest: Digest32,
    candidate_head_digest: Digest32,
    source_data_loss_q48: i128,
    candidate_data_loss_q48: i128,
    change_q96: i128,
    digest: Digest32,
}
impl CellHeadRuntimeObjectiveChangeV1 {
    pub fn dataset_digest(&self) -> Digest32 { self.dataset_digest }
    pub fn rows_digest(&self) -> Digest32 { self.rows_digest }
    pub fn source_head_digest(&self) -> Digest32 { self.source_head_digest }
    pub fn candidate_head_digest(&self) -> Digest32 { self.candidate_head_digest }
    /// Sum of squared (actual raw action output - raw target), without averaging.
    pub fn source_data_loss_q48(&self) -> i128 { self.source_data_loss_q48 }
    pub fn candidate_data_loss_q48(&self) -> i128 { self.candidate_data_loss_q48 }
    /// Q^4 times the actual-output sum-square loss plus the fixed source prior.
    /// A strict decrease also implies strict data-SSE decrease: prior cost is
    /// zero at the source and nonnegative at the candidate.
    pub fn change_q96(&self) -> i128 { self.change_q96 }
    pub fn is_strict_decrease(&self) -> bool { self.change_q96 < 0 }
    pub fn digest(&self) -> Digest32 { self.digest }
    pub fn authority(&self) -> AuthorityPosture { AuthorityPosture::DENY_ALL }
}

/// Actual check work, also retained on rejection/failure. Head evaluations count
/// attempted action/value/uncertainty row-arithmetic calls, not Encoder calls;
/// an error may stop inside one call. On replay the result is old evidence and
/// every new-work counter/time is zero.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadRuntimeObjectiveAttemptV1 {
    checks: u64,
    rows_started: u64,
    rows_completed: u64,
    head_evaluations: u64,
    retained_rows_bytes: u64,
    elapsed_micros: u64,
    result: Result<CellHeadRuntimeObjectiveChangeV1, CellHeadRuntimeObjectiveErrorV1>,
}
impl CellHeadRuntimeObjectiveAttemptV1 {
    pub fn checks(&self) -> u64 { self.checks }
    pub fn rows_started(&self) -> u64 { self.rows_started }
    pub fn rows_completed(&self) -> u64 { self.rows_completed }
    pub fn head_evaluations(&self) -> u64 { self.head_evaluations }
    pub fn retained_rows_bytes(&self) -> u64 { self.retained_rows_bytes }
    pub fn elapsed_micros(&self) -> u64 { self.elapsed_micros }
    pub fn result(&self) -> &Result<CellHeadRuntimeObjectiveChangeV1, CellHeadRuntimeObjectiveErrorV1> {
        &self.result
    }
    /// Reuse computed evidence only; current owner/source admission stays external.
    pub fn for_receipt_replay(&self) -> Self {
        let mut replay = self.clone();
        replay.checks = 0;
        replay.rows_started = 0;
        replay.rows_completed = 0;
        replay.head_evaluations = 0;
        replay.elapsed_micros = 0;
        replay
    }
}

pub(crate) fn check_runtime_objective(
    source: &CellHeadV1,
    candidate: &CellHeadRidgeCandidateV1,
    dataset: &TrajectoryHeadBatchV1,
    lambda_q24: i64,
    represented: &CellHeadQ24ObjectiveChangeV1,
) -> CellHeadRuntimeObjectiveAttemptV1 {
    let started = Instant::now();
    let mut attempt = CellHeadRuntimeObjectiveAttemptV1 {
        checks: 1, rows_started: 0, rows_completed: 0, head_evaluations: 0,
        retained_rows_bytes: dataset.retained_rows_bytes(), elapsed_micros: 0,
        result: Err(CellHeadRuntimeObjectiveErrorV1::Binding),
    };
    let result = (|| {
        use CellHeadRuntimeObjectiveErrorV1 as E;
        let contract = dataset.statistics().contract();
        let prior = AnchoredHeadPriorV1::from_cell_head(source, contract.action_ids.clone(), lambda_q24)
            .map_err(|_| E::Binding)?;
        let statistics = dataset.statistics().digest().map_err(|_| E::Binding)?;
        if !represented.is_strict_decrease()
            || represented.contract_digest() != contract.digest().map_err(|_| E::Binding)?
            || represented.statistics_digest() != statistics
            || represented.source_head_digest() != source.head_digest()
            || represented.candidate_head_digest() != candidate.head().head_digest()
            || represented.candidate_digest() != candidate.candidate_digest()
            || candidate.declaration().contract != *contract
            || contract.prior_digest != prior.digest()
            || dataset.rows().len() != dataset.statistics().sample_count()
        {
            return Err(E::Binding);
        }
        let (source_loss, candidate_loss, change, rows_digest) = losses_on_rows(
            source, candidate.head(), dataset.rows(), lambda_q24, &mut attempt,
        )?;
        let mut digest = Digest32Builder::default();
        digest.update(b"hepta.cell-head.actual-output-objective-change.q24.v1\0");
        for pin in [dataset.digest(), rows_digest, represented.digest(), source.head_digest(),
            candidate.head().head_digest(), candidate.candidate_digest()]
        {
            digest.update(pin.as_array());
        }
        for value in [source_loss, candidate_loss, change] { digest.update(&value.to_be_bytes()); }
        Ok(CellHeadRuntimeObjectiveChangeV1 {
            dataset_digest: dataset.digest(), rows_digest,
            source_head_digest: source.head_digest(), candidate_head_digest: candidate.head().head_digest(),
            source_data_loss_q48: source_loss, candidate_data_loss_q48: candidate_loss,
            change_q96: change, digest: digest.finish(),
        })
    })();
    attempt.result = result;
    attempt.elapsed_micros = u64::try_from(started.elapsed().as_nanos().div_ceil(1000)).unwrap_or(u64::MAX);
    attempt
}

// Private numerical primitive: the production caller supplies only the exact
// rows owned by TrajectoryHeadBatchV1. Tests also cover the general numerical
// ten-row example without pretending its +/-1 targets are one-hot trajectories.
fn losses_on_rows(
    source: &CellHeadV1,
    candidate: &CellHeadV1,
    rows: &[HeadTrainingRowV1],
    lambda_q24: i64,
    attempt: &mut CellHeadRuntimeObjectiveAttemptV1,
) -> Result<(i128, i128, i128, Digest32), CellHeadRuntimeObjectiveErrorV1> {
    use CellHeadRuntimeObjectiveErrorV1 as E;
    let mut source_loss = 0_i128;
    let mut candidate_loss = 0_i128;
    let mut digest = Digest32Builder::default();
    digest.update(b"hepta.cell-head.actual-output-rows.q24.v1\0");
    digest.update(&(rows.len() as u64).to_be_bytes());
    for row in rows {
        attempt.rows_started += 1;
        if row.features_q24.len() != source.input_width()
            || row.targets_q24.len() != source.action_width()
        {
            return Err(E::Binding);
        }
        attempt.head_evaluations += 1;
        let before = source.evaluate_rows_q24(&row.features_q24).map_err(E::Head)?;
        attempt.head_evaluations += 1;
        let after = candidate.evaluate_rows_q24(&row.features_q24).map_err(E::Head)?;
        for (action, target) in row.targets_q24.iter().enumerate() {
            let old_error = i128::from(before[action]) - i128::from(*target);
            let new_error = i128::from(after[action]) - i128::from(*target);
            source_loss = source_loss.checked_add(old_error.checked_mul(old_error)
                .ok_or(E::ArithmeticOverflow)?).ok_or(E::ArithmeticOverflow)?;
            candidate_loss = candidate_loss.checked_add(new_error.checked_mul(new_error)
                .ok_or(E::ArithmeticOverflow)?).ok_or(E::ArithmeticOverflow)?;
        }
        digest.update(row.sample_id.as_array());
        for values in [&row.features_q24, &row.targets_q24] {
            digest.update(&(values.len() as u64).to_be_bytes());
            for value in values { digest.update(&value.to_be_bytes()); }
        }
        attempt.rows_completed += 1;
    }
    let mut edit_squared = 0_i128;
    let width = source.input_width();
    for action in 0..source.action_width() {
        for coordinate in 0..=width {
            let (old, new) = if coordinate == width {
                (source.bias_q24()[action], candidate.bias_q24()[action])
            } else {
                (source.weights_q24()[action * width + coordinate],
                 candidate.weights_q24()[action * width + coordinate])
            };
            let delta = i128::from(new) - i128::from(old);
            edit_squared = edit_squared.checked_add(delta.checked_mul(delta)
                .ok_or(E::ArithmeticOverflow)?).ok_or(E::ArithmeticOverflow)?;
        }
    }
    let prior = i128::from(lambda_q24).checked_mul(Q)
        .and_then(|value| value.checked_mul(edit_squared)).ok_or(E::ArithmeticOverflow)?;
    let change = candidate_loss.checked_sub(source_loss)
        .and_then(|value| value.checked_mul(Q * Q))
        .and_then(|value| value.checked_add(prior)).ok_or(E::ArithmeticOverflow)?;
    Ok((source_loss, candidate_loss, change, digest.finish()))
}

#[cfg(test)]
#[path = "cell_head_runtime_objective_tests.rs"]
pub(crate) mod tests;
