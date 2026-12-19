//! Complete request aggregation through bounded HIA frames.
//!
//! Typed validation retains its original order. Global update ordinals preserve
//! the first domain error when independent candidates are evaluated in batches.

use std::collections::BTreeMap;

use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;
use codex_utils_hia_native::NativeAbiError;

use super::CandidateAccumulator;
use super::ValidatedEvaluationPolicy;
use super::prepare_contribution;
use crate::AggregationOperator;
use crate::AxisValue;
use crate::FeasibilityPosture;
use crate::NduError;
use crate::UtilityContribution;
use crate::UtilityProfile;

const MAX_SLOTS: usize = 80;
const MAX_UPDATES_PER_FRAME: usize = 32768;
const HEADER_WORDS: usize = 6;

#[derive(Clone, Copy, Eq, Ord, PartialEq, PartialOrd)]
enum Category {
    Utility,
    Risk,
    Resource,
    Uncertainty,
}

struct Slot {
    category: Category,
    axis: StableId,
    operator: AggregationOperator,
}

struct Update {
    slot: usize,
    value: i64,
    ordinal: usize,
}

#[derive(Default)]
struct CandidatePlan {
    accumulator: CandidateAccumulator,
    slot_indices: BTreeMap<(Category, StableId), usize>,
    slots: Vec<Slot>,
    updates: Vec<Update>,
    states: Vec<Option<i64>>,
}

struct ChunkReply {
    states: Vec<Option<i64>>,
    failure: Option<(usize, NduError)>,
}

fn boundary(message: &str) -> NduError {
    NduError::NativeBoundary(message.to_owned())
}

pub(super) fn group_contributions(
    contributions: Vec<UtilityContribution>,
    profile: &UtilityProfile,
    policy: &ValidatedEvaluationPolicy,
) -> Result<BTreeMap<StableId, CandidateAccumulator>, NduError> {
    group_with(
        contributions,
        profile,
        policy,
        codex_utils_hia_native::ndu_aggregation,
    )
}

