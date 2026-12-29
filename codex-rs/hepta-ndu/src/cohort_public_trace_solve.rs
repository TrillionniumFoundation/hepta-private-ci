//! Reverse evaluation uses only private, validated full-source memberships.

use super::*;

pub(super) fn evaluate(owner: &mut EpisodePublicTraceV1) -> Result<(), PublicTraceErrorV1> {
    owner.charge(256)?;
    if !owner.preparation.complete {
        return Err(PublicTraceErrorV1::NotPrepared);
    }
    let context = owner
        .preparation
        .context
        .as_ref()
        .ok_or(PublicTraceErrorV1::Identity)?;
    let preference = context.held_preference();
    let source = owner
        .preparation
        .digest
        .ok_or(PublicTraceErrorV1::Identity)?;
    let count = owner.preparation.nodes.len();
    if count == 0 || count > MAX_NODES {
        return Err(PublicTraceErrorV1::Shape);
    }
    owner.charge(
        (count
            * (std::mem::size_of::<Option<RiccatiIntervalV1>>()
                + std::mem::size_of::<PublicTraceValuationAttemptV1>())) as u64,
    )?;
    owner.values = vec![None; count];
    owner.attempts = Vec::with_capacity(count);
    for node in (0..count).rev() {
        owner.charge(128)?;
        let mass = u32::try_from(owner.preparation.nodes[node].members.len())
            .map_err(|_| PublicTraceErrorV1::Arithmetic)?;
        let children = owner.preparation.nodes[node].children.len();
        let duration = match owner.preparation.nodes[node].children.first() {
            Some(&child) => owner.preparation.nodes[child]
                .at
                .tick
                .checked_sub(owner.preparation.nodes[node].at.tick)
                .ok_or(PublicTraceErrorV1::Membership)?,
            None => 0,
        };
        let attempt = owner.attempts.len();
        owner.attempts.push(PublicTraceValuationAttemptV1 {
            node,
            mass,
            accumulated_mass: 0,
            lower_sum: 0,
            upper_sum: 0,
            arithmetic: None,
        });
        if children == 0 {
            for position in 0..mass as usize {
                owner.charge(32)?;
                let row = owner.preparation.nodes[node].members[position];
                let value = *owner
                    .preparation
                    .terminal_values
                    .get(row)
                    .ok_or(PublicTraceErrorV1::Membership)?;
                accumulate(owner, attempt, 1, value)?;
            }
        } else {
            for position in 0..children {
                owner.charge(64)?;
                let child = owner.preparation.nodes[node].children[position];
                if child <= node {
                    return Err(PublicTraceErrorV1::Membership);
                }
                let value = owner
                    .values
                    .get(child)
                    .copied()
                    .flatten()
                    .ok_or(PublicTraceErrorV1::Incomplete)?;
                let child_mass = u32::try_from(owner.preparation.nodes[child].members.len())
                    .map_err(|_| PublicTraceErrorV1::Arithmetic)?;
                accumulate(owner, attempt, child_mass, value)?;
            }
        }
        let sums = &owner.attempts[attempt];
        if mass == 0 || sums.accumulated_mass != mass {
            return Err(PublicTraceErrorV1::Membership);
        }
        let (lower, upper) = (sums.lower_sum, sums.upper_sum);
        owner.charge(crate::COHORT_NUMERIC_WORK_V2)?;
        let arithmetic = crate::riccati_common_clock::transport_counted_sums_v2(
            preference, duration, mass, lower, upper,
        )
        .map_err(PublicTraceErrorV1::Numeric)?;
        // Save a real result before the post-work cancellation/failure check.
        owner.values[node] = Some(arithmetic.value);
        owner.attempts[attempt].arithmetic = Some(arithmetic);
        owner.charge(0)?;
    }
    owner.charge(128)?;
    let value = owner.values[0].ok_or(PublicTraceErrorV1::Incomplete)?;
    owner.receipt = Some(PublicTraceValuationReceiptV1 {
        source,
        value,
        original_records: u32::try_from(owner.preparation.records.len())
            .map_err(|_| PublicTraceErrorV1::Arithmetic)?,
        transport_calls: u32::try_from(owner.attempts.len())
            .map_err(|_| PublicTraceErrorV1::Arithmetic)?,
    });
    Ok(())
}

fn accumulate(
    owner: &mut EpisodePublicTraceV1,
    attempt: usize,
    mass: u32,
    value: RiccatiIntervalV1,
) -> Result<(), PublicTraceErrorV1> {
    owner.charge(64)?;
    let state = &mut owner.attempts[attempt];
    let accumulated = state
        .accumulated_mass
        .checked_add(mass)
        .ok_or(PublicTraceErrorV1::Arithmetic)?;
    let lower = i128::from(value.lower.raw())
        .checked_mul(i128::from(mass))
        .and_then(|value| state.lower_sum.checked_add(value))
        .ok_or(PublicTraceErrorV1::Arithmetic)?;
    let upper = i128::from(value.upper.raw())
        .checked_mul(i128::from(mass))
        .and_then(|value| state.upper_sum.checked_add(value))
        .ok_or(PublicTraceErrorV1::Arithmetic)?;
    if accumulated > state.mass {
        return Err(PublicTraceErrorV1::Membership);
    }
    state.accumulated_mass = accumulated;
    state.lower_sum = lower;
    state.upper_sum = upper;
    Ok(())
}
