//! Single-source, fixed-public-policy valuation. These are declared assessments,
//! not authenticated models, owner transitions, or a maximization over policies.

use super::*;
use crate::RiccatiIntervalV1;
use crate::riccati_common_clock::CohortTransportArithmeticV2;

#[path = "cohort_valuation_prepare_v2.rs"]
mod prepare;
#[path = "cohort_valuation_solve_v2.rs"]
mod solve;
pub(super) use prepare::prepare_valuation;
pub(super) use solve::solve_valuation;

pub const COHORT_NUMERIC_WORK_V2: u64 = 8_192;
const PROGRAM_WORK: u64 = 4_096;
const ASSESSMENT_WORK: u64 = 1_024;
const TERMINAL_WORK: u64 = 256;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CohortWaitingCostProfileV2 {
    OnlyPublicCompletionFee,
    Other,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CohortPostProfileV2 {
    HeldPreferenceNoNewSignalNoNewFee,
    Other,
}

/// Declaration only: no token, real-world evaluator, or natural-law authority.
#[derive(Clone, Debug)]
pub struct CohortValuationBindingInputV2 {
    source: Digest32,
    terminal_assessor: Digest32,
    units: Digest32,
    frozen_policy: Digest32,
    waiting_cost: CohortWaitingCostProfileV2,
}
impl CohortValuationBindingInputV2 {
    pub fn new(
        source: Digest32,
        terminal_assessor: Digest32,
        units: Digest32,
        frozen_policy: Digest32,
        waiting_cost: CohortWaitingCostProfileV2,
    ) -> Self {
        Self {
            source,
            terminal_assessor,
            units,
            frozen_policy,
            waiting_cost,
        }
    }
    pub fn source(&self) -> Digest32 {
        self.source
    }
    pub fn terminal_assessor(&self) -> Digest32 {
        self.terminal_assessor
    }
    pub fn units(&self) -> Digest32 {
        self.units
    }
    pub fn frozen_policy(&self) -> Digest32 {
        self.frozen_policy
    }
    pub fn waiting_cost(&self) -> CohortWaitingCostProfileV2 {
        self.waiting_cost
    }
}

/// One program per complete public Done key, never one program per hidden row.
#[derive(Clone, Debug)]
pub struct CohortPostProgramInputV2 {
    key: CohortPublicDoneKeyV2,
    action: StableId,
    definition: Digest32,
    duration: u8,
    profile: CohortPostProfileV2,
}
impl CohortPostProgramInputV2 {
    pub fn new(
        key: CohortPublicDoneKeyV2,
        action: StableId,
        definition: Digest32,
        duration: u8,
        profile: CohortPostProfileV2,
    ) -> Self {
        Self {
            key,
            action,
            definition,
            duration,
            profile,
        }
    }
    pub fn key(&self) -> &CohortPublicDoneKeyV2 {
        &self.key
    }
    pub fn action(&self) -> &StableId {
        &self.action
    }
    pub fn definition(&self) -> Digest32 {
        self.definition
    }
    pub fn duration(&self) -> u8 {
        self.duration
    }
    pub fn profile(&self) -> CohortPostProfileV2 {
        self.profile
    }
}

/// Original source order is mandatory. Gross is independent of the outcome join key.
#[derive(Clone, Debug)]
pub struct CohortAssessmentInputV2 {
    sample: StableId,
    evidence: Digest32,
    program: Digest32,
    gross: FixedQ32,
}
impl CohortAssessmentInputV2 {
    pub fn new(sample: StableId, evidence: Digest32, program: Digest32, gross: FixedQ32) -> Self {
        Self {
            sample,
            evidence,
            program,
            gross,
        }
    }
    pub fn sample(&self) -> &StableId {
        &self.sample
    }
    pub fn evidence(&self) -> Digest32 {
        self.evidence
    }
    pub fn program(&self) -> Digest32 {
        self.program
    }
    pub fn gross(&self) -> FixedQ32 {
        self.gross
    }
}

/// Parsing/construction outside the module is not included in its structural work.
#[derive(Clone, Debug)]
pub struct CohortValuationInputV2 {
    binding: CohortValuationBindingInputV2,
    programs: Vec<CohortPostProgramInputV2>,
    assessments: Vec<CohortAssessmentInputV2>,
}
impl CohortValuationInputV2 {
    pub fn new(
        binding: CohortValuationBindingInputV2,
        programs: Vec<CohortPostProgramInputV2>,
        assessments: Vec<CohortAssessmentInputV2>,
    ) -> Self {
        Self {
            binding,
            programs,
            assessments,
        }
    }
}

/// The input row is retained before calling the original terminal assessment.
#[derive(Debug)]
pub struct CohortTerminalAttemptV2 {
    row: usize,
    program: usize,
    gross: FixedQ32,
    cumulative_cost: FixedQ32,
    net: Option<RiccatiIntervalV1>,
    complete: bool,
}
impl CohortTerminalAttemptV2 {
    pub fn row(&self) -> usize {
        self.row
    }
    pub fn program(&self) -> usize {
        self.program
    }
    pub fn gross(&self) -> FixedQ32 {
        self.gross
    }
    pub fn cumulative_cost(&self) -> FixedQ32 {
        self.cumulative_cost
    }
    pub fn net(&self) -> Option<RiccatiIntervalV1> {
        self.net
    }
    pub fn complete(&self) -> bool {
        self.complete
    }
}

/// The corresponding complete public key remains in programs()[program()].
#[derive(Debug)]
pub struct CohortDoneValuationAttemptV2 {
    program: usize,
    count: u32,
    terminal_clock: u8,
    cost: FixedQ32,
    accumulated: u32,
    lower_sum: i128,
    upper_sum: i128,
    arithmetic: Option<CohortTransportArithmeticV2>,
    complete: bool,
}
impl CohortDoneValuationAttemptV2 {
    pub fn program(&self) -> usize {
        self.program
    }
    pub fn count(&self) -> u32 {
        self.count
    }
    pub fn terminal_clock(&self) -> u8 {
        self.terminal_clock
    }
    pub fn cumulative_cost(&self) -> FixedQ32 {
        self.cost
    }
    pub fn accumulated_rows(&self) -> u32 {
        self.accumulated
    }
    pub fn sums(&self) -> (i128, i128) {
        (self.lower_sum, self.upper_sum)
    }
    pub fn arithmetic(&self) -> Option<CohortTransportArithmeticV2> {
        self.arithmetic
    }
    pub fn complete(&self) -> bool {
        self.complete
    }
}

/// None = StillPending; Some(index) = that immutable public Done program.
/// There is deliberately no single common projected cost for this edge set.
#[derive(Debug)]
pub struct CohortValuationEdgeV2 {
    done_program: Option<usize>,
    count: u32,
    clock: u8,
    cost: FixedQ32,
    value: RiccatiIntervalV1,
}
impl CohortValuationEdgeV2 {
    pub fn done_program(&self) -> Option<usize> {
        self.done_program
    }
    pub fn count(&self) -> u32 {
        self.count
    }
    pub fn clock(&self) -> u8 {
        self.clock
    }
    pub fn cumulative_cost(&self) -> FixedQ32 {
        self.cost
    }
    pub fn value(&self) -> RiccatiIntervalV1 {
        self.value
    }
}

#[derive(Debug)]
pub struct CohortAgeValuationAttemptV2 {
    age: u8,
    mass: u32,
    edges: Vec<CohortValuationEdgeV2>,
    accumulated: u32,
    lower_sum: i128,
    upper_sum: i128,
    arithmetic: Option<CohortTransportArithmeticV2>,
    complete: bool,
}
impl CohortAgeValuationAttemptV2 {
    pub fn age(&self) -> u8 {
        self.age
    }
    pub fn sample_count(&self) -> u32 {
        self.mass
    }
    pub fn edges(&self) -> &[CohortValuationEdgeV2] {
        &self.edges
    }
    pub fn accumulated_count(&self) -> u32 {
        self.accumulated
    }
    pub fn sums(&self) -> (i128, i128) {
        (self.lower_sum, self.upper_sum)
    }
    pub fn arithmetic(&self) -> Option<CohortTransportArithmeticV2> {
        self.arithmetic
    }
    pub fn complete(&self) -> bool {
        self.complete
    }
}

/// No public constructor or conversion back into an owner/authority capability.
#[derive(Debug)]
pub struct CohortValuationReceiptV2 {
    source: Digest32,
    assessment_binding: Digest32,
    policy: Digest32,
    value: RiccatiIntervalV1,
    terminal_calls: u32,
    transport_calls: u32,
}
impl CohortValuationReceiptV2 {
    pub fn source_digest(&self) -> Digest32 {
        self.source
    }
    pub fn assessment_binding_digest(&self) -> Digest32 {
        self.assessment_binding
    }
    pub fn frozen_policy_digest(&self) -> Digest32 {
        self.policy
    }
    pub fn value(&self) -> RiccatiIntervalV1 {
        self.value
    }
    pub fn terminal_calls(&self) -> u32 {
        self.terminal_calls
    }
    pub fn transport_calls(&self) -> u32 {
        self.transport_calls
    }
    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
    pub fn synthetic(&self) -> bool {
        true
    }
}

/// Partial rows and numerical returns survive normal errors and caught unwinds.
/// Unfinished data are forensic prefixes; only receipt() denotes full completion.
#[derive(Debug, Default)]
pub struct CohortValuationProgressV2 {
    prepare_started: bool,
    prepared: bool,
    solve_started: bool,
    binding: Option<CohortValuationBindingInputV2>,
    programs: Vec<CohortPostProgramInputV2>,
    assessments: Vec<CohortAssessmentInputV2>,
    row_program: Vec<usize>,
    canonical: Vec<u8>,
    validated_programs: usize,
    validated_assessments: usize,
    digest: Option<Digest32>,
    terminals: Vec<CohortTerminalAttemptV2>,
    done: Vec<CohortDoneValuationAttemptV2>,
    ages: Vec<CohortAgeValuationAttemptV2>,
    terminal_calls: u32,
    transport_calls: u32,
    receipt: Option<CohortValuationReceiptV2>,
}
impl CohortValuationProgressV2 {
    pub fn prepared(&self) -> bool {
        self.prepared
    }
    pub fn binding(&self) -> Option<&CohortValuationBindingInputV2> {
        self.binding.as_ref()
    }
    pub fn programs(&self) -> &[CohortPostProgramInputV2] {
        &self.programs
    }
    pub fn assessments(&self) -> &[CohortAssessmentInputV2] {
        &self.assessments
    }
    pub fn validated_programs(&self) -> usize {
        self.validated_programs
    }
    pub fn validated_assessments(&self) -> usize {
        self.validated_assessments
    }
    pub fn canonical_prefix(&self) -> &[u8] {
        &self.canonical
    }
    pub fn terminals(&self) -> &[CohortTerminalAttemptV2] {
        &self.terminals
    }
    pub fn done_attempts(&self) -> &[CohortDoneValuationAttemptV2] {
        &self.done
    }
    /// Reverse age order, matching the actual backward evaluation.
    pub fn age_attempts(&self) -> &[CohortAgeValuationAttemptV2] {
        &self.ages
    }
    pub fn terminal_calls(&self) -> u32 {
        self.terminal_calls
    }
    pub fn transport_calls(&self) -> u32 {
        self.transport_calls
    }
    pub fn receipt(&self) -> Option<&CohortValuationReceiptV2> {
        self.receipt.as_ref()
    }
}

fn check_reference_room(retained: u64, additional: u64) -> Result<(), CohortErrorV2> {
    if retained
        .checked_add(additional)
        .ok_or(CohortErrorV2::Arithmetic)?
        > COHORT_MAX_RETAINED_REFERENCES_V2
    {
        return Err(CohortErrorV2::Shape);
    }
    Ok(())
}

#[cfg(test)]
#[path = "cohort_valuation_binding_tests.rs"]
mod binding_tests;
#[cfg(test)]
#[path = "cohort_valuation_rejection_tests.rs"]
mod rejection_tests;
#[cfg(test)]
#[path = "cohort_valuation_tests.rs"]
mod tests;
