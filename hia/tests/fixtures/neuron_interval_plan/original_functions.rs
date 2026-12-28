pub fn plan_hcsn_interval_v1(
    profile: &HcsnTimeProfileV1,
    identity: HcsnClockIdentityV1,
    previous: &HcsnClockCheckpointV1,
    end_micros: u64,
) -> Result<HcsnIntervalPlanV1, HcsnTimeError> {
    plan_interval_from_start(
        profile,
        identity,
        previous,
        previous.last_micros,
        end_micros,
    )
}

/// Plan one coarse worker block from a real, already committed clock anchor.
/// All entries retain that same `checkpoint_before`; only an integer cursor
/// advances internally. No intermediate state digest is invented or committed.
pub fn plan_hcsn_batch_v1(
    profile: &HcsnTimeProfileV1,
    identity: HcsnClockIdentityV1,
    initial: &HcsnClockCheckpointV1,
    ends: &[u64],
) -> Result<Vec<HcsnIntervalPlanV1>, HcsnTimeError> {
    if !(1..=MAX_BATCH_INTERVALS).contains(&ends.len()) {
        return Err(HcsnTimeError::InvalidBatch);
    }
    let mut start = initial.last_micros;
    let mut plans = Vec::with_capacity(ends.len());
    for end in ends {
        plans.push(plan_interval_from_start(
            profile, identity, initial, start, *end,
        )?);
        start = *end;
    }
    Ok(plans)
}

fn plan_interval_from_start(
    profile: &HcsnTimeProfileV1,
    identity: HcsnClockIdentityV1,
    previous: &HcsnClockCheckpointV1,
    start_micros: u64,
    end_micros: u64,
) -> Result<HcsnIntervalPlanV1, HcsnTimeError> {
    identity.validate()?;
    let profile_digest = profile.digest()?;
    if previous.identity != identity {
        return Err(HcsnTimeError::IdentityMismatch);
    }
    if previous.profile_digest != profile_digest {
        return Err(HcsnTimeError::ProfileMismatch);
    }
    previous
        .sequence
        .checked_add(1)
        .ok_or(HcsnTimeError::Arithmetic)?;
    let elapsed = end_micros
        .checked_sub(start_micros)
        .filter(|elapsed| *elapsed > 0)
        .ok_or(HcsnTimeError::NonIncreasingTime)?;
    if elapsed > profile.maximum_gap_micros {
        return Err(HcsnTimeError::GapExceeded);
    }
    end_micros
        .checked_add(profile.forecast_horizon_micros)
        .ok_or(HcsnTimeError::Arithmetic)?;
    let (substep_micros, substeps) = match profile.integration {
        HcsnIntegrationV1::ValueKernel => (elapsed, 1),
        HcsnIntegrationV1::PopulationGrid {
            step_micros,
            max_substeps,
        } => {
            if !elapsed.is_multiple_of(step_micros) {
                return Err(HcsnTimeError::GridMisaligned);
            }
            let steps = elapsed / step_micros;
            if steps > u64::from(max_substeps) {
                return Err(HcsnTimeError::SubstepLimit);
            }
            (step_micros, steps as u32)
        }
        HcsnIntegrationV1::PopulationAge {
            max_step_micros,
            max_substeps,
        } => {
            // Cohort releases can add further boundaries. The native clock
            // rejects an already impossible budget; the worker performs the
            // complete state-dependent admission before building the graph.
            if elapsed.div_ceil(max_step_micros) > u64::from(max_substeps) {
                return Err(HcsnTimeError::SubstepLimit);
            }
            (max_step_micros, max_substeps)
        }
    };
    Ok(HcsnIntervalPlanV1 {
        schema_version: 1,
        start_micros,
        end_micros,
        elapsed_micros: elapsed,
        substep_micros,
        substeps,
        forecast_horizon_micros: profile.forecast_horizon_micros,
        profile_digest: profile_digest.to_string(),
        checkpoint_before: previous.digest.to_string(),
    })
}

/// Produce clock metadata after the caller validates real backend execution.
/// This pure function does not acknowledge, write or promote the candidate.
pub fn commit_hcsn_interval_v1(
    profile: &HcsnTimeProfileV1,
    identity: HcsnClockIdentityV1,
    previous: &HcsnClockCheckpointV1,
    plan: &HcsnIntervalPlanV1,
    state_digest: Digest32,
) -> Result<HcsnClockCheckpointV1, HcsnTimeError> {
    if *plan != plan_hcsn_interval_v1(profile, identity, previous, plan.end_micros)? {
        return Err(HcsnTimeError::PlanMismatch);
    }
    advance_clock(previous, plan.end_micros, state_digest)
}

/// Commit metadata once after the entire admitted block has completed. The
/// owner must bind `state_digest` to the verified final backend tensors; partial
/// execution, cancellation and UNKNOWN results leave the original anchor intact.
pub fn commit_hcsn_batch_v1(
    profile: &HcsnTimeProfileV1,
    identity: HcsnClockIdentityV1,
    initial: &HcsnClockCheckpointV1,
    plans: &[HcsnIntervalPlanV1],
    state_digest: Digest32,
) -> Result<HcsnClockCheckpointV1, HcsnTimeError> {
    if !(1..=MAX_BATCH_INTERVALS).contains(&plans.len()) {
        return Err(HcsnTimeError::InvalidBatch);
    }
    let ends: Vec<_> = plans.iter().map(|plan| plan.end_micros).collect();
    if plans != plan_hcsn_batch_v1(profile, identity, initial, &ends)?.as_slice() {
        return Err(HcsnTimeError::PlanMismatch);
    }
    let last = plans.last().ok_or(HcsnTimeError::InvalidBatch)?;
    advance_clock(initial, last.end_micros, state_digest)
}

fn advance_clock(
    previous: &HcsnClockCheckpointV1,
    end_micros: u64,
    state_digest: Digest32,
) -> Result<HcsnClockCheckpointV1, HcsnTimeError> {
    if state_digest.is_zero() {
        return Err(HcsnTimeError::InvalidState);
    }
    let mut next = HcsnClockCheckpointV1 {
        profile_digest: previous.profile_digest,
        identity: previous.identity,
        last_micros: end_micros,
        sequence: previous
            .sequence
            .checked_add(1)
            .ok_or(HcsnTimeError::Arithmetic)?,
        state_digest,
        predecessor_digest: previous.digest,
        digest: Digest32::ZERO,
    };
    next.digest = next.calculate_digest();
    Ok(next)
}
