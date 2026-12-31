//! Bounded transitions over a private restart-family snapshot.
use super::{
    allocation, Allocation, ResearchRestartArchiveV1, ResearchRestartErrorV1,
    ResearchRestartFamilyV1, ResearchRestartObservationV1, ResearchRestartRadiusV1,
    ResearchRestartRowKeyV1, ResearchRestartRowV1, ResearchRestartTransitionKindV1,
    ResearchRestartTransitionV1, RESEARCH_RESTART_MAX_ARCHIVE_V1,
    RESEARCH_RESTART_MAX_ROWS_V1, RESEARCH_RESTART_MAX_SAMPLES_V1, WORK_BOUND,
};
use crate::research_drift_ledger::{
    ResearchDriftAuthorityV1, ResearchDriftBindingV1, ResearchDriftBoundV1,
    ResearchDriftComparisonV1, ResearchDriftRadiusKindV1, ResearchDriftRadiusV1,
    ResearchDriftWorkV1,
};
use crate::research_time_uniform_confidence::research_time_uniform_confidence_v1;

/// Include one current-generation visit, then charge every row's physical drift.
/// NoVisit excludes missing labels; old-generation labels are rejected.
pub fn research_restart_advance_v1(
    old: &ResearchRestartFamilyV1,
    expected: ResearchDriftBindingV1,
    observation: ResearchRestartObservationV1,
    drifts: &[ResearchDriftBoundV1],
) -> Result<ResearchRestartTransitionV1, ResearchRestartErrorV1> {
    use ResearchRestartErrorV1 as Error;
    if expected != old.binding { return Err(Error::BindingMismatch); }
    let revision = old.binding.revision.checked_add(1).ok_or(Error::RevisionOverflow)?;
    let step = old.physical_step.checked_add(1).ok_or(Error::ClockOverflow)?;
    if drifts.len() != usize::from(old.row_count) { return Err(Error::DriftCoverage); }
    let q = 1_u64 << old.radius_bits;
    for (row, bound) in old.rows().iter().zip(drifts) {
        if row.spec.row_id != bound.row_id { return Err(Error::DriftCoverage); }
        if bound.radius_bits != old.radius_bits { return Err(Error::DriftDenominator); }
        if bound.numerator.is_some_and(|value| value > q) { return Err(Error::DriftNumerator); }
    }
    let selected = match observation {
        ResearchRestartObservationV1::NoVisit => None,
        ResearchRestartObservationV1::Complete(visit) => {
            if visit.generated_under != old.binding { return Err(Error::VisitBinding); }
            if visit.generated_step != step { return Err(Error::VisitStep); }
            let index = old.rows().iter().position(|row| row.spec.row_id == visit.row.row_id)
                .ok_or(Error::VisitRow)?;
            let row = &old.rows[index];
            if visit.row.epoch_index != row.epoch_index { return Err(Error::EpochMismatch); }
            if visit.generated_step <= row.opened_after_step { return Err(Error::VisitStep); }
            if visit.outcome_index >= row.spec.outcomes { return Err(Error::VisitOutcome); }
            if row.samples == RESEARCH_RESTART_MAX_SAMPLES_V1 { return Err(Error::SampleCap); }
            Some((index, usize::from(visit.outcome_index)))
        }
    };
    // Domain checks complete before the fixed-capacity snapshot is copied.
    let mut family = old.clone();
    let mut unknown_rows_mask = 0_u64;
    for (index, bound) in drifts.iter().enumerate() {
        let row = &mut family.rows[index];
        if let Some((_, outcome)) = selected.filter(|(chosen, _)| *chosen == index) {
            row.counts[outcome] += 1;
            row.samples += 1;
        }
        let a = match bound.numerator {
            Some(value) => value,
            None => { unknown_rows_mask |= 1_u64 << index; q }
        };
        row.drift_units = (row.drift_units + row.samples * a).min(row.samples * q);
    }
    family.binding.revision = revision;
    family.physical_step = step;
    Ok(ResearchRestartTransitionV1 {
        family, kind: ResearchRestartTransitionKindV1::Advanced,
        unknown_rows_mask, archived_segments: 0,
        work: ResearchDriftWorkV1 {
            failure_allocation_calls: 0, time_uniform_calls: 0, source_integer_operations_upper_bound: WORK_BOUND,
        },
        physical_cost_ticks: None, execution_authority: ResearchDriftAuthorityV1::DenyAll,
    })
}

