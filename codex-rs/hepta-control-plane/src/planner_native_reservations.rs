//! Verify canonical reservations and exact arithmetic without computing a replacement plan.
use super::super::PlannerError;
use super::super::ResourceReservationV1;
use super::PlanResult;
use super::codec;
use super::reply;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

pub(super) fn decode(
    values: &[ResourceReservationV1],
    source: &[u8],
    output: &[u8],
) -> PlanResult<Vec<(StableId, FixedQ32)>> {
    let result = reply::open(source, output)?;
    let status = result.header[2];
    if !matches!(status, 0 | 18 | 19) || result.header[4] != 0 || result.header[6] != 0 {
        // Arithmetic is unreachable after nonnegative floor <= endowment admission.
        return Err("reservation header");
    }
    let order = reply::permutation(&result.body[..256], values.len(), 32, |a, b| {
        values[a].axis.cmp(&values[b].axis)
    })?;
    let duplicate = order
        .windows(2)
        .position(|pair| values[pair[0]].axis == values[pair[1]].axis)
        .map(|index| index + 1);
    let invalid = order.iter().position(|&index| {
        let value = &values[index];
        value.endowment < FixedQ32::ZERO
            || value.essential_floor < FixedQ32::ZERO
            || value.essential_floor > value.endowment
    });
    if status == 18 {
        if duplicate.map(|ordinal| ordinal as u64) != Some(result.header[3]) {
            return Err("reservation duplicate witness");
        }
    } else if duplicate.is_some() {
        return Err("reservation duplicate precedence");
    }
    if status == 19 {
        if invalid.map(|ordinal| ordinal as u64) != Some(result.header[3]) {
            return Err("reservation numeric witness");
        }
    } else if status == 0 && invalid.is_some() {
        return Err("reservation success domain");
    }
    if status != 0 {
        if result.header[5] != 0 || !reply::zero(&result.body[256..]) {
            return Err("reservation error body");
        }
        let ordinal = usize::try_from(result.header[3]).map_err(|_| "reservation ordinal")?;
        let axis = values[order[ordinal]].axis.to_string();
        return Ok(Err(if status == 18 {
            PlannerError::DuplicateResourceAxis(axis)
        } else {
            PlannerError::InvalidResourceReservation(axis)
        }));
    }
    if result.header[3] != 0
        || result.header[5] != values.len() as u64
        || !reply::zero(&result.body[256 + values.len() * 8..])
    {
        return Err("reservation success layout");
    }
    let mut available = Vec::with_capacity(values.len());
    for (ordinal, &index) in order.iter().enumerate() {
        let raw = codec::word(result.body, 256 + ordinal * 8);
        let amount = i64::try_from(raw).map_err(|_| "reservation available range")?;
        let value = &values[index];
        if amount.checked_add(value.essential_floor.raw()) != Some(value.endowment.raw()) {
            return Err("reservation arithmetic equality");
        }
        available.push((value.axis.clone(), FixedQ32::from_raw(amount)));
    }
    Ok(Ok(available))
}

pub(super) fn run(values: &[ResourceReservationV1]) -> PlanResult<Vec<(StableId, FixedQ32)>> {
    let source = codec::reservations(values);
    let output = codec::invoke(&source)?;
    decode(values, &source, &output)
}
