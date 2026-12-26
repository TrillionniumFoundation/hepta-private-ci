//! Private records for one retained evaluation result; no release or source authority.

use codex_hepta_types::Digest32;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) struct ProductEvaluationJournalLimitsV2 {
    pub(crate) max_input_bytes: usize,
    pub(crate) max_result_bytes: usize,
    pub(crate) max_attempts: u32,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) enum StoredInputOriginV2 {
    FreshProvider,
    RetainedInputs,
}

/// A local durable record. The caller separately confirms its external authority anchor.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) struct StoredProductResultRefV2<'a> {
    pub(crate) attempt_id: u32,
    pub(crate) execution_digest: Digest32,
    pub(crate) measured_ns: u64,
    pub(crate) origin: StoredInputOriginV2,
    pub(crate) raw_inputs_digest: Digest32,
    pub(crate) bytes: &'a [u8],
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) struct ResultHeader {
    pub(super) attempt_id: u32,
    pub(super) execution_digest: Digest32,
    pub(super) measured_ns: u64,
    pub(super) origin: StoredInputOriginV2,
    pub(super) raw_inputs_digest: Digest32,
}

pub(super) struct StoredResult {
    pub(super) header: ResultHeader,
    pub(super) bytes: Vec<u8>,
}
