//! Exact, unregularized, single-action coordinate proposals on provided rows.
//!
//! Declared actions, objective/prior digests and evidence do not establish target
//! truth or a zero numerical prior. This solver explicitly minimizes the plain
//! squared error. It grants no publication, selection or adoption authority.

use std::error::Error;
use std::fmt;

use codex_hepta_neuron::CellHeadAnalysisErrorV1;
use codex_hepta_neuron::CellHeadDecodeErrorV1;
use codex_hepta_neuron::CellHeadError;
use codex_hepta_neuron::CellHeadPairBoundsV1;
use codex_hepta_neuron::CellHeadV1;
use codex_hepta_neuron::HeadLearningErrorV1;
use codex_hepta_neuron::HeadStatisticsV1;
use codex_hepta_neuron::HeadTrainingRowV1;
use codex_hepta_neuron::MAX_CELL_HEAD_Q24_V1;
use codex_hepta_neuron::analyze_cell_head_pair_v1;
use codex_hepta_neuron::decode_cell_head_canonical_v1;
use codex_hepta_plasticity::ParameterDeltaV2;
use codex_hepta_types::Digest32;
use codex_hepta_types::Digest32Builder;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::CellHeadCandidateErrorV1;
use crate::CellHeadParameterAddressV1;
use crate::CellHeadParameterEditV1;
use crate::CellHeadRowV1;
use crate::materialize_cell_head_candidate_v1;

#[path = "cell_head_coordinate_evaluation.rs"]
mod evaluation;
pub use evaluation::CellHeadCoordinateLossV1;
pub use evaluation::evaluate_cell_head_coordinate_rows_v1;

const SCALE: i128 = 1 << 24;

/// Caller-declared coordinate and numerical limits, without an owner token.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadCoordinateRequestV1 {
    pub expected_base_head_digest: Digest32,
    pub candidate_generation: Generation,
    pub action_id: StableId,
    pub address: CellHeadParameterAddressV1,
    pub layer_id: StableId,
    pub parameter_id: StableId,
    pub lower_bound: FixedQ32,
    pub upper_bound: FixedQ32,
    pub evidence_digest: Digest32,
    pub output_difference_budget_q24: u64,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CellHeadCoordinateDispositionV1 {
    NoSignal,
    NoChange,
    SurrogateNotImproved,
    Proposed,
}

/// Exact moments and feasible integer optimization; no empirical-loss claim.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadCoordinateDecisionV1 {
    pub disposition: CellHeadCoordinateDispositionV1,
    pub gram_diagonal_q48: i128,
    pub residual_q72: i128,
    pub feasible_step_q24: [i64; 2],
    pub step_q24: Option<i64>,
    pub surrogate_numerator_change: Option<i128>,
}

/// Immutable data/request binding and decoded candidate, if a step was proposed.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadCoordinateProposalV1 {
    base: CellHeadV1,
    contract_digest: Digest32,
    rows_digest: Digest32,
    statistics_digest: Digest32,
    proposal_digest: Digest32,
    sample_count: usize,
    action: usize,
    decision: CellHeadCoordinateDecisionV1,
    bounds: Option<CellHeadPairBoundsV1>,
}

impl CellHeadCoordinateProposalV1 {
    pub fn decision(&self) -> &CellHeadCoordinateDecisionV1 {
        &self.decision
    }
    pub fn base_head(&self) -> &CellHeadV1 {
        &self.base
    }
    pub fn bounds(&self) -> Option<&CellHeadPairBoundsV1> {
        self.bounds.as_ref()
    }
    pub fn rows_digest(&self) -> Digest32 {
        self.rows_digest
    }
    pub fn statistics_digest(&self) -> Digest32 {
        self.statistics_digest
    }
    pub fn proposal_digest(&self) -> Digest32 {
        self.proposal_digest
    }
    pub fn candidate_head(&self) -> Option<&CellHeadV1> {
        self.bounds
            .as_ref()
            .map(CellHeadPairBoundsV1::candidate_head)
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CellHeadCoordinateErrorV1 {
    InvalidRequest,
    EmptyStatistics,
    StatisticsMismatch,
    UnsupportedCoordinate,
    BaseOutputsOutOfRange,
    NoFeasibleStep,
    InconsistentStatistics,
    ArithmeticOverflow,
    CandidateBoundViolation,
    NoCandidate,
    RowsChanged,
    BatchMismatch,
    Learning(HeadLearningErrorV1),
    Materialize(CellHeadCandidateErrorV1),
    Decode(CellHeadDecodeErrorV1),
    Analysis(CellHeadAnalysisErrorV1),
    Evaluate(CellHeadError),
}

impl fmt::Display for CellHeadCoordinateErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{self:?}")
    }
}
impl Error for CellHeadCoordinateErrorV1 {}

