//! Whole-inventory numeric drift bookkeeping; no persistence or execution grant.
//! Counts, physical drift bounds and sampling facts need external provenance.
use crate::research_count_confidence::{
    research_failure_allocation_v1, ResearchCountConfidenceErrorV1,
};
use crate::research_time_uniform_confidence::{
    research_time_uniform_confidence_v1, ResearchTimeUniformConfidenceV1,
};

pub const RESEARCH_DRIFT_MAX_ROWS_V1: usize = 64;
pub const RESEARCH_DRIFT_MAX_SAMPLES_V1: u64 = 1_000_000_000;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ResearchDriftScopeV1 {
    pub task: [u64; 4],
    pub row_schema: [u64; 4],
    pub outcome_and_score: [u64; 4],
    pub sampling_contract: [u64; 4],
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ResearchDriftBindingV1 {
    pub scope: ResearchDriftScopeV1,
    pub epoch: u64,
    pub revision: u64,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ResearchDriftRowSpecV1 {
    pub row_id: u64,
    pub outcomes: u8,
    pub failure_bits: u8,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ResearchDriftRowV1 {
    spec: ResearchDriftRowSpecV1,
    counts: [u32; 16],
    samples: u64,
    units: u64,
}

impl ResearchDriftRowV1 {
    pub fn spec(&self) -> ResearchDriftRowSpecV1 { self.spec }
    pub fn counts(&self) -> &[u32] { &self.counts[..usize::from(self.spec.outcomes)] }
    pub fn samples(&self) -> u64 { self.samples }
    pub fn drift_units(&self) -> u64 { self.units }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ResearchDriftLedgerV1 {
    binding: ResearchDriftBindingV1,
    radius_bits: u8,
    total_failure_bits: u8,
    rows: Vec<ResearchDriftRowV1>,
}

impl ResearchDriftLedgerV1 {
    pub fn binding(&self) -> ResearchDriftBindingV1 { self.binding }
    pub fn radius_bits(&self) -> u8 { self.radius_bits }
    pub fn total_failure_bits(&self) -> u8 { self.total_failure_bits }
    pub fn rows(&self) -> &[ResearchDriftRowV1] { &self.rows }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ResearchDriftVisitV1 {
    pub row_id: u64,
    pub outcome_index: u8,
    pub generated_under: ResearchDriftBindingV1,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ResearchDriftBoundV1 {
    pub row_id: u64,
    pub radius_bits: u8,
    /// Unknown means the universal TV upper bound one, never zero.
    pub numerator: Option<u64>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ResearchDriftComparisonV1 {
    pub radius_bits: u8,
    /// Temporary candidate-to-current-law bound; not a deployed update.
    pub candidate: Option<u64>,
    /// Temporary empirical-to-proxy-law bound; not a deployed update.
    pub proxy: Option<u64>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ResearchDriftErrorV1 {
    RowCount, RadiusBits, OutcomeWidth, RowOrder, BudgetExceeded,
    BindingMismatch, RevisionExhausted, DriftCoverage, DriftDenominator,
    DriftNumerator, VisitRow, VisitBinding, VisitOutcome, SampleCap,
    QueryRow, ComparisonDenominator, ComparisonNumerator,
    Confidence(ResearchCountConfidenceErrorV1),
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ResearchDriftAuthorityV1 { DenyAll }

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ResearchDriftRadiusKindV1 { Singleton, NoSamples, Combined }

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ResearchDriftWorkV1 {
    pub time_uniform_calls: u8,
    pub failure_allocation_calls: u8,
    /// Static integer-operation bound, not measured physical cost.
    pub source_integer_operations_upper_bound: u64,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ResearchDriftCreationV1 {
    pub ledger: ResearchDriftLedgerV1,
    pub work: ResearchDriftWorkV1,
    pub physical_cost_ticks: Option<u64>,
    pub execution_authority: ResearchDriftAuthorityV1,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ResearchDriftStepV1 {
    pub ledger: ResearchDriftLedgerV1,
    /// Bit i denotes an unknown drift bound in this transition's row i.
    pub unknown_rows_mask: u64,
    pub work: ResearchDriftWorkV1,
    pub physical_cost_ticks: Option<u64>,
    pub execution_authority: ResearchDriftAuthorityV1,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ResearchDriftRadiusV1 {
    pub binding: ResearchDriftBindingV1,
    pub row_id: u64,
    /// Recomputed once from private counts, never supplied by a caller.
    pub statistic: ResearchTimeUniformConfidenceV1,
    pub numerator: u64,
    pub denominator: u64,
    pub ledger_units: u64,
    /// Unnormalised ledger ratio is units / (N Q); absent at N=0.
    pub ledger_ratio_denominator: Option<u64>,
    pub drift_ceiling_units: u64,
    pub kind: ResearchDriftRadiusKindV1,
    pub unknown_candidate: bool,
    pub unknown_proxy: bool,
    pub work: ResearchDriftWorkV1,
    pub physical_cost_ticks: Option<u64>,
    pub execution_authority: ResearchDriftAuthorityV1,
}

/// The only public construction path: fixed inventory/budgets and zero counts.
/// No checkpoint import is provided. Clones are not global anti-rollback locks.
pub fn research_drift_ledger_new_v1(
    scope: ResearchDriftScopeV1,
    epoch: u64,
    radius_bits: u8,
    total_failure_bits: u8,
    specs: &[ResearchDriftRowSpecV1],
) -> Result<ResearchDriftCreationV1, ResearchDriftErrorV1> {
    use ResearchDriftErrorV1 as Error;
    if specs.is_empty() || specs.len() > RESEARCH_DRIFT_MAX_ROWS_V1 {
        return Err(Error::RowCount);
    }
    if radius_bits > 20 {
        return Err(Error::RadiusBits);
    }
    let mut bits = [0_u8; RESEARCH_DRIFT_MAX_ROWS_V1];
    let mut previous = None;
    for (index, spec) in specs.iter().enumerate() {
        if !(1..=16).contains(&spec.outcomes) {
            return Err(Error::OutcomeWidth);
        }
        if previous.is_some_and(|id| spec.row_id <= id) {
            return Err(Error::RowOrder);
        }
        bits[index] = spec.failure_bits;
        previous = Some(spec.row_id);
    }
    let within_budget = research_failure_allocation_v1(&bits[..specs.len()], total_failure_bits)
        .map_err(Error::Confidence)?;
    if !within_budget {
        return Err(Error::BudgetExceeded);
    }
    let rows = specs.iter().map(|spec| ResearchDriftRowV1 {
        spec: *spec, counts: [0; 16], samples: 0, units: 0,
    }).collect();
    Ok(ResearchDriftCreationV1 {
        ledger: ResearchDriftLedgerV1 {
            binding: ResearchDriftBindingV1 { scope, epoch, revision: 0 },
            radius_bits, total_failure_bits, rows,
        },
        work: ResearchDriftWorkV1 {
            time_uniform_calls: 0, failure_allocation_calls: 1,
            source_integer_operations_upper_bound: 16 * specs.len() as u64 + 128,
        },
        physical_cost_ticks: None,
        execution_authority: ResearchDriftAuthorityV1::DenyAll,
    })
}

/// Count at most one observation from the old binding, then update all rows.
/// Bounds must match the entire inventory in order. None charges TV<=1.
pub fn research_drift_advance_v1(
    old: &ResearchDriftLedgerV1,
    expected: ResearchDriftBindingV1,
    visit: Option<ResearchDriftVisitV1>,
    drifts: &[ResearchDriftBoundV1],
) -> Result<ResearchDriftStepV1, ResearchDriftErrorV1> {
    use ResearchDriftErrorV1 as Error;
    if expected != old.binding {
        return Err(Error::BindingMismatch);
    }
    let revision = old.binding.revision.checked_add(1).ok_or(Error::RevisionExhausted)?;
    if drifts.len() != old.rows.len() {
        return Err(Error::DriftCoverage);
    }
    let q = 1_u64 << old.radius_bits;
    for (row, bound) in old.rows.iter().zip(drifts) {
        if bound.row_id != row.spec.row_id {
            return Err(Error::DriftCoverage);
        }
        if bound.radius_bits != old.radius_bits {
            return Err(Error::DriftDenominator);
        }
        if bound.numerator.is_some_and(|value| value > q) {
            return Err(Error::DriftNumerator);
        }
    }
    let selected = match visit {
        None => None,
        Some(observation) => {
            if observation.generated_under != old.binding {
                return Err(Error::VisitBinding);
            }
            let index = old.rows.iter().position(|row| row.spec.row_id == observation.row_id)
                .ok_or(Error::VisitRow)?;
            if observation.outcome_index >= old.rows[index].spec.outcomes {
                return Err(Error::VisitOutcome);
            }
            if old.rows[index].samples == RESEARCH_DRIFT_MAX_SAMPLES_V1 {
                return Err(Error::SampleCap);
            }
            Some((index, usize::from(observation.outcome_index)))
        }
    };
    // Ordinary admission completes before allocating or modifying the new value.
    let mut rows = old.rows.clone();
    let mut unknown_rows_mask = 0_u64;
    for (index, (row, bound)) in rows.iter_mut().zip(drifts).enumerate() {
        if let Some((chosen, outcome)) = selected {
            if chosen == index {
                row.counts[outcome] += 1;
                row.samples += 1;
            }
        }
        let a = match bound.numerator {
            Some(value) => value,
            None => { unknown_rows_mask |= 1_u64 << index; q }
        };
        let cap = row.samples * q;
        row.units = (row.units + row.samples * a).min(cap);
    }
    Ok(ResearchDriftStepV1 {
        ledger: ResearchDriftLedgerV1 {
            binding: ResearchDriftBindingV1 { revision, ..old.binding },
            radius_bits: old.radius_bits,
            total_failure_bits: old.total_failure_bits,
            rows,
        },
        unknown_rows_mask,
        work: ResearchDriftWorkV1 {
            time_uniform_calls: 0, failure_allocation_calls: 0,
            source_integer_operations_upper_bound: 16 * old.rows.len() as u64 + 128,
        },
        physical_cost_ticks: None,
        execution_authority: ResearchDriftAuthorityV1::DenyAll,
    })
}

/// Read-only comparison. The statistic is recomputed once from saved counts.
/// Temporary candidate/proxy terms never enter the persistent units.
pub fn research_drift_radius_v1(
    ledger: &ResearchDriftLedgerV1,
    expected: ResearchDriftBindingV1,
    row_id: u64,
    extra: ResearchDriftComparisonV1,
) -> Result<ResearchDriftRadiusV1, ResearchDriftErrorV1> {
    use ResearchDriftErrorV1 as Error;
    if expected != ledger.binding {
        return Err(Error::BindingMismatch);
    }
    let row = ledger.rows.iter().find(|row| row.spec.row_id == row_id)
        .ok_or(Error::QueryRow)?;
    let q = 1_u64 << ledger.radius_bits;
    if extra.radius_bits != ledger.radius_bits {
        return Err(Error::ComparisonDenominator);
    }
    if extra.candidate.is_some_and(|value| value > q)
        || extra.proxy.is_some_and(|value| value > q)
    {
        return Err(Error::ComparisonNumerator);
    }
    let statistic = research_time_uniform_confidence_v1(
        row.counts(), row.spec.failure_bits, ledger.radius_bits,
    ).map_err(Error::Confidence)?;
    let (numerator, drift_ceiling_units, kind) = if row.spec.outcomes == 1 {
        (0, 0, ResearchDriftRadiusKindV1::Singleton)
    } else if row.samples == 0 {
        (q, 0, ResearchDriftRadiusKindV1::NoSamples)
    } else {
        let ceiling = row.units / row.samples + u64::from(row.units % row.samples != 0);
        let candidate = extra.candidate.unwrap_or(q);
        let proxy = extra.proxy.unwrap_or(q);
        ((statistic.bound.numerator + ceiling + candidate + proxy).min(q),
         ceiling, ResearchDriftRadiusKindV1::Combined)
    };
    Ok(ResearchDriftRadiusV1 {
        binding: ledger.binding, row_id, statistic, numerator, denominator: q,
        ledger_units: row.units,
        ledger_ratio_denominator: if row.samples == 0 { None } else { Some(row.samples * q) },
        drift_ceiling_units, kind,
        unknown_candidate: extra.candidate.is_none(),
        unknown_proxy: extra.proxy.is_none(),
        work: ResearchDriftWorkV1 {
            time_uniform_calls: 1, failure_allocation_calls: 0,
            source_integer_operations_upper_bound: 16 * ledger.rows.len() as u64 + 512,
        },
        physical_cost_ticks: None,
        execution_authority: ResearchDriftAuthorityV1::DenyAll,
    })
}

#[cfg(test)]
#[path = "research_drift_ledger_tests.rs"]
mod tests;
