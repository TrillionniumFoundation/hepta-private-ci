//! Closed retained results of the opt-in direct-quarter credit owner.
//! These values grant no CURRENT publication, adoption or external effect.
use crate::CellDirectQuarterReceiptV1;
use crate::CellMemCreditParameterV1;
use crate::CellMemReceiptV1;
use crate::CellMemResultMaterialV1;
use crate::CellMemStepInputV1;
use crate::CellVersionTraceReceiptV1;
use crate::cell_mem_credit_types::*;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use std::sync::Arc;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellMemWriteOriginV1 {
    pub(crate) identity: Digest32,
    pub(crate) parameters: Arc<CellMemCreditParameterV1>,
    pub(crate) input: CellMemStepInputV1,
    pub(crate) window: CellMemCreditWindowV1,
    pub(crate) forward: CellDirectQuarterReceiptV1,
    pub(crate) birth: CellVersionTraceReceiptV1,
    pub(crate) advance: CellVersionTraceReceiptV1,
}
impl CellMemWriteOriginV1 {
    pub fn identity(&self) -> Digest32 {
        self.identity
    }
    pub fn parameters(&self) -> &CellMemCreditParameterV1 {
        &self.parameters
    }
    pub fn input(&self) -> &CellMemStepInputV1 {
        &self.input
    }
    pub fn window(&self) -> CellMemCreditWindowV1 {
        self.window
    }
    pub fn forward(&self) -> &CellDirectQuarterReceiptV1 {
        &self.forward
    }
    pub fn birth(&self) -> &CellVersionTraceReceiptV1 {
        &self.birth
    }
    pub fn advance(&self) -> &CellVersionTraceReceiptV1 {
        &self.advance
    }
    pub fn value_q24(&self) -> i32 {
        self.forward.value_q24() as i32
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellMemCreditWriteReceiptV1 {
    pub(crate) origin: Arc<CellMemWriteOriginV1>,
    pub(crate) receipt: CellMemReceiptV1,
    pub(crate) material: Arc<CellMemResultMaterialV1>,
    pub(crate) observed_at: u64,
    pub(crate) completion: CellMemCreditCompletionV1,
}
impl CellMemCreditWriteReceiptV1 {
    pub fn origin(&self) -> &CellMemWriteOriginV1 {
        &self.origin
    }
    pub fn receipt(&self) -> &CellMemReceiptV1 {
        &self.receipt
    }
    pub fn material(&self) -> &CellMemResultMaterialV1 {
        &self.material
    }
    pub fn observed_at_micros(&self) -> u64 {
        self.observed_at
    }
    pub fn completion(&self) -> CellMemCreditCompletionV1 {
        self.completion
    }
}

/// One actual historical HOLD/READ and a fixed slot/loss/source binding.
/// Returning an exact historical duplicate does not renew its original deadline.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellMemReadUseV1 {
    pub(crate) request: CellMemCreditReadRequestV1,
    pub(crate) origin: Arc<CellMemWriteOriginV1>,
    pub(crate) receipt: CellMemReceiptV1,
    pub(crate) material: Arc<CellMemResultMaterialV1>,
    pub(crate) observed_at: u64,
    pub(crate) completion: CellMemCreditCompletionV1,
}
impl CellMemReadUseV1 {
    pub fn use_id(&self) -> &StableId {
        &self.request.use_id
    }
    pub fn request(&self) -> &CellMemCreditReadRequestV1 {
        &self.request
    }
    pub fn origin(&self) -> &CellMemWriteOriginV1 {
        &self.origin
    }
    pub fn receipt(&self) -> &CellMemReceiptV1 {
        &self.receipt
    }
    pub fn material(&self) -> &CellMemResultMaterialV1 {
        &self.material
    }
    pub fn observed_at_micros(&self) -> u64 {
        self.observed_at
    }
    pub fn completion(&self) -> CellMemCreditCompletionV1 {
        self.completion
    }
    pub fn value_q24(&self) -> i32 {
        self.origin.value_q24()
    }
    pub fn captured_within_original_window(&self) -> bool {
        self.completion == CellMemCreditCompletionV1::CapturedWithinWindow
    }
}

/// A numerical candidate for the exact parent and retained consumed-key set.
/// Summed loss credit with eta <= 1 does not imply descent for arbitrary counts.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellMemCreditCandidateV1 {
    pub(crate) use_material: Arc<CellMemReadUseV1>,
    pub(crate) outcome: CellMemCreditOutcomeV1,
    pub(crate) trace: CellVersionTraceReceiptV1,
    pub(crate) cumulative: i128,
    pub(crate) accepted_cumulative: i128,
    pub(crate) consumption_key: Digest32,
    pub(crate) consumed_keys: Vec<Digest32>,
    pub(crate) accepted_keys: Vec<Digest32>,
    pub(crate) expired_keys: Vec<Digest32>,
    pub(crate) abandoned_count: usize,
    pub(crate) candidate: Arc<Vec<u8>>,
    pub(crate) settlement_window: CellMemCreditWindowV1,
    pub(crate) observed_at: u64,
    pub(crate) completion: CellMemCreditCompletionV1,
}
impl CellMemCreditCandidateV1 {
    pub fn parameters(&self) -> &CellMemCreditParameterV1 {
        self.use_material.origin.parameters()
    }
    pub fn use_material(&self) -> &CellMemReadUseV1 {
        &self.use_material
    }
    pub fn outcome(&self) -> &CellMemCreditOutcomeV1 {
        &self.outcome
    }
    pub fn trace_receipt(&self) -> &CellVersionTraceReceiptV1 {
        &self.trace
    }
    pub fn credit_q24(&self) -> i64 {
        self.trace.credits_q24()[0]
    }
    /// Exact numerical encoder input. An expired candidate is retained only as
    /// an observed hypothetical edit and never advances accepted cumulative.
    pub fn cumulative_credit_q24(&self) -> i128 {
        self.cumulative
    }
    pub fn accepted_cumulative_credit_q24(&self) -> i128 {
        self.accepted_cumulative
    }
    pub fn consumption_key(&self) -> Digest32 {
        self.consumption_key
    }
    pub fn consumed_keys(&self) -> &[Digest32] {
        &self.consumed_keys
    }
    pub fn consumed_unique_use_count(&self) -> usize {
        self.consumed_keys.len()
    }
    pub fn accepted_keys(&self) -> &[Digest32] {
        &self.accepted_keys
    }
    pub fn expired_keys(&self) -> &[Digest32] {
        &self.expired_keys
    }
    pub fn accepted_unique_use_count(&self) -> usize {
        self.accepted_keys.len()
    }
    pub fn expired_unique_use_count(&self) -> usize {
        self.expired_keys.len()
    }
    pub fn abandoned_at_capture_count(&self) -> usize {
        self.abandoned_count
    }
    pub fn captured_within_settlement_window(&self) -> bool {
        self.completion == CellMemCreditCompletionV1::CapturedWithinWindow
    }
    pub fn candidate_head_bytes(&self) -> &[u8] {
        &self.candidate
    }
    pub fn settlement_window(&self) -> CellMemCreditWindowV1 {
        self.settlement_window
    }
    pub fn observed_at_micros(&self) -> u64 {
        self.observed_at
    }
    pub fn completion(&self) -> CellMemCreditCompletionV1 {
        self.completion
    }
    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
}

