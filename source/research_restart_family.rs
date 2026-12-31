//! Finite zero-history restart families; no persistent CAS or execution grant.
//! Physical drift, complete observation provenance and stopping times are external.
use crate::research_count_confidence::{research_failure_allocation_v1, ResearchCountConfidenceErrorV1};
use crate::research_drift_ledger::{
    ResearchDriftAuthorityV1, ResearchDriftBindingV1, ResearchDriftRadiusV1,
    ResearchDriftScopeV1, ResearchDriftWorkV1,
};

#[path = "research_restart_family_ops.rs"]
mod operations;
pub use operations::{research_restart_advance_v1, research_restart_batch_v1, research_restart_radius_v1};

pub const RESEARCH_RESTART_MAX_ROWS_V1: usize = 64;
pub const RESEARCH_RESTART_MAX_ARCHIVE_V1: usize = 128;
pub const RESEARCH_RESTART_MAX_SAMPLES_V1: u64 = 1_000_000_000;
// Scalar integer/read/copy steps, not native instructions, elapsed work or fees.
const WORK_BOUND: u64 = 262_144;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ResearchRestartConfigV1 {
    pub scope: ResearchDriftScopeV1,
    pub family_epoch: u64,
    pub start_after_step: u64,
    pub radius_bits: u8,
    pub total_failure_bits: u8,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ResearchRestartRowSpecV1 {
    pub row_id: u64,
    pub outcomes: u8,
    pub base_failure_bits: u8,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ResearchRestartRowKeyV1 {
    pub row_id: u64,
    pub epoch_index: u64,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ResearchRestartVisitV1 {
    pub row: ResearchRestartRowKeyV1,
    pub outcome_index: u8,
    pub generated_under: ResearchDriftBindingV1,
    pub generated_step: u64,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ResearchRestartObservationV1 {
    /// No new row visit was generated; this is not a missing or delayed label.
    NoVisit,
    Complete(ResearchRestartVisitV1),
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ResearchRestartRowV1 {
    spec: ResearchRestartRowSpecV1,
    epoch_index: u64,
    epoch_failure_bits: u8,
    opened_after_step: u64,
    opened_at_revision: u64,
    counts: [u32; 16],
    samples: u64,
    drift_units: u64,
    allocated_units: u64,
}

impl ResearchRestartRowV1 {
    const EMPTY: Self = Self {
        spec: ResearchRestartRowSpecV1 { row_id: 0, outcomes: 0, base_failure_bits: 0 },
        epoch_index: 0, epoch_failure_bits: 0, opened_after_step: 0, opened_at_revision: 0,
        counts: [0; 16], samples: 0, drift_units: 0, allocated_units: 0,
    };
    pub fn spec(&self) -> ResearchRestartRowSpecV1 { self.spec }
    pub fn key(&self) -> ResearchRestartRowKeyV1 {
        ResearchRestartRowKeyV1 { row_id: self.spec.row_id, epoch_index: self.epoch_index }
    }
    pub fn epoch_failure_bits(&self) -> u8 { self.epoch_failure_bits }
    pub fn opened_after_step(&self) -> u64 { self.opened_after_step }
    pub fn opened_at_revision(&self) -> u64 { self.opened_at_revision }
    pub fn counts(&self) -> &[u32] { &self.counts[..usize::from(self.spec.outcomes)] }
    pub fn samples(&self) -> u64 { self.samples }
    pub fn drift_units(&self) -> u64 { self.drift_units }
    pub fn allocated_units(&self) -> u64 { self.allocated_units }
    pub fn reserved_units(&self) -> u64 { 1_u64 << (63 - self.spec.base_failure_bits) }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ResearchRestartArchiveV1 {
    row: ResearchRestartRowV1,
    closed_after_step: u64,
    closed_at_revision: u64,
}

impl ResearchRestartArchiveV1 {
    const EMPTY: Self = Self { row: ResearchRestartRowV1::EMPTY, closed_after_step: 0, closed_at_revision: 0 };
    pub fn row(&self) -> &ResearchRestartRowV1 { &self.row }
    pub fn closed_after_step(&self) -> u64 { self.closed_after_step }
    pub fn closed_at_revision(&self) -> u64 { self.closed_at_revision }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ResearchRestartFamilyV1 {
    binding: ResearchDriftBindingV1,
    physical_step: u64,
    radius_bits: u8,
    total_failure_bits: u8,
    row_count: u8,
    archive_count: u16,
    reserved_units: u64,
    allocated_units: u64,
    rows: [ResearchRestartRowV1; RESEARCH_RESTART_MAX_ROWS_V1],
    archive: [ResearchRestartArchiveV1; RESEARCH_RESTART_MAX_ARCHIVE_V1],
}

impl ResearchRestartFamilyV1 {
    pub fn binding(&self) -> ResearchDriftBindingV1 { self.binding }
    pub fn physical_step(&self) -> u64 { self.physical_step }
    pub fn radius_bits(&self) -> u8 { self.radius_bits }
    pub fn total_failure_bits(&self) -> u8 { self.total_failure_bits }
    pub fn reserved_units(&self) -> u64 { self.reserved_units }
    pub fn allocated_units(&self) -> u64 { self.allocated_units }
    pub fn rows(&self) -> &[ResearchRestartRowV1] { &self.rows[..usize::from(self.row_count)] }
    pub fn archive(&self) -> &[ResearchRestartArchiveV1] { &self.archive[..usize::from(self.archive_count)] }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ResearchRestartErrorV1 {
    RowCount, RadiusBits, OutcomeWidth, RowOrder, BudgetExceeded, BudgetExhausted,
    IndexOverflow, BindingMismatch, RevisionOverflow, ClockOverflow,
    DriftCoverage, DriftDenominator, DriftNumerator, VisitBinding, VisitStep,
    VisitRow, EpochMismatch, VisitOutcome, SampleCap, RestartCount,
    RestartOrder, RestartRow, RestartClock, ArchiveCapacity,
    QueryRow, ComparisonDenominator, ComparisonNumerator,
    Confidence(ResearchCountConfidenceErrorV1),
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ResearchRestartTransitionKindV1 { Created, Advanced, Restarted }

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ResearchRestartTransitionV1 {
    pub family: ResearchRestartFamilyV1,
    pub kind: ResearchRestartTransitionKindV1,
    pub unknown_rows_mask: u64,
    pub archived_segments: u16,
    pub work: ResearchDriftWorkV1,
    pub physical_cost_ticks: Option<u64>,
    pub execution_authority: ResearchDriftAuthorityV1,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ResearchRestartRadiusV1 {
    pub row: ResearchRestartRowKeyV1,
    pub row_allocated_units: u64,
    pub result: ResearchDriftRadiusV1,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
struct Allocation { bits: u8, units: u64 }

fn allocation(base: u8, index: u64) -> Result<Allocation, ResearchRestartErrorV1> {
    use ResearchRestartErrorV1 as Error;
    if !(1..=63).contains(&base) {
        return Err(Error::Confidence(ResearchCountConfidenceErrorV1::FailureBits));
    }
    let first = index.checked_add(1).ok_or(Error::IndexOverflow)?;
    let second = index.checked_add(2).ok_or(Error::IndexOverflow)?;
    let factor = first.checked_mul(second).ok_or(Error::IndexOverflow)?;
    let extra = (64 - (factor - 1).leading_zeros()) as u8;
    let bits = base.checked_add(extra).filter(|bits| *bits <= 63).ok_or(Error::BudgetExhausted)?;
    Ok(Allocation { bits, units: 1_u64 << (63 - bits) })
}

/// Create a newly reserved family with zero counts; no prior family is imported.
/// Its row reserves must be new allocations in the external global experiment.
pub fn research_restart_family_new_v1(
    config: ResearchRestartConfigV1,
    specs: &[ResearchRestartRowSpecV1],
) -> Result<ResearchRestartTransitionV1, ResearchRestartErrorV1> {
    use ResearchRestartErrorV1 as Error;
    if specs.is_empty() || specs.len() > RESEARCH_RESTART_MAX_ROWS_V1 { return Err(Error::RowCount); }
    if config.radius_bits > 20 { return Err(Error::RadiusBits); }
    let mut bits = [0_u8; RESEARCH_RESTART_MAX_ROWS_V1];
    let mut previous = None;
    for (index, spec) in specs.iter().enumerate() {
        if !(1..=16).contains(&spec.outcomes) { return Err(Error::OutcomeWidth); }
        if previous.is_some_and(|id| spec.row_id <= id) { return Err(Error::RowOrder); }
        bits[index] = spec.base_failure_bits;
        previous = Some(spec.row_id);
    }
    let fits = research_failure_allocation_v1(&bits[..specs.len()], config.total_failure_bits)
        .map_err(Error::Confidence)?;
    if !fits { return Err(Error::BudgetExceeded); }
    let mut rows = [ResearchRestartRowV1::EMPTY; RESEARCH_RESTART_MAX_ROWS_V1];
    let mut reserved_units = 0_u64;
    let mut allocated_units = 0_u64;
    for (index, spec) in specs.iter().enumerate() {
        let debit = allocation(spec.base_failure_bits, 0)?;
        // The subtractive global check precedes these nonnegative partial sums.
        reserved_units += 1_u64 << (63 - spec.base_failure_bits);
        allocated_units += debit.units;
        rows[index] = ResearchRestartRowV1 {
            spec: *spec, epoch_failure_bits: debit.bits,
            opened_after_step: config.start_after_step, allocated_units: debit.units,
            ..ResearchRestartRowV1::EMPTY
        };
    }
    Ok(ResearchRestartTransitionV1 {
        family: ResearchRestartFamilyV1 {
            binding: ResearchDriftBindingV1 { scope: config.scope, epoch: config.family_epoch, revision: 0 },
            physical_step: config.start_after_step, radius_bits: config.radius_bits,
            total_failure_bits: config.total_failure_bits, row_count: specs.len() as u8,
            archive_count: 0, reserved_units, allocated_units, rows,
            archive: [ResearchRestartArchiveV1::EMPTY; RESEARCH_RESTART_MAX_ARCHIVE_V1],
        },
        kind: ResearchRestartTransitionKindV1::Created, unknown_rows_mask: 0, archived_segments: 0,
        work: ResearchDriftWorkV1 {
            failure_allocation_calls: 1, time_uniform_calls: 0, source_integer_operations_upper_bound: WORK_BOUND,
        },
        physical_cost_ticks: None, execution_authority: ResearchDriftAuthorityV1::DenyAll,
    })
}

#[cfg(test)]
#[path = "research_restart_family_tests.rs"]
mod tests;
