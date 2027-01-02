//! Deterministic action-conditioned transition/outcome model for qualification.
//!
//! This tabular baseline estimates only combinations present in an immutable
//! dataset. Unsupported state/action pairs return OOD instead of extrapolating.
//! Synthetic predictions remain marked as model output and never become factual
//! outcome evidence or selection authority.

use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::error::Error as StdError;
use std::fmt;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;

use crate::WorkControlError;
use crate::WorkControlV1;

#[cfg(feature = "hia-native")]
#[path = "world_model_statistics_native.rs"]
mod statistics_native;

#[cfg(feature = "hia-native")]
#[path = "world_model_probabilities_native.rs"]
mod probabilities_native;

pub(crate) const MAX_COMPATIBILITY_SAMPLES: usize = 16_384;
pub(crate) const MAX_QUALIFIED_SAMPLES: usize = 65_536;
const MAX_STATE_ACTIONS: usize = 16_384;
const MAX_BRANCHES_PER_STATE_ACTION: usize = 1_024;
const Q32_SCALE: u64 = 1_u64 << 32;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct WorldModelSampleV1 {
    pub sample_id: StableId,
    pub state_id: StableId,
    pub action_id: StableId,
    pub next_state_id: StableId,
    pub outcome: FixedQ32,
    pub evidence_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TransitionBranchV1 {
    pub next_state_id: StableId,
    pub count: u32,
    pub probability: ProbabilityQ32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TransitionEstimateV1 {
    pub state_id: StableId,
    pub action_id: StableId,
    pub sample_count: u32,
    pub mean_outcome: FixedQ32,
    pub branches: Vec<TransitionBranchV1>,
    pub estimate_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TabularWorldModelV1 {
    pub model_id: StableId,
    pub dataset_digest: Digest32,
    pub estimates: Vec<TransitionEstimateV1>,
    pub model_digest: Digest32,
    pub authority: AuthorityPosture,
    // Owned by fitting, so public inspection fields cannot silently change the
    // values authenticated by the training digests before inference.
    prediction_integrity: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct WorldModelPredictionV1 {
    pub model_id: StableId,
    pub dataset_digest: Digest32,
    pub state_id: StableId,
    pub action_id: StableId,
    pub mean_outcome: FixedQ32,
    pub branches: Vec<TransitionBranchV1>,
    pub estimate_digest: Digest32,
    pub synthetic: bool,
    pub authority: AuthorityPosture,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum WorldModelError {
    EmptyDigest(&'static str),
    EmptyDataset,
    SampleLimit,
    DuplicateSample(String),
    DuplicateEvidence,
    InvalidOutcome,
    StateActionLimit,
    BranchLimit,
    UnsupportedStateAction,
    WorkControl(WorkControlError),
    InvalidModel,
    Arithmetic,
}

impl fmt::Display for WorldModelError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for WorldModelError {
    fn source(&self) -> Option<&(dyn StdError + 'static)> {
        match self {
            Self::WorkControl(error) => Some(error),
            _ => None,
        }
    }
}

impl From<WorkControlError> for WorldModelError {
    fn from(value: WorkControlError) -> Self {
        Self::WorkControl(value)
    }
}

#[derive(Default)]
struct Group {
    #[cfg(not(feature = "hia-native"))]
    outcome_sum: i128,
    #[cfg(feature = "hia-native")]
    statistics: statistics_native::Statistics,
    count: u32,
    next_counts: BTreeMap<StableId, u32>,
    sample_digests: Vec<Digest32>,
}

/// Compatibility fit with a reduced default ceiling.
pub fn fit_transition_model(
    model_id: StableId,
    dataset_digest: Digest32,
    samples: Vec<WorldModelSampleV1>,
) -> Result<TabularWorldModelV1, WorldModelError> {
    fit_transition_model_inner(
        model_id,
        dataset_digest,
        samples,
        /*control*/ None,
        MAX_COMPATIBILITY_SAMPLES,
    )
}

/// Qualification-scale fit with cancellation, deadline and operation budget.
pub fn fit_transition_model_controlled_v3(
    model_id: StableId,
    dataset_digest: Digest32,
    samples: Vec<WorldModelSampleV1>,
    control: &WorkControlV1,
) -> Result<TabularWorldModelV1, WorldModelError> {
    fit_transition_model_inner(
        model_id,
        dataset_digest,
        samples,
        Some(control),
        MAX_QUALIFIED_SAMPLES,
    )
}

fn fit_transition_model_inner(
    model_id: StableId,
    dataset_digest: Digest32,
    mut samples: Vec<WorldModelSampleV1>,
    control: Option<&WorkControlV1>,
    sample_limit: usize,
) -> Result<TabularWorldModelV1, WorldModelError> {
    checkpoint(control, /*completed_operations*/ 0)?;
    require_digest(dataset_digest, "world-model dataset")?;
    if samples.is_empty() {
        return Err(WorldModelError::EmptyDataset);
    }
    if samples.len() > sample_limit {
        return Err(WorldModelError::SampleLimit);
    }
    samples.sort_by(|left, right| left.sample_id.cmp(&right.sample_id));
    if let Some(adjacent) = samples
        .windows(2)
        .find(|adjacent| adjacent[0].sample_id == adjacent[1].sample_id)
    {
        return Err(WorldModelError::DuplicateSample(
            adjacent[0].sample_id.to_string(),
        ));
    }

    let mut seen_evidence = BTreeSet::new();
    let mut groups: BTreeMap<(StableId, StableId), Group> = BTreeMap::new();
    for (sample_index, sample) in samples.iter().enumerate() {
        if sample_index % 1_024 == 0 {
            checkpoint(control, sample_index)?;
        }
        require_digest(sample.evidence_digest, "world-model sample evidence")?;
        if !seen_evidence.insert(sample.evidence_digest) {
            return Err(WorldModelError::DuplicateEvidence);
        }
        if !(-FixedQ32::ONE.raw()..=FixedQ32::ONE.raw()).contains(&sample.outcome.raw()) {
            return Err(WorldModelError::InvalidOutcome);
        }
        let group = groups
            .entry((sample.state_id.clone(), sample.action_id.clone()))
            .or_default();
        #[cfg(feature = "hia-native")]
        {
            group.count = group.statistics.push(sample.outcome)?;
        }
        #[cfg(not(feature = "hia-native"))]
        {
            group.outcome_sum = group
                .outcome_sum
                .checked_add(i128::from(sample.outcome.raw()))
                .ok_or(WorldModelError::Arithmetic)?;
            group.count = group
                .count
                .checked_add(1)
                .ok_or(WorldModelError::Arithmetic)?;
        }
        group
            .next_counts
            .entry(sample.next_state_id.clone())
            .and_modify(|count| *count += 1)
            .or_insert(1);
        group.sample_digests.push(digest_sample(sample));
        if group.next_counts.len() > MAX_BRANCHES_PER_STATE_ACTION {
            return Err(WorldModelError::BranchLimit);
        }
        if groups.len() > MAX_STATE_ACTIONS {
            return Err(WorldModelError::StateActionLimit);
        }
    }

    let mut estimates = Vec::with_capacity(groups.len());
    for (group_index, ((state_id, action_id), group)) in groups.into_iter().enumerate() {
        if group_index % 256 == 0 {
            checkpoint(
                control,
                samples
                    .len()
                    .checked_add(group_index)
                    .ok_or(WorldModelError::Arithmetic)?,
            )?;
        }
        #[cfg(feature = "hia-native")]
        let mean_outcome = group.statistics.mean()?;
        #[cfg(not(feature = "hia-native"))]
        let mean_outcome = FixedQ32::from_raw(round_ratio_i128(
            group.outcome_sum,
            i128::from(group.count),
        )?);
        #[cfg(not(feature = "hia-native"))]
        let branches = exact_probabilities(group.count, group.next_counts)?;
        #[cfg(feature = "hia-native")]
        let branches = probabilities_native::project(group.count, group.next_counts)?;
        let estimate_digest = digest_estimate(
            &state_id,
            &action_id,
            group.count,
            mean_outcome,
            &branches,
            &group.sample_digests,
        )?;
        estimates.push(TransitionEstimateV1 {
            state_id,
            action_id,
            sample_count: group.count,
            mean_outcome,
            branches,
            estimate_digest,
        });
    }
    checkpoint(
        control,
        samples
            .len()
            .checked_add(estimates.len())
            .ok_or(WorldModelError::Arithmetic)?,
    )?;

    let mut bytes = b"hepta.bellman-operator.tabular-world-model.v2".to_vec();
    push_id(&mut bytes, &model_id);
    bytes.extend_from_slice(dataset_digest.as_array());
    bytes.extend_from_slice(
        &u32::try_from(estimates.len())
            .map_err(|_| WorldModelError::Arithmetic)?
            .to_be_bytes(),
    );
    for estimate in &estimates {
        bytes.extend_from_slice(estimate.estimate_digest.as_array());
    }
    let mut model = TabularWorldModelV1 {
        model_id,
        dataset_digest,
        estimates,
        model_digest: Digest32::of_bytes(&bytes),
        authority: AuthorityPosture::DENY_ALL,
        prediction_integrity: Digest32::ZERO,
    };
    model.prediction_integrity = digest_prediction_surface(&model);
    Ok(model)
}

pub fn predict_transition(
    model: &TabularWorldModelV1,
    state_id: &StableId,
    action_id: &StableId,
) -> Result<WorldModelPredictionV1, WorldModelError> {
    validate_prediction_model(model)?;
    let index = model
        .estimates
        .binary_search_by(|estimate| {
            (&estimate.state_id, &estimate.action_id).cmp(&(state_id, action_id))
        })
        .map_err(|_| WorldModelError::UnsupportedStateAction)?;
    let estimate = &model.estimates[index];
    Ok(WorldModelPredictionV1 {
        model_id: model.model_id.clone(),
        dataset_digest: model.dataset_digest,
        state_id: estimate.state_id.clone(),
        action_id: estimate.action_id.clone(),
        mean_outcome: estimate.mean_outcome,
        branches: estimate.branches.clone(),
        estimate_digest: estimate.estimate_digest,
        synthetic: true,
        authority: AuthorityPosture::DENY_ALL,
    })
}

fn checkpoint(
    control: Option<&WorkControlV1>,
    completed_operations: usize,
) -> Result<(), WorldModelError> {
    if let Some(control) = control {
        control.checkpoint(
            u64::try_from(completed_operations).map_err(|_| WorldModelError::Arithmetic)?,
        )?;
    }
    Ok(())
}

fn validate_prediction_model(model: &TabularWorldModelV1) -> Result<(), WorldModelError> {
    if model.estimates.is_empty() || model.estimates.len() > MAX_STATE_ACTIONS {
        return Err(WorldModelError::InvalidModel);
    }
    let mut total_samples = 0_u64;
    for estimate in &model.estimates {
        if estimate.branches.is_empty()
            || estimate.branches.len() > MAX_BRANCHES_PER_STATE_ACTION
            || estimate.sample_count == 0
        {
            return Err(WorldModelError::InvalidModel);
        }
        total_samples += u64::from(estimate.sample_count);
        // Every retained branch must have occurred at least once. These caps
        // bound all work before serializing the public prediction surface.
        if estimate.branches.len() > estimate.sample_count as usize
            || total_samples > MAX_QUALIFIED_SAMPLES as u64
        {
            return Err(WorldModelError::InvalidModel);
        }
    }
    if model.prediction_integrity.is_zero()
        || digest_prediction_surface(model) != model.prediction_integrity
    {
        return Err(WorldModelError::InvalidModel);
    }
    Ok(())
}

fn digest_prediction_surface(model: &TabularWorldModelV1) -> Digest32 {
    let mut bytes = b"hepta.bellman-operator.world-model-inference.v1".to_vec();
    push_id(&mut bytes, &model.model_id);
    bytes.extend_from_slice(model.dataset_digest.as_array());
    bytes.extend_from_slice(model.model_digest.as_array());
    bytes.extend_from_slice(&(model.estimates.len() as u32).to_be_bytes());
    for estimate in &model.estimates {
        push_id(&mut bytes, &estimate.state_id);
        push_id(&mut bytes, &estimate.action_id);
        bytes.extend_from_slice(&estimate.sample_count.to_be_bytes());
        bytes.extend_from_slice(&estimate.mean_outcome.raw().to_be_bytes());
        bytes.extend_from_slice(estimate.estimate_digest.as_array());
        bytes.extend_from_slice(&(estimate.branches.len() as u32).to_be_bytes());
        for branch in &estimate.branches {
            push_id(&mut bytes, &branch.next_state_id);
            bytes.extend_from_slice(&branch.count.to_be_bytes());
            bytes.extend_from_slice(&branch.probability.raw().to_be_bytes());
        }
    }
    Digest32::of_bytes(&bytes)
}

#[cfg(any(not(feature = "hia-native"), test))]
fn exact_probabilities(
    total: u32,
    counts: BTreeMap<StableId, u32>,
) -> Result<Vec<TransitionBranchV1>, WorldModelError> {
    let denominator = u128::from(total);
    let mut rows = Vec::with_capacity(counts.len());
    let mut assigned = 0_u64;
    for (next_state_id, count) in counts {
        let numerator = u128::from(count)
            .checked_mul(u128::from(Q32_SCALE))
            .ok_or(WorldModelError::Arithmetic)?;
        let base =
            u64::try_from(numerator / denominator).map_err(|_| WorldModelError::Arithmetic)?;
        let remainder = numerator % denominator;
        assigned = assigned
            .checked_add(base)
            .ok_or(WorldModelError::Arithmetic)?;
        rows.push((next_state_id, count, base, remainder));
    }
    let leftover = Q32_SCALE
        .checked_sub(assigned)
        .ok_or(WorldModelError::Arithmetic)?;
    let mut remainder_order = (0..rows.len()).collect::<Vec<_>>();
    remainder_order.sort_by(|left, right| {
        rows[*right]
            .3
            .cmp(&rows[*left].3)
            .then_with(|| rows[*left].0.cmp(&rows[*right].0))
    });
    let leftover_count = usize::try_from(leftover).map_err(|_| WorldModelError::Arithmetic)?;
    if leftover_count > remainder_order.len() {
        return Err(WorldModelError::Arithmetic);
    }
    for index in remainder_order.into_iter().take(leftover_count) {
        rows[index].2 = rows[index]
            .2
            .checked_add(1)
            .ok_or(WorldModelError::Arithmetic)?;
    }
    let mut branches = Vec::with_capacity(rows.len());
    let mut check_sum = 0_u64;
    for (next_state_id, count, raw_probability, _) in rows {
        check_sum = check_sum
            .checked_add(raw_probability)
            .ok_or(WorldModelError::Arithmetic)?;
        let probability =
            ProbabilityQ32::from_raw(raw_probability).map_err(|_| WorldModelError::Arithmetic)?;
        branches.push(TransitionBranchV1 {
            next_state_id,
            count,
            probability,
        });
    }
    if check_sum != Q32_SCALE {
        return Err(WorldModelError::Arithmetic);
    }
    Ok(branches)
}

fn digest_estimate(
    state_id: &StableId,
    action_id: &StableId,
    sample_count: u32,
    mean_outcome: FixedQ32,
    branches: &[TransitionBranchV1],
    sample_digests: &[Digest32],
) -> Result<Digest32, WorldModelError> {
    let mut bytes = b"hepta.bellman-operator.transition-estimate.v2".to_vec();
    push_id(&mut bytes, state_id);
    push_id(&mut bytes, action_id);
    bytes.extend_from_slice(&sample_count.to_be_bytes());
    bytes.extend_from_slice(&mean_outcome.raw().to_be_bytes());
    bytes.extend_from_slice(
        &u32::try_from(branches.len())
            .map_err(|_| WorldModelError::Arithmetic)?
            .to_be_bytes(),
    );
    for branch in branches {
        push_id(&mut bytes, &branch.next_state_id);
        bytes.extend_from_slice(&branch.count.to_be_bytes());
        bytes.extend_from_slice(&branch.probability.raw().to_be_bytes());
    }
    bytes.extend_from_slice(
        &u32::try_from(sample_digests.len())
            .map_err(|_| WorldModelError::Arithmetic)?
            .to_be_bytes(),
    );
    for digest in sample_digests {
        bytes.extend_from_slice(digest.as_array());
    }
    Ok(Digest32::of_bytes(&bytes))
}

fn digest_sample(sample: &WorldModelSampleV1) -> Digest32 {
    let mut bytes = b"hepta.bellman-operator.world-model-sample.v2".to_vec();
    for id in [
        &sample.sample_id,
        &sample.state_id,
        &sample.action_id,
        &sample.next_state_id,
    ] {
        push_id(&mut bytes, id);
    }
    bytes.extend_from_slice(&sample.outcome.raw().to_be_bytes());
    bytes.extend_from_slice(sample.evidence_digest.as_array());
    Digest32::of_bytes(&bytes)
}

#[cfg(any(not(feature = "hia-native"), test))]
fn round_ratio_i128(numerator: i128, denominator: i128) -> Result<i64, WorldModelError> {
    if denominator <= 0 {
        return Err(WorldModelError::Arithmetic);
    }
    let quotient = numerator / denominator;
    let remainder = numerator % denominator;
    let twice = remainder
        .checked_abs()
        .and_then(|value| value.checked_mul(2))
        .ok_or(WorldModelError::Arithmetic)?;
    let rounded = if twice > denominator || (twice == denominator && quotient % 2 != 0) {
        quotient
            .checked_add(numerator.signum())
            .ok_or(WorldModelError::Arithmetic)?
    } else {
        quotient
    };
    i64::try_from(rounded).map_err(|_| WorldModelError::Arithmetic)
}

fn require_digest(digest: Digest32, label: &'static str) -> Result<(), WorldModelError> {
    if digest.is_zero() {
        return Err(WorldModelError::EmptyDigest(label));
    }
    Ok(())
}

fn push_id(bytes: &mut Vec<u8>, value: &StableId) {
    let raw = value.as_str().as_bytes();
    bytes.extend_from_slice(&u32::try_from(raw.len()).unwrap_or(u32::MAX).to_be_bytes());
    bytes.extend_from_slice(raw);
}

#[cfg(test)]
#[path = "world_model_tests.rs"]
mod tests;
