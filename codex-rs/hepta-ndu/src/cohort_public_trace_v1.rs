//! Declared complete public histories for one committed service.
//! This does not attest observations, identify a physical law, or select actions.
//! Private row identities never split a public decision or observation node.

use std::error::Error;
use std::fmt;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::StableId;

use crate::CohortContextInputV2;
use crate::CohortOriginInputV2;
use crate::CohortTransportArithmeticV2;
use crate::RiccatiErrorV1;
use crate::RiccatiIntervalV1;
use crate::episode_work::EpisodeWorkFailureV1;

#[path = "cohort_public_trace_build.rs"]
mod build;
#[path = "cohort_public_trace_owner.rs"]
mod owner;
#[path = "cohort_public_trace_prepare.rs"]
mod prepare;
#[path = "cohort_public_trace_solve.rs"]
mod solve;
pub use owner::EpisodePublicTraceV1;

pub const PUBLIC_TRACE_MAX_RECORDS_V1: usize = 64;
pub const PUBLIC_TRACE_MAX_EVENTS_V1: usize = 32;
pub const PUBLIC_TRACE_MAX_MARK_BYTES_V1: usize = 1_024;
pub const PUBLIC_TRACE_MAX_TOTAL_MARK_BYTES_V1: usize = 65_536;
const MAX_ID_BYTES: usize = 128;
const MAX_KEY_BYTES: usize = 1_280;
const MAX_CANONICAL_BYTES: usize = 524_288;
const MAX_NODES: usize = 1 + PUBLIC_TRACE_MAX_RECORDS_V1 * PUBLIC_TRACE_MAX_EVENTS_V1;
const HEADER_WORK: u64 = 8_192;
const EVENT_WORK: u64 = 256 + MAX_KEY_BYTES as u64;
const TERMINAL_WORK: u64 = 256;
const Q: i64 = 1_i64 << 32;

/// Declared grid coordinates. Live admission must obtain these from its owner.
#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd)]
pub struct PublicTraceInstantV1 {
    pub tick: u8,
    pub ordinal: u16,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum PublicTracePhaseV1 {
    Committed,
    PrepayPending,
    PrepaySettled,
    ServicePending,
    AwaitingAcknowledgement,
    Complete,
}

/// Every variant is an observation, not a new optional action.
/// Mark bytes must include every signal visible under the declared protocol.
#[derive(Clone, Debug, Eq, PartialEq)]
pub enum PublicTraceSignalV1 {
    PrepayStarted,
    StillPending,
    Mark { kind: StableId, bytes: Vec<u8> },
    PaymentSettled { paid_fee: FixedQ32 },
    ServiceStarted,
    ServiceDone,
    Acknowledged,
}

/// The private receipt is present only for PaymentSettled. It is retained in
/// source identity but excluded from the public grouping key.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PublicTraceEventInputV1 {
    pub at: PublicTraceInstantV1,
    pub signal: PublicTraceSignalV1,
    pub private_payment_receipt: Option<Digest32>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum PublicTraceCompletionV1 {
    Complete { gross_assessment: FixedQ32 },
    Unknown,
    RightCensored,
    Missing,
}

/// Audit fields are not observations. The assessor is fixed by origin.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PublicTraceRecordInputV1 {
    pub sample_id: StableId,
    pub evidence: Digest32,
    pub private_next_state: StableId,
    pub events: Vec<PublicTraceEventInputV1>,
    pub completion: PublicTraceCompletionV1,
}