/// Open selected rows after the saved physical step, retaining all old segments.
/// Requests are sorted unique row identities with exact current epoch indices.
pub fn research_restart_batch_v1(
    old: &ResearchRestartFamilyV1,
    expected: ResearchDriftBindingV1,
    requests: &[ResearchRestartRowKeyV1],
) -> Result<ResearchRestartTransitionV1, ResearchRestartErrorV1> {
    use ResearchRestartErrorV1 as Error;
    if expected != old.binding { return Err(Error::BindingMismatch); }
    let revision = old.binding.revision.checked_add(1).ok_or(Error::RevisionOverflow)?;
    if requests.is_empty() || requests.len() > usize::from(old.row_count) { return Err(Error::RestartCount); }
    let archive_end = usize::from(old.archive_count).checked_add(requests.len()).ok_or(Error::ArchiveCapacity)?;
    if archive_end > RESEARCH_RESTART_MAX_ARCHIVE_V1 { return Err(Error::ArchiveCapacity); }
    let mut indices = [0_usize; RESEARCH_RESTART_MAX_ROWS_V1];
    let mut allocations = [Allocation { bits: 0, units: 0 }; RESEARCH_RESTART_MAX_ROWS_V1];
    let mut epochs = [0_u64; RESEARCH_RESTART_MAX_ROWS_V1];
    let mut previous = None;
    let mut total_allocated = old.allocated_units;
    for (position, request) in requests.iter().enumerate() {
        if previous.is_some_and(|id| request.row_id <= id) { return Err(Error::RestartOrder); }
        previous = Some(request.row_id);
        let index = old.rows().iter().position(|row| row.spec.row_id == request.row_id)
            .ok_or(Error::RestartRow)?;
        let row = &old.rows[index];
        if request.epoch_index != row.epoch_index { return Err(Error::EpochMismatch); }
        if old.physical_step <= row.opened_after_step { return Err(Error::RestartClock); }
        let epoch = row.epoch_index.checked_add(1).ok_or(Error::IndexOverflow)?;
        let debit = allocation(row.spec.base_failure_bits, epoch)?;
        let assigned = row.allocated_units.checked_add(debit.units).ok_or(Error::BudgetExhausted)?;
        if assigned > row.reserved_units() { return Err(Error::BudgetExhausted); }
        total_allocated = total_allocated.checked_add(debit.units).ok_or(Error::BudgetExhausted)?;
        if total_allocated > old.reserved_units { return Err(Error::BudgetExhausted); }
        indices[position] = index;
        allocations[position] = debit;
        epochs[position] = epoch;
    }
    // No budget is refunded, including for a segment that collected no visits.
    let mut family = old.clone();
    for position in 0..requests.len() {
        let index = indices[position];
        let row = old.rows[index];
        family.archive[usize::from(old.archive_count) + position] = ResearchRestartArchiveV1 {
            row, closed_after_step: old.physical_step, closed_at_revision: old.binding.revision,
        };
        family.rows[index] = ResearchRestartRowV1 {
            spec: row.spec, epoch_index: epochs[position], epoch_failure_bits: allocations[position].bits,
            opened_after_step: old.physical_step, opened_at_revision: revision,
            counts: [0; 16], samples: 0, drift_units: 0,
            allocated_units: row.allocated_units + allocations[position].units,
        };
    }
    family.archive_count = archive_end as u16;
    family.allocated_units = total_allocated;
    family.binding.revision = revision;
    Ok(ResearchRestartTransitionV1 {
        family, kind: ResearchRestartTransitionKindV1::Restarted,
        unknown_rows_mask: 0, archived_segments: requests.len() as u16,
        work: ResearchDriftWorkV1 {
            failure_allocation_calls: 0, time_uniform_calls: 0, source_integer_operations_upper_bound: WORK_BOUND,
        },
        physical_cost_ticks: None, execution_authority: ResearchDriftAuthorityV1::DenyAll,
    })
}

/// Recompute from private complete counts with the active epoch's fixed budget.
/// Candidate and proxy terms remain temporary; archived rows are never current.
pub fn research_restart_radius_v1(
    family: &ResearchRestartFamilyV1,
    expected: ResearchDriftBindingV1,
    requested: ResearchRestartRowKeyV1,
    extra: ResearchDriftComparisonV1,
) -> Result<ResearchRestartRadiusV1, ResearchRestartErrorV1> {
    use ResearchRestartErrorV1 as Error;
    if expected != family.binding { return Err(Error::BindingMismatch); }
    let row = family.rows().iter().find(|row| row.spec.row_id == requested.row_id).ok_or(Error::QueryRow)?;
    if row.epoch_index != requested.epoch_index { return Err(Error::EpochMismatch); }
    let q = 1_u64 << family.radius_bits;
    if extra.radius_bits != family.radius_bits { return Err(Error::ComparisonDenominator); }
    if extra.candidate.is_some_and(|value| value > q) || extra.proxy.is_some_and(|value| value > q) {
        return Err(Error::ComparisonNumerator);
    }
    let statistic = research_time_uniform_confidence_v1(row.counts(), row.epoch_failure_bits, family.radius_bits)
        .map_err(Error::Confidence)?;
    let (numerator, ceiling, kind) = if row.spec.outcomes == 1 {
        (0, 0, ResearchDriftRadiusKindV1::Singleton)
    } else if row.samples == 0 {
        (q, 0, ResearchDriftRadiusKindV1::NoSamples)
    } else {
        let ceiling = row.drift_units / row.samples + u64::from(row.drift_units % row.samples != 0);
        let value = (statistic.bound.numerator + ceiling + extra.candidate.unwrap_or(q) + extra.proxy.unwrap_or(q)).min(q);
        (value, ceiling, ResearchDriftRadiusKindV1::Combined)
    };
    Ok(ResearchRestartRadiusV1 {
        row: row.key(), row_allocated_units: row.allocated_units,
        result: ResearchDriftRadiusV1 {
            binding: family.binding, row_id: row.spec.row_id, statistic, numerator, denominator: q,
            ledger_units: row.drift_units,
            ledger_ratio_denominator: if row.samples == 0 { None } else { Some(row.samples * q) },
            drift_ceiling_units: ceiling, kind,
            unknown_candidate: extra.candidate.is_none(), unknown_proxy: extra.proxy.is_none(),
            work: ResearchDriftWorkV1 {
                failure_allocation_calls: 0, time_uniform_calls: 1, source_integer_operations_upper_bound: WORK_BOUND,
            },
            physical_cost_ticks: None, execution_authority: ResearchDriftAuthorityV1::DenyAll,
        },
    })
}
