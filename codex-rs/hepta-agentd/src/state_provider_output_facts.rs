//! Original owner facts retained for a signed learning observation.
//! This public signing material grants no authority and does not end an Objective.

use codex_hepta_codex_adapter::PromptRuntimeDispatchRecordV1;
use codex_hepta_codex_adapter::PromptRuntimeTerminalRecordV1;
use codex_hepta_contracts::AgentId;
use codex_hepta_evidence::StoredProviderReceipt;
use codex_hepta_learning_ledger::RunStartAppendReceipt;
use codex_hepta_types::Digest32;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;

use crate::CanonicalPolicyAppendBindingV1;
use crate::RunSnapshot;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CanonicalProviderOutputFactsV1 {
    pub agent_id: AgentId,
    pub spawn_generation: u64,
    pub snapshot: RunSnapshot,
    pub run_revision: u64,
    pub context_attached_revision: u64,
    pub publication: RunStartAppendReceipt,
    pub context_digest: Digest32,
    pub compilation_receipt_digest: Digest32,
    pub selected_candidate_id: StableId,
    pub selected_propensity: ProbabilityQ32,
    pub original_policy: CanonicalPolicyAppendBindingV1,
    pub dispatch: PromptRuntimeDispatchRecordV1,
    pub terminal: PromptRuntimeTerminalRecordV1,
    pub provider_receipt: StoredProviderReceipt,
    pub observed_unix_ms: u64,
    pub deadline_unix_ms: u64,
}
