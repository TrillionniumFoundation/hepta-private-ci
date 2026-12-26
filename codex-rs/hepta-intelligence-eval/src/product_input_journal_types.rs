//! Crate-private records for the retained evaluation-input journal.

use std::io;

use codex_hepta_types::Digest32;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) struct ProductInputJournalLimitsV1 {
    pub(crate) max_input_bytes: usize,
    pub(crate) max_attempts: u32,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) struct ProductInputJournalAnchorV1 {
    pub(crate) sequence: u64,
    pub(crate) head: Digest32,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) enum ProductInputJournalStatusV1 {
    Prepared,
    ReleaseStarted,
    InputsDurable,
    Computing { attempt_id: u32 },
    ComputeFinished { attempt_id: u32 },
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) struct ProductInputJournalStateV1 {
    pub(crate) status: ProductInputJournalStatusV1,
    pub(crate) started_attempts: u32,
    pub(crate) poisoned: bool,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) enum ProductComputeOutcomeV1 {
    Success(Digest32),
    Failure(Digest32),
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) struct ProductComputeFinishV1 {
    pub(crate) outcome: ProductComputeOutcomeV1,
    pub(crate) measured_ns: u64,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) struct ProductComputeAttemptV1 {
    pub(crate) id: u32,
    pub(crate) finished: Option<ProductComputeFinishV1>,
}

#[derive(Debug)]
pub(crate) enum ProductInputJournalErrorV1 {
    InvalidLimits,
    InvalidBinding,
    LockUnavailable,
    Capacity,
    InvalidRecord,
    InvalidTransition,
    AnchorNotFound,
    Conflict,
    Poisoned,
    Allocation,
    Indeterminate(io::ErrorKind),
    Io(io::Error),
}
