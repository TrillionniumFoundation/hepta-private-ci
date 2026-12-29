//! Immutable, declared augmented sources; no physical-law or owner authority.
//! Only this fixed profile is admitted: a committed action, held public context,
//! and Done/StillPending observations. The legacy joint model is not extended.

use std::error::Error;
use std::fmt;

use codex_hepta_bellman_operator::WorkControlError;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

use crate::RICCATI_MAX_CLOCK_V1;
use crate::episode_work::EpisodeWorkFailureV1;
use crate::episode_work_meter::WorkMeter;
use crate::episode_work_meter::WorkMeterError;

#[path = "cohort_coordinate_credit_v1.rs"]
mod credit;
#[path = "cohort_episode_v2.rs"]
mod episode;
#[path = "cohort_valuation_v2.rs"]
mod valuation;
pub use credit::CohortCoordinateCreditProgressV1;
pub use credit::CohortCoordinateCreditReceiptV1;
pub use credit::CohortCoordinateScopeV1;
pub use credit::CohortCotangentQ32V1;
pub use credit::CohortCreditBindingV1;
pub use credit::CohortCreditStageV1;
pub use credit::CohortDoneFeeCreditV1;
pub use credit::CohortEdgeCreditAttemptV1;
pub use credit::CohortLocalCreditAttemptV1;
pub use credit::CohortTerminalCreditAttemptV1;
pub use valuation::COHORT_NUMERIC_WORK_V2;
pub use valuation::CohortAgeValuationAttemptV2;
pub use valuation::CohortAssessmentInputV2;
pub use valuation::CohortDoneValuationAttemptV2;
pub use valuation::CohortPostProfileV2;
pub use valuation::CohortPostProgramInputV2;
pub use valuation::CohortTerminalAttemptV2;
pub use valuation::CohortValuationBindingInputV2;
pub use valuation::CohortValuationEdgeV2;
pub use valuation::CohortValuationInputV2;
pub use valuation::CohortValuationProgressV2;
pub use valuation::CohortValuationReceiptV2;
pub use valuation::CohortWaitingCostProfileV2;
#[path = "cohort_view_v2.rs"]
mod view;
pub use episode::EpisodeCohortV2;
pub use view::CohortDoneGroupViewV2;
pub use view::CohortPartitionAttemptV2;
pub use view::CohortPublicDoneKeyV2;
pub use view::CohortStepViewV2;

pub const COHORT_MAX_SAMPLES_V2: usize = 16_384;
pub const COHORT_MAX_PUBLIC_GROUPS_V2: usize = 1_024;
pub const COHORT_MAX_RETAINED_REFERENCES_V2: u64 = 262_144;
const Q: i64 = 1_i64 << 32;
const HEADER_WORK: u64 = 4_096;
const ROW_WORK: u64 = 4_096;
const MAX_HEADER_BYTES: usize = 1_024;
const MAX_ROW_BYTES: usize = 1_024;