/// BEGIN charges one possible call. A missing return remains in [0,1], even if
/// a crash occurred before actual dispatch. Returned counts rely on the actual
/// selected port's contract; these are not independent execution attestations.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct CellMemCreditUsageV1 {
    pub(crate) begun: u64,
    pub(crate) returned: u64,
    pub(crate) returned_wall_nanos: u128,
    pub(crate) journal_bytes: u64,
    pub(crate) material_bytes: u64,
}
impl CellMemCreditUsageV1 {
    pub fn native_call_lower_bound(&self) -> u64 {
        self.returned
    }
    pub fn native_call_upper_bound(&self) -> u64 {
        self.begun
    }
    pub fn unresolved_call_upper_bound(&self) -> u64 {
        self.begun - self.returned
    }
    pub fn returned_transport_wall_nanos(&self) -> u128 {
        self.returned_wall_nanos
    }
    pub fn journal_bytes(&self) -> u64 {
        self.journal_bytes
    }
    pub fn material_bytes(&self) -> u64 {
        self.material_bytes
    }
}

/// Current owner counters for one exact parameter parent, not task-level gain.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct CellMemCreditConsumptionCountsV1 {
    pub(crate) accepted: usize,
    pub(crate) expired: usize,
    pub(crate) abandoned: usize,
    pub(crate) open: usize,
}
impl CellMemCreditConsumptionCountsV1 {
    pub fn accepted(&self) -> usize {
        self.accepted
    }
    pub fn expired(&self) -> usize {
        self.expired
    }
    pub fn abandoned(&self) -> usize {
        self.abandoned
    }
    pub fn open(&self) -> usize {
        self.open
    }
}