fn group_with(
    contributions: Vec<UtilityContribution>,
    profile: &UtilityProfile,
    policy: &ValidatedEvaluationPolicy,
    mut invoke: impl FnMut(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
) -> Result<BTreeMap<StableId, CandidateAccumulator>, NduError> {
    let mut plans: BTreeMap<StableId, CandidatePlan> = BTreeMap::new();
    let mut ordinal = 0;
    let mut metadata_failure = None;
    for contribution in contributions {
        if let Err(error) = prepare(&mut plans, contribution, profile, policy, &mut ordinal) {
            metadata_failure = Some(error);
            break;
        }
    }

    let mut earliest_failure: Option<(usize, NduError)> = None;
    for plan in plans.values_mut() {
        if let Some(failure) = execute_candidate(plan, &mut invoke)? {
            if earliest_failure
                .as_ref()
                .is_none_or(|first| failure.0 < first.0)
            {
                earliest_failure = Some(failure);
            }
        }
    }
    if let Some((_, error)) = earliest_failure {
        return Err(error);
    }
    if let Some(error) = metadata_failure {
        return Err(error);
    }

    let mut grouped = BTreeMap::new();
    for (candidate, mut plan) in plans {
        for (slot, value) in plan.slots.into_iter().zip(plan.states) {
            let value =
                value.ok_or_else(|| boundary("native aggregation left an accepted slot absent"))?;
            let target = match slot.category {
                Category::Utility => &mut plan.accumulator.utility,
                Category::Risk => &mut plan.accumulator.risk,
                Category::Resource => &mut plan.accumulator.resource,
                Category::Uncertainty => &mut plan.accumulator.uncertainty,
            };
            target.insert(slot.axis, FixedQ32::from_raw(value));
        }
        grouped.insert(candidate, plan.accumulator);
    }
    Ok(grouped)
}

fn prepare(
    plans: &mut BTreeMap<StableId, CandidatePlan>,
    contribution: UtilityContribution,
    profile: &UtilityProfile,
    policy: &ValidatedEvaluationPolicy,
    ordinal: &mut usize,
) -> Result<(), NduError> {
    let (contribution, digest) = prepare_contribution(contribution, profile)?;
    let candidate = contribution.candidate_id.clone();
    let plan = plans.entry(candidate.clone()).or_default();
    if !plan
        .accumulator
        .organs
        .insert(contribution.organ_id.clone())
    {
        return Err(NduError::DuplicateOrganContribution {
            candidate: candidate.to_string(),
            organ: contribution.organ_id.to_string(),
        });
    }
    plan.accumulator.hard_violation |=
        contribution.feasibility == FeasibilityPosture::HardConstraintViolation;
    append_values(
        plan,
        Category::Utility,
        contribution.utility,
        &policy.utility,
        ordinal,
    )?;
    append_values(
        plan,
        Category::Risk,
        contribution.risk,
        &policy.risk,
        ordinal,
    )?;
    append_values(
        plan,
        Category::Resource,
        contribution.resource,
        &policy.resource,
        ordinal,
    )?;
    append_values(
        plan,
        Category::Uncertainty,
        contribution.uncertainty,
        &policy.uncertainty,
        ordinal,
    )?;
    plan.accumulator.support_digests.push(digest);
    Ok(())
}

fn append_values(
    plan: &mut CandidatePlan,
    category: Category,
    values: Vec<AxisValue>,
    rules: &BTreeMap<StableId, AggregationOperator>,
    ordinal: &mut usize,
) -> Result<(), NduError> {
    for value in values {
        let operator = rules
            .get(&value.axis)
            .copied()
            .ok_or_else(|| NduError::MissingAggregationRule(value.axis.to_string()))?;
        let key = (category, value.axis.clone());
        let slot = if let Some(index) = plan.slot_indices.get(&key) {
            *index
        } else {
            if plan.slots.len() == MAX_SLOTS {
                return Err(boundary(
                    "native aggregation exceeds the admitted slot bound",
                ));
            }
            let index = plan.slots.len();
            plan.slots.push(Slot {
                category,
                axis: value.axis,
                operator,
            });
            plan.slot_indices.insert(key, index);
            plan.states.push(None);
            index
        };
        plan.updates.push(Update {
            slot,
            value: value.value.raw(),
            ordinal: *ordinal,
        });
        *ordinal = ordinal.checked_add(1).ok_or(NduError::Arithmetic)?;
    }
    Ok(())
}

fn operator_code(operator: AggregationOperator) -> u64 {
    match operator {
        AggregationOperator::Sum => 1,
        AggregationOperator::Maximum => 2,
        AggregationOperator::Minimum => 3,
        AggregationOperator::RequireEqual => 4,
    }
}

fn execute_candidate(
    plan: &mut CandidatePlan,
    invoke: &mut impl FnMut(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
) -> Result<Option<(usize, NduError)>, NduError> {
    if plan.updates.is_empty() {
        let reply = execute_chunk(&plan.slots, &plan.states, &[], invoke)?;
        plan.states = reply.states;
        return Ok(reply.failure);
    }
    for updates in plan.updates.chunks(MAX_UPDATES_PER_FRAME) {
        let reply = execute_chunk(&plan.slots, &plan.states, updates, invoke)?;
        plan.states = reply.states;
        if reply.failure.is_some() {
            return Ok(reply.failure);
        }
    }
    Ok(None)
}

fn execute_chunk(
    slots: &[Slot],
    states: &[Option<i64>],
    updates: &[Update],
    invoke: &mut impl FnMut(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
) -> Result<ChunkReply, NduError> {
    if slots.len() > MAX_SLOTS
        || states.len() != slots.len()
        || updates.len() > MAX_UPDATES_PER_FRAME
    {
        return Err(boundary("native aggregation input shape differs"));
    }
    let mut source = Vec::with_capacity(32 + 24 * slots.len() + 16 * updates.len());
    for word in [1, slots.len() as u64, updates.len() as u64, 0] {
        source.extend_from_slice(&word.to_le_bytes());
    }
    for (slot, state) in slots.iter().zip(states) {
        for word in [
            operator_code(slot.operator),
            u64::from(state.is_some()),
            state.unwrap_or(0) as u64,
        ] {
            source.extend_from_slice(&word.to_le_bytes());
        }
    }
    for update in updates {
        if update.slot >= slots.len() {
            return Err(boundary("native aggregation update slot differs"));
        }
        source.extend_from_slice(&(update.slot as u64).to_le_bytes());
        source.extend_from_slice(&update.value.to_le_bytes());
    }
    let mut output = vec![0xa5; (HEADER_WORDS + 2 * slots.len()) * 8];
    let mut workspace = vec![0; 16 * slots.len()];
    let written = invoke(&source, &mut output, &mut workspace)
        .map_err(|error| boundary(&format!("native aggregation failed: {error}")))?
        as usize;
    if written != output.len() {
        return Err(boundary("native aggregation reply length differs"));
    }
    let words = output
        .chunks_exact(8)
        .map(|word| {
            word.try_into()
                .map(u64::from_le_bytes)
                .map_err(|_| boundary("truncated native aggregation reply"))
        })
        .collect::<Result<Vec<_>, _>>()?;
    decode(slots, states, updates, &words)
}

fn decode(
    slots: &[Slot],
    before: &[Option<i64>],
    updates: &[Update],
    words: &[u64],
) -> Result<ChunkReply, NduError> {
    if words.len() != HEADER_WORDS + 2 * slots.len()
        || words[0] != 1
        || words[1] != slots.len() as u64
        || words[5] != 0
        || before.len() != slots.len()
    {
        return Err(boundary("native aggregation reply binding differs"));
    }
    let status = words[2];
    let applied = usize::try_from(words[3])
        .map_err(|_| boundary("native aggregation update count differs"))?;
    let failed_slot = words[4];
    match status {
        0 if applied == updates.len() && failed_slot == u64::MAX => {}
        1 | 2 if applied < updates.len() && failed_slot == updates[applied].slot as u64 => {}
        _ => return Err(boundary("native aggregation status or extent differs")),
    }
    let mut changed = vec![false; slots.len()];
    for update in &updates[..applied] {
        let flag = changed
            .get_mut(update.slot)
            .ok_or_else(|| boundary("native aggregation update binding differs"))?;
        *flag = true;
    }
    let mut states = Vec::with_capacity(slots.len());
    for (index, (old, changed)) in before.iter().zip(changed).enumerate() {
        let present = words[HEADER_WORDS + 2 * index];
        let value = words[HEADER_WORDS + 2 * index + 1] as i64;
        if present != u64::from(old.is_some() || changed)
            || (present == 0 && value != 0)
            || (!changed && old.unwrap_or(0) != value)
        {
            return Err(boundary("native aggregation accepted state shape differs"));
        }
        states.push((present == 1).then_some(value));
    }
    let failure = if status == 0 {
        None
    } else {
        let update = &updates[applied];
        let slot = slots
            .get(update.slot)
            .ok_or_else(|| boundary("native aggregation failed slot differs"))?;
        let current = states[update.slot]
            .ok_or_else(|| boundary("native aggregation failed an absent slot"))?;
        let error = match (status, slot.operator) {
            (1, AggregationOperator::Sum) if current.checked_add(update.value).is_none() => {
                NduError::Arithmetic
            }
            (2, AggregationOperator::RequireEqual) if current != update.value => {
                NduError::AggregationConflict(slot.axis.to_string())
            }
            _ => return Err(boundary("native aggregation domain error differs")),
        };
        Some((update.ordinal, error))
    };
    Ok(ChunkReply { states, failure })
}

#[cfg(test)]
#[path = "aggregation_native_tests.rs"]
mod tests;