/// Untrusted declarations, not an observation attestation.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CohortObservationProfileV2 {
    CompletionOrSurvivalOnly,
    OtherSignals,
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CohortPublicFieldInputV2<T> {
    Public(T),
    Hidden,
    Missing,
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CohortCompletionInputV2 {
    Complete {
        duration: u8,
        mark: CohortPublicFieldInputV2<StableId>,
        public_next_state: CohortPublicFieldInputV2<StableId>,
        paid_fee: CohortPublicFieldInputV2<FixedQ32>,
    },
    Unknown,
    RightCensored {
        through: u8,
    },
    Missing,
}

/// Provenance is committed to the new source hash; it does not authenticate law.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CohortOriginInputV2 {
    source_id: StableId,
    model_id: StableId,
    dataset: Digest32,
    model_revision: Digest32,
    disclosure: Digest32,
    units: Digest32,
    terminal_assessor: Digest32,
}
impl CohortOriginInputV2 {
    pub fn new(
        source_id: StableId,
        model_id: StableId,
        dataset: Digest32,
        model_revision: Digest32,
        disclosure: Digest32,
        units: Digest32,
        terminal_assessor: Digest32,
    ) -> Self {
        Self {
            source_id,
            model_id,
            dataset,
            model_revision,
            disclosure,
            units,
            terminal_assessor,
        }
    }
    pub fn model_id(&self) -> &StableId {
        &self.model_id
    }
    pub fn dataset(&self) -> Digest32 {
        self.dataset
    }
    pub fn model_revision(&self) -> Digest32 {
        self.model_revision
    }
    pub fn disclosure(&self) -> Digest32 {
        self.disclosure
    }
    pub fn units(&self) -> Digest32 {
        self.units
    }
    pub fn source_id(&self) -> &StableId {
        &self.source_id
    }
    pub fn terminal_assessor(&self) -> Digest32 {
        self.terminal_assessor
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CohortPublicBindingsInputV2 {
    information: Digest32,
    pending: Digest32,
    eligibility: Digest32,
    preference: Digest32,
}
impl CohortPublicBindingsInputV2 {
    pub fn new(
        information: Digest32,
        pending: Digest32,
        eligibility: Digest32,
        preference: Digest32,
    ) -> Self {
        Self {
            information,
            pending,
            eligibility,
            preference,
        }
    }
    pub fn information(&self) -> Digest32 {
        self.information
    }
    pub fn pending(&self) -> Digest32 {
        self.pending
    }
    pub fn eligibility(&self) -> Digest32 {
        self.eligibility
    }
    pub fn preference(&self) -> Digest32 {
        self.preference
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CohortContextInputV2 {
    state_id: StableId,
    action_id: StableId,
    public: CohortPublicBindingsInputV2,
    start_clock: u8,
    deadline: u8,
    accumulated_cost: FixedQ32,
    held_preference: [FixedQ32; 2],
}
impl CohortContextInputV2 {
    pub fn new(
        state_id: StableId,
        action_id: StableId,
        public: CohortPublicBindingsInputV2,
        start_clock: u8,
        deadline: u8,
        accumulated_cost: FixedQ32,
        held_preference: [FixedQ32; 2],
    ) -> Self {
        Self {
            state_id,
            action_id,
            public,
            start_clock,
            deadline,
            accumulated_cost,
            held_preference,
        }
    }
    pub fn state_id(&self) -> &StableId {
        &self.state_id
    }
    pub fn public_bindings(&self) -> &CohortPublicBindingsInputV2 {
        &self.public
    }
    pub fn deadline(&self) -> u8 {
        self.deadline
    }
    pub fn held_preference(&self) -> [FixedQ32; 2] {
        self.held_preference
    }
    pub fn action_id(&self) -> &StableId {
        &self.action_id
    }
    pub fn start_clock(&self) -> u8 {
        self.start_clock
    }
    pub fn accumulated_cost(&self) -> FixedQ32 {
        self.accumulated_cost
    }
}

/// Original outcome/private next-state are audit join fields, never Done keys.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CohortRecordInputV2 {
    sample_id: StableId,
    evidence: Digest32,
    state_id: StableId,
    action_id: StableId,
    private_join_next_state: StableId,
    outcome: FixedQ32,
    completion: CohortCompletionInputV2,
}
impl CohortRecordInputV2 {
    pub fn new(
        sample_id: StableId,
        evidence: Digest32,
        state_id: StableId,
        action_id: StableId,
        private_join_next_state: StableId,
        outcome: FixedQ32,
        completion: CohortCompletionInputV2,
    ) -> Self {
        Self {
            sample_id,
            evidence,
            state_id,
            action_id,
            private_join_next_state,
            outcome,
            completion,
        }
    }
    pub fn state_id(&self) -> &StableId {
        &self.state_id
    }
    pub fn action_id(&self) -> &StableId {
        &self.action_id
    }
    pub fn sample_id(&self) -> &StableId {
        &self.sample_id
    }
    pub fn evidence(&self) -> Digest32 {
        self.evidence
    }
    pub fn private_join_next_state(&self) -> &StableId {
        &self.private_join_next_state
    }
    pub fn outcome(&self) -> FixedQ32 {
        self.outcome
    }
    pub fn completion(&self) -> &CohortCompletionInputV2 {
        &self.completion
    }
}

/// Construction/parsing before this borrowed input is outside this module's meter.
#[derive(Clone, Debug)]
pub struct CohortSourceInputV2 {
    origin: CohortOriginInputV2,
    context: CohortContextInputV2,
    profile: CohortObservationProfileV2,
    records: Vec<CohortRecordInputV2>,
}
impl CohortSourceInputV2 {
    pub fn new(
        origin: CohortOriginInputV2,
        context: CohortContextInputV2,
        profile: CohortObservationProfileV2,
        records: Vec<CohortRecordInputV2>,
    ) -> Self {
        Self {
            origin,
            context,
            profile,
            records,
        }
    }
}

/// No public constructor, Clone, mutable accessor, or conversion from a receipt.
#[derive(Debug)]
pub struct CohortFrozenSourceV2 {
    origin: CohortOriginInputV2,
    context: CohortContextInputV2,
    records: Vec<CohortRecordInputV2>,
    canonical: Vec<u8>,
    digest: Digest32,
}
impl CohortFrozenSourceV2 {
    pub fn origin(&self) -> &CohortOriginInputV2 {
        &self.origin
    }
    pub fn context(&self) -> &CohortContextInputV2 {
        &self.context
    }
    pub fn digest(&self) -> Digest32 {
        self.digest
    }
    pub fn sample_count(&self) -> usize {
        self.records.len()
    }
    pub fn canonical_bytes(&self) -> &[u8] {
        &self.canonical
    }
    /// Audit only. These records are not individually controllable nodes.
    pub fn records(&self) -> &[CohortRecordInputV2] {
        &self.records
    }
    pub fn synthetic(&self) -> bool {
        true
    }
    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
}

/// A failed attempt retains received rows and the validated canonical prefix.
#[derive(Debug, Default)]
pub struct CohortPreparationV2 {
    origin: Option<CohortOriginInputV2>,
    context: Option<CohortContextInputV2>,
    profile: Option<CohortObservationProfileV2>,
    records: Vec<CohortRecordInputV2>,
    canonical: Vec<u8>,
    validated: usize,
}
impl CohortPreparationV2 {
    pub fn origin(&self) -> Option<&CohortOriginInputV2> {
        self.origin.as_ref()
    }
    pub fn context(&self) -> Option<&CohortContextInputV2> {
        self.context.as_ref()
    }
    pub fn declared_profile(&self) -> Option<CohortObservationProfileV2> {
        self.profile
    }
    pub fn received_records(&self) -> &[CohortRecordInputV2] {
        &self.records
    }
    pub fn validated_records(&self) -> usize {
        self.validated
    }
    pub fn canonical_prefix(&self) -> &[u8] {
        &self.canonical
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CohortErrorV2 {
    Episode(EpisodeWorkFailureV1),
    Control(WorkControlError),
    Arithmetic,
    Shape,
    Identity,
    UnsupportedObservationProfile,
    AlreadyPrepared,
    NotPrepared,
    Unwound,
    RowBinding { row: usize },
    DuplicateSample { row: usize },
    DuplicateEvidence { row: usize },
    OutcomeRange { row: usize },
    InvalidDuration { row: usize },
    CostDomain { row: usize },
    MissingCompletionMetadata { row: usize },
    UnknownCompletion { row: usize },
    RightCensored { row: usize },
    HiddenPublicField { row: usize, field: &'static str },
    MissingPublicField { row: usize, field: &'static str },
    Membership,
    AssessmentShape,
    AssessmentIdentity,
    AssessmentBinding { row: usize },
    PostProgram { program: usize },
    UnmodeledWaitingCost,
    ValuationAlreadyStarted,
    ValuationNotPrepared,
    ValuationIncomplete,
    CoordinateCreditAlreadyStarted,
    CoordinateCreditBinding,
    CoordinateCreditIncomplete,
    Numeric(crate::RiccatiErrorV1),
}
impl fmt::Display for CohortErrorV2 {
    fn fmt(&self, out: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(out, "{self:?}")
    }
}
impl Error for CohortErrorV2 {}

fn meter_error(error: WorkMeterError) -> CohortErrorV2 {
    match error {
        WorkMeterError::Control(error) => CohortErrorV2::Control(error),
        WorkMeterError::Arithmetic => CohortErrorV2::Arithmetic,
        WorkMeterError::Episode(error) => CohortErrorV2::Episode(error),
    }
}
fn charge(meter: &mut dyn WorkMeter, work: &mut u64, units: u64) -> Result<(), CohortErrorV2> {
    meter.charge(work, units).map_err(meter_error)
}
fn checkpoint(meter: &mut dyn WorkMeter, work: u64) -> Result<(), CohortErrorV2> {
    meter.checkpoint(work).map_err(meter_error)
}
fn public_field<'a, T>(
    field: &'a CohortPublicFieldInputV2<T>,
    row: usize,
    name: &'static str,
) -> Result<&'a T, CohortErrorV2> {
    match field {
        CohortPublicFieldInputV2::Public(value) => Ok(value),
        CohortPublicFieldInputV2::Hidden => {
            Err(CohortErrorV2::HiddenPublicField { row, field: name })
        }
        CohortPublicFieldInputV2::Missing => {
            Err(CohortErrorV2::MissingPublicField { row, field: name })
        }
    }
}
type Completion<'a> = (u8, &'a StableId, &'a StableId, FixedQ32);
fn completion(record: &CohortRecordInputV2, row: usize) -> Result<Completion<'_>, CohortErrorV2> {
    match &record.completion {
        CohortCompletionInputV2::Complete {
            duration,
            mark,
            public_next_state,
            paid_fee,
        } => Ok((
            *duration,
            public_field(mark, row, "mark")?,
            public_field(public_next_state, row, "public_next_state")?,
            *public_field(paid_fee, row, "paid_fee")?,
        )),
        CohortCompletionInputV2::Unknown => Err(CohortErrorV2::UnknownCompletion { row }),
        CohortCompletionInputV2::RightCensored { .. } => Err(CohortErrorV2::RightCensored { row }),
        CohortCompletionInputV2::Missing => Err(CohortErrorV2::MissingCompletionMetadata { row }),
    }
}
fn append_id(bytes: &mut Vec<u8>, value: &StableId) {
    bytes.extend_from_slice(&(value.as_str().len() as u32).to_be_bytes());
    bytes.extend_from_slice(value.as_str().as_bytes());
}

#[cfg(test)]
#[path = "cohort_source_rejection_tests.rs"]
mod rejection_tests;
#[cfg(test)]
#[path = "cohort_source_tests.rs"]
mod tests;