/// Input construction is a separate admitted prefix. This borrowed-input API
/// meters its own validation, retained copies, grouping, hashing, and arithmetic.
/// Context includes the original committed clock and already-paid Plan cost.
#[derive(Clone, Debug)]
pub struct PublicTraceSourceInputV1 {
    pub origin: CohortOriginInputV2,
    pub context: CohortContextInputV2,
    pub records: Vec<PublicTraceRecordInputV1>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum PublicTraceScopeV1 {
    CommittedRequestThroughAcknowledgement,
}

/// No public constructor or mutable accessor. Children are forward indices;
/// members refer to the original source rows, never new samples.
#[derive(Debug)]
pub struct PublicTraceNodeV1 {
    at: PublicTraceInstantV1,
    phase: PublicTracePhaseV1,
    cost: FixedQ32,
    public_key: Vec<u8>,
    members: Vec<usize>,
    children: Vec<usize>,
}
impl PublicTraceNodeV1 {
    pub fn at(&self) -> PublicTraceInstantV1 {
        self.at
    }
    pub fn phase(&self) -> PublicTracePhaseV1 {
        self.phase
    }
    pub fn accumulated_cost(&self) -> FixedQ32 {
        self.cost
    }
    pub fn public_event_bytes(&self) -> &[u8] {
        &self.public_key
    }
    pub fn member_indices(&self) -> &[usize] {
        &self.members
    }
    pub fn child_indices(&self) -> &[usize] {
        &self.children
    }
}

/// A failed preparation retains the received rows and canonical prefix.
/// Only the owning episode can complete or consume this object.
#[derive(Debug)]
pub struct PublicTracePreparationV1 {
    origin: Option<CohortOriginInputV2>,
    context: Option<CohortContextInputV2>,
    records: Vec<PublicTraceRecordInputV1>,
    canonical: Vec<u8>,
    nodes: Vec<PublicTraceNodeV1>,
    terminal_values: Vec<RiccatiIntervalV1>,
    validated: usize,
    complete: bool,
    digest: Option<Digest32>,
}
impl PublicTracePreparationV1 {
    fn empty() -> Self {
        Self {
            origin: None,
            context: None,
            records: Vec::new(),
            canonical: Vec::new(),
            nodes: Vec::new(),
            terminal_values: Vec::new(),
            validated: 0,
            complete: false,
            digest: None,
        }
    }
    pub fn origin(&self) -> Option<&CohortOriginInputV2> {
        self.origin.as_ref()
    }
    pub fn context(&self) -> Option<&CohortContextInputV2> {
        self.context.as_ref()
    }
    pub fn received_records(&self) -> &[PublicTraceRecordInputV1] {
        &self.records
    }
    pub fn canonical_prefix(&self) -> &[u8] {
        &self.canonical
    }
    pub fn nodes(&self) -> &[PublicTraceNodeV1] {
        &self.nodes
    }
    pub fn terminal_values(&self) -> &[RiccatiIntervalV1] {
        &self.terminal_values
    }
    pub fn validated_records(&self) -> usize {
        self.validated
    }
    pub fn complete(&self) -> bool {
        self.complete
    }
    pub fn digest(&self) -> Option<Digest32> {
        self.digest
    }
}

#[derive(Debug)]
pub struct PublicTraceValuationAttemptV1 {
    node: usize,
    mass: u32,
    accumulated_mass: u32,
    lower_sum: i128,
    upper_sum: i128,
    arithmetic: Option<CohortTransportArithmeticV2>,
}
impl PublicTraceValuationAttemptV1 {
    pub fn node(&self) -> usize {
        self.node
    }
    pub fn mass(&self) -> u32 {
        self.mass
    }
    pub fn accumulated_mass(&self) -> u32 {
        self.accumulated_mass
    }
    pub fn sums(&self) -> (i128, i128) {
        (self.lower_sum, self.upper_sum)
    }
    pub fn arithmetic(&self) -> Option<&CohortTransportArithmeticV2> {
        self.arithmetic.as_ref()
    }
}

/// An inspectable numerical result; it is not a ledger completion capability.
#[derive(Debug)]
pub struct PublicTraceValuationReceiptV1 {
    source: Digest32,
    value: RiccatiIntervalV1,
    original_records: u32,
    transport_calls: u32,
}
impl PublicTraceValuationReceiptV1 {
    pub fn source_digest(&self) -> Digest32 {
        self.source
    }
    pub fn value(&self) -> RiccatiIntervalV1 {
        self.value
    }
    pub fn original_records(&self) -> u32 {
        self.original_records
    }
    pub fn transport_calls(&self) -> u32 {
        self.transport_calls
    }
    pub fn scope(&self) -> PublicTraceScopeV1 {
        PublicTraceScopeV1::CommittedRequestThroughAcknowledgement
    }
    pub fn synthetic(&self) -> bool {
        true
    }
    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum PublicTraceErrorV1 {
    Work(EpisodeWorkFailureV1),
    Numeric(RiccatiErrorV1),
    Arithmetic,
    Shape,
    Identity,
    AlreadyPrepared,
    NotPrepared,
    ValuationAlreadyStarted,
    Incomplete,
    Membership,
    Unwound,
    DuplicateSample { row: usize },
    DuplicateEvidence { row: usize },
    UnknownCompletion { row: usize },
    RightCensored { row: usize },
    MissingCompletion { row: usize },
    Clock { row: usize, event: usize },
    Phase { row: usize, event: usize },
    Payment { row: usize, event: usize },
    CostDomain { row: usize, event: usize },
    NextBoundary { node: usize },
}
impl fmt::Display for PublicTraceErrorV1 {
    fn fmt(&self, out: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(out, "{self:?}")
    }
}
impl Error for PublicTraceErrorV1 {}

#[cfg(test)]
#[path = "cohort_public_trace_failure_tests.rs"]
mod failure_tests;
#[cfg(test)]
#[path = "cohort_public_trace_tests.rs"]
mod tests;