/// Solve one action weight/bias coordinate using exact, rebuilt Gram/RHS.
///
/// The parent must succeed over the entire feature box. Bounds constrain the
/// Q32 increment; signed ceil/floor converts their endpoints exactly to Q24.
/// Ties prefer zero, then smaller absolute step, then smaller signed step.
/// NoSignal/NoChange/SurrogateNotImproved retain the original head and produce
/// no next generation. Proposed means actual loss still requires verification.
pub fn propose_cell_head_coordinate_v1(
    base: &CellHeadV1,
    statistics: &HeadStatisticsV1,
    rows: &[HeadTrainingRowV1],
    request: &CellHeadCoordinateRequestV1,
) -> Result<CellHeadCoordinateProposalV1, CellHeadCoordinateErrorV1> {
    use CellHeadCoordinateDispositionV1 as D;
    use CellHeadCoordinateErrorV1 as E;
    if rows.is_empty() || statistics.sample_count() == 0 {
        return Err(E::EmptyStatistics);
    }
    let contract = statistics.contract();
    contract.require_head(base).map_err(E::Learning)?;
    if &HeadStatisticsV1::from_rows(contract.clone(), rows).map_err(E::Learning)? != statistics {
        return Err(E::StatisticsMismatch);
    }
    if request.expected_base_head_digest != base.head_digest()
        || base.generation().next().ok() != Some(request.candidate_generation)
        || request.evidence_digest.is_zero()
        || request.lower_bound > request.upper_bound
    {
        return Err(E::InvalidRequest);
    }
    let (action, coordinate, factor) = match request.address {
        CellHeadParameterAddressV1::Weight {
            row: CellHeadRowV1::Action(action),
            feature,
        } if feature < base.input_width() => (action, feature, 8_i128),
        CellHeadParameterAddressV1::Bias {
            row: CellHeadRowV1::Action(action),
        } => (action, base.input_width(), 1_i128),
        _ => return Err(E::UnsupportedCoordinate),
    };
    if contract.action_ids.get(action) != Some(&request.action_id) {
        return Err(E::UnsupportedCoordinate);
    }
    if !analyze_cell_head_pair_v1(base, base)
        .map_err(E::Analysis)?
        .base_outputs_in_range()
    {
        return Err(E::BaseOutputsOutOfRange);
    }
    let parameters: Vec<_> = base.weights_q24()
        [action * base.input_width()..(action + 1) * base.input_width()]
        .iter()
        .copied()
        .chain([base.bias_q24()[action]])
        .map(i128::from)
        .collect();
    let old = parameters[coordinate];
    let remainder: i128 = parameters
        .iter()
        .enumerate()
        .filter(|(i, _)| *i != coordinate)
        .map(|(i, q)| q.abs() * if i == base.input_width() { 1 } else { 8 })
        .sum();
    let radius = (i128::from(MAX_CELL_HEAD_Q24_V1) - remainder) / factor;
    let lower_q32 = i128::from(request.lower_bound.raw());
    let lower = (-radius - old)
        .max(-i128::from(request.output_difference_budget_q24) / factor)
        .max(lower_q32.div_euclid(256) + i128::from(lower_q32.rem_euclid(256) != 0));
    let upper = (radius - old)
        .min(i128::from(request.output_difference_budget_q24) / factor)
        .min(i128::from(request.upper_bound.raw()).div_euclid(256));
    if lower > upper {
        return Err(E::NoFeasibleStep);
    }
    let width = parameters.len();
    let diagonal = statistics.gram_q48()[coordinate * width + coordinate];
    let dot = statistics.gram_q48()[coordinate * width..(coordinate + 1) * width]
        .iter()
        .zip(&parameters)
        .try_fold(0_i128, |sum, (g, q)| sum.checked_add(g.checked_mul(*q)?))
        .ok_or(E::ArithmeticOverflow)?;
    let residual = SCALE
        .checked_mul(statistics.rhs_q48()[action * width + coordinate])
        .and_then(|v| v.checked_sub(dot))
        .ok_or(E::ArithmeticOverflow)?;
    let mut decision = CellHeadCoordinateDecisionV1 {
        disposition: D::NoSignal,
        gram_diagonal_q48: diagonal,
        residual_q72: residual,
        feasible_step_q24: [
            i64::try_from(lower).map_err(|_| E::ArithmeticOverflow)?,
            i64::try_from(upper).map_err(|_| E::ArithmeticOverflow)?,
        ],
        step_q24: None,
        surrogate_numerator_change: None,
    };
    if diagonal == 0 {
        if residual != 0 {
            return Err(E::InconsistentStatistics);
        }
    } else {
        if diagonal < 0 {
            return Err(E::InconsistentStatistics);
        }
        let floor = residual.div_euclid(diagonal);
        let mut best = None;
        for step in [
            floor.clamp(lower, upper),
            floor
                .checked_add(1)
                .ok_or(E::ArithmeticOverflow)?
                .clamp(lower, upper),
        ] {
            let change = diagonal
                .checked_mul(step)
                .and_then(|v| v.checked_mul(step))
                .and_then(|v| {
                    residual
                        .checked_mul(step)
                        .and_then(|b| b.checked_mul(2))
                        .and_then(|b| v.checked_sub(b))
                })
                .ok_or(E::ArithmeticOverflow)?;
            let ranked = (change, step.abs(), step);
            if best.is_none_or(|previous| ranked < previous) {
                best = Some(ranked);
            }
        }
        let (change, _, step) = best.ok_or(E::InconsistentStatistics)?;
        decision.step_q24 = Some(i64::try_from(step).map_err(|_| E::ArithmeticOverflow)?);
        decision.surrogate_numerator_change = Some(change);
        decision.disposition = if step == 0 {
            D::NoChange
        } else if change >= 0 {
            D::SurrogateNotImproved
        } else {
            D::Proposed
        };
    }
    let contract_digest = contract.digest().map_err(E::Learning)?;
    let rows_digest = digest_rows(contract_digest, rows);
    let mut moments = Digest32Builder::default();
    moments.update(b"hepta.cell-head.coordinate-moments.v1");
    moments.update(rows_digest.as_array());
    for values in [statistics.gram_q48(), statistics.rhs_q48()] {
        moments.update(&(values.len() as u64).to_be_bytes());
        for value in values {
            moments.update(&value.to_be_bytes());
        }
    }
    let statistics_digest = moments.finish();
    let mut binding = Digest32Builder::default();
    binding.update(b"hepta.cell-head.coordinate-proposal.v1");
    let base_bytes = base.canonical_bytes();
    binding.update(&(base_bytes.len() as u64).to_be_bytes());
    binding.update(&base_bytes);
    binding.update(statistics_digest.as_array());
    binding.update(request.expected_base_head_digest.as_array());
    binding.update(&request.candidate_generation.get().to_be_bytes());
    for id in [&request.action_id, &request.layer_id, &request.parameter_id] {
        binding.update(&(id.as_str().len() as u64).to_be_bytes());
        binding.update(id.as_str().as_bytes());
    }
    for value in [
        action as u64,
        coordinate as u64,
        request.output_difference_budget_q24,
    ] {
        binding.update(&value.to_be_bytes());
    }
    binding.update(&request.lower_bound.raw().to_be_bytes());
    binding.update(&request.upper_bound.raw().to_be_bytes());
    binding.update(request.evidence_digest.as_array());
    let bounds = if decision.disposition == D::Proposed {
        let step = decision.step_q24.ok_or(E::InconsistentStatistics)?;
        let edit = CellHeadParameterEditV1 {
            address: request.address,
            delta: ParameterDeltaV2 {
                layer_id: request.layer_id.clone(),
                parameter_id: request.parameter_id.clone(),
                delta: FixedQ32::from_raw(step.checked_mul(256).ok_or(E::ArithmeticOverflow)?),
                lower_bound: request.lower_bound,
                upper_bound: request.upper_bound,
                evidence_digest: request.evidence_digest,
            },
        };
        let candidate = materialize_cell_head_candidate_v1(
            base,
            request.expected_base_head_digest,
            request.candidate_generation,
            &[edit],
        )
        .map_err(E::Materialize)?;
        let decoded = decode_cell_head_canonical_v1(
            &candidate.head().canonical_bytes(),
            candidate.head().head_digest(),
        )
        .map_err(E::Decode)?;
        let bounds = analyze_cell_head_pair_v1(base, &decoded).map_err(E::Analysis)?;
        if !bounds.candidate_outputs_in_range()
            || bounds.action_rows()[action].absolute_difference_bound_q24
                > request.output_difference_budget_q24
        {
            return Err(E::CandidateBoundViolation);
        }
        binding.update(candidate.request_digest().as_array());
        binding.update(decoded.head_digest().as_array());
        Some(bounds)
    } else {
        None
    };
    Ok(CellHeadCoordinateProposalV1 {
        base: base.clone(),
        contract_digest,
        rows_digest,
        statistics_digest,
        proposal_digest: binding.finish(),
        sample_count: rows.len(),
        action,
        decision,
        bounds,
    })
}

fn digest_rows(contract_digest: Digest32, rows: &[HeadTrainingRowV1]) -> Digest32 {
    let mut digest = Digest32Builder::default();
    digest.update(b"hepta.cell-head.coordinate-ordered-rows.v1");
    digest.update(contract_digest.as_array());
    digest.update(&(rows.len() as u64).to_be_bytes());
    for row in rows {
        digest.update(row.sample_id.as_array());
        for values in [&row.features_q24, &row.targets_q24] {
            digest.update(&(values.len() as u64).to_be_bytes());
            for value in values {
                digest.update(&value.to_be_bytes());
            }
        }
    }
    digest.finish()
}

#[cfg(test)]
#[path = "cell_head_coordinate_tests.rs"]
mod tests;
