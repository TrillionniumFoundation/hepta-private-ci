//! Stable identities retained from the original governed iteration terminal format.

use std::error::Error as StdError;
use std::fmt;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd)]
pub enum IterationPlasticityKindV1 {
    Parameter,
    Topology,
}

#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd)]
pub enum IterationPlasticityTerminalDispositionV1 {
    ParameterCommitted,
    TopologyCommitted,
    ZeroEligibleSignals,
    PolicyDisabledUpdates,
    IncompleteCoverage,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct IterationPlasticityTerminalReceiptV1 {
    pub sequence: u64,
    pub envelope_id: StableId,
    pub envelope_digest: Digest32,
    pub freeze_digest: Digest32,
    pub proposal_id: StableId,
    pub candidate_generation: u64,
    pub kind: IterationPlasticityKindV1,
    pub disposition: IterationPlasticityTerminalDispositionV1,
    pub request_digest: Digest32,
    pub terminal_payload_digest: Digest32,
    pub coverage_digest: Digest32,
    pub observed_unix_seconds: u64,
    pub predecessor_frame_digest: Digest32,
    pub frame_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum DurableIterationJournalErrorV1 {
    Busy,
    NotRegular,
    InvalidScope,
    InvalidFence,
    InvalidLimit,
    BootstrapRequiresEmptyFile,
    ContextMismatch,
    Capacity,
    Conflict,
    Corrupt,
    Poisoned,
    Indeterminate(std::io::ErrorKind),
    Io(std::io::ErrorKind),
    Arithmetic,
}
impl fmt::Display for DurableIterationJournalErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl StdError for DurableIterationJournalErrorV1 {}
impl From<std::io::Error> for DurableIterationJournalErrorV1 {
    fn from(value: std::io::Error) -> Self {
        Self::Io(value.kind())
    }
}
