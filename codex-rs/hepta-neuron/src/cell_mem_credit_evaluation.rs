//! Read-only, owner-selected accepted consumption prefix. No public constructor.
//! The prefix is not an all-issued cohort; its receipt grants no adoption rights.
use crate::CellMemCreditCandidateV1;
use crate::CellMemCreditConsumptionCountsV1;
use crate::CellScopeV1;
use crate::JournalAnchor;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use std::sync::Arc;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellMemCreditAcceptedPrefixV1 {
    pub(crate) owner_identity: Digest32,
    pub(crate) scope: CellScopeV1,
    pub(crate) identity: Digest32,
    pub(crate) canonical: Vec<u8>,
    pub(crate) candidate: Arc<CellMemCreditCandidateV1>,
    pub(crate) rows: Vec<Arc<CellMemCreditCandidateV1>>,
    pub(crate) eta_q24: u32,
    pub(crate) target_sum_q24: i128,
    pub(crate) target_square_sum_q48: i128,
    pub(crate) cumulative_credit_q24: i128,
    pub(crate) observed_credit_anchor: Option<JournalAnchor>,
    pub(crate) observed_mem_anchor: Option<JournalAnchor>,
    pub(crate) counts_at_observation: CellMemCreditConsumptionCountsV1,
}
impl CellMemCreditAcceptedPrefixV1 {
    pub fn identity(&self) -> Digest32 {
        self.identity
    }
    pub fn canonical_bytes(&self) -> &[u8] {
        &self.canonical
    }
    pub fn owner_identity(&self) -> Digest32 {
        self.owner_identity
    }
    pub fn scope(&self) -> &CellScopeV1 {
        &self.scope
    }
    pub fn candidate(&self) -> &CellMemCreditCandidateV1 {
        &self.candidate
    }
    /// Exact original accepted rows in the selected candidate's key order.
    pub fn rows(&self) -> &[Arc<CellMemCreditCandidateV1>] {
        &self.rows
    }
    pub fn use_count(&self) -> usize {
        self.rows.len()
    }
    pub fn eta_q24(&self) -> u32 {
        self.eta_q24
    }
    pub fn target_sum_q24(&self) -> i128 {
        self.target_sum_q24
    }
    pub fn target_square_sum_q48(&self) -> i128 {
        self.target_square_sum_q48
    }
    pub fn cumulative_credit_q24(&self) -> i128 {
        self.cumulative_credit_q24
    }
    pub fn observed_credit_anchor(&self) -> Option<JournalAnchor> {
        self.observed_credit_anchor
    }
    pub fn observed_mem_anchor(&self) -> Option<JournalAnchor> {
        self.observed_mem_anchor
    }
    /// Later suffix/open/expired/abandoned rows are reported, not added to N.
    pub fn counts_at_observation(&self) -> CellMemCreditConsumptionCountsV1 {
        self.counts_at_observation
    }
    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
}
