//! Explicit wire shapes for existing signed learning facts. Deserialization
//! only checks structure; the original LedgerWriter still verifies admission.

use codex_hepta_learning_ledger::AppendDisposition;
use codex_hepta_learning_ledger::AppendReceipt;
use codex_hepta_learning_ledger::AuthenticatedPrincipalV1;
use codex_hepta_learning_ledger::CandidateSetCompletenessReceiptV1;
use codex_hepta_learning_ledger::HistoricalAppendReceiptV1;
use codex_hepta_learning_ledger::HistoricalAppendStateV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LedgerAnchor;
use codex_hepta_learning_ledger::LedgerWitnessFrontier;
use codex_hepta_learning_ledger::ProductionDecisionV2;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::LogicalSequence;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

use super::scalars::*;
use crate::NativeTerminalDecisionV1;

#[derive(Serialize, Deserialize)]
#[serde(remote = "LearningEvidenceRoleV1", rename_all = "snake_case")]
pub(super) enum Role {
    Generator,
    Observer,
    Evaluator,
    CreditAllocator,
    UnlearningAuthority,
    Selector,
}

#[derive(Serialize, Deserialize)]
#[serde(remote = "AuthenticatedPrincipalV1", deny_unknown_fields)]
pub(super) struct Principal {
    #[serde(with = "id")]
    principal_id: StableId,
    #[serde(with = "digest")]
    credential_chain_digest: Digest32,
    #[serde(with = "digest")]
    signing_key_digest: Digest32,
    #[serde(with = "digest")]
    scope_digest: Digest32,
    authority_epoch: u64,
    authenticated_at: u64,
    expires_at: u64,
}

#[derive(Serialize, Deserialize)]
#[serde(remote = "SignedLearningEvidenceV1", deny_unknown_fields)]
pub(super) struct Evidence {
    #[serde(with = "id")]
    evidence_id: StableId,
    #[serde(with = "id")]
    principal_id: StableId,
    #[serde(with = "Role")]
    role: LearningEvidenceRoleV1,
    #[serde(with = "digest")]
    trust_digest: Digest32,
    #[serde(with = "digest")]
    scope_digest: Digest32,
    #[serde(with = "digest")]
    objective_digest: Digest32,
    authority_epoch: u64,
    issued_at: u64,
    expires_at: u64,
    #[serde(with = "digest")]
    payload_digest: Digest32,
    #[serde(with = "signature")]
    signature: [u8; 64],
}

#[derive(Serialize, Deserialize)]
#[serde(remote = "CandidateSetCompletenessReceiptV1", deny_unknown_fields)]
struct Completeness {
    #[serde(with = "id")]
    set_id: StableId,
    #[serde(with = "digest")]
    state_digest: Digest32,
    #[serde(with = "id")]
    generator_id: StableId,
    #[serde(with = "digest")]
    generator_code_digest: Digest32,
    #[serde(with = "digest")]
    grammar_digest: Digest32,
    #[serde(with = "digest")]
    hard_filter_digest: Digest32,
    #[serde(with = "digest")]
    truncation_digest: Digest32,
    #[serde(with = "digest")]
    candidates_digest: Digest32,
    candidate_count: u32,
    omitted_count_bound: u32,
    #[serde(with = "digest")]
    canonical_order_digest: Digest32,
    complete_for_generator: bool,
}

#[derive(Serialize, Deserialize)]
#[serde(remote = "ProductionDecisionV2", deny_unknown_fields)]
struct Decision {
    #[serde(with = "id")]
    record_id: StableId,
    #[serde(with = "id")]
    episode_id: StableId,
    #[serde(with = "digest")]
    run_snapshot_digest: Digest32,
    #[serde(with = "digest")]
    objective_digest: Digest32,
    #[serde(with = "digest")]
    policy_digest: Digest32,
    #[serde(with = "ids")]
    candidate_ids: Vec<StableId>,
    #[serde(with = "id")]
    selected_candidate_id: StableId,
    #[serde(with = "probability")]
    selected_propensity: ProbabilityQ32,
    #[serde(with = "Completeness")]
    completeness: CandidateSetCompletenessReceiptV1,
    #[serde(with = "digest")]
    support_digest: Digest32,
}

#[derive(Serialize, Deserialize)]
#[serde(remote = "NativeTerminalDecisionV1", deny_unknown_fields)]
pub(super) struct NativeDecision {
    #[serde(with = "digest")]
    predecessor: Digest32,
    #[serde(with = "Decision")]
    decision: ProductionDecisionV2,
    #[serde(with = "Evidence")]
    evidence: SignedLearningEvidenceV1,
}

#[derive(Serialize, Deserialize)]
#[serde(remote = "AppendDisposition", rename_all = "snake_case")]
enum Disposition {
    Appended,
    IdempotentReplay,
}

#[derive(Serialize, Deserialize)]
#[serde(remote = "AppendReceipt", deny_unknown_fields)]
pub(super) struct Append {
    #[serde(with = "Disposition")]
    disposition: AppendDisposition,
    #[serde(with = "sequence")]
    sequence: LogicalSequence,
    #[serde(with = "digest")]
    event_digest: Digest32,
    #[serde(with = "digest")]
    chain_digest: Digest32,
}

#[derive(Serialize, Deserialize)]
#[serde(remote = "HistoricalAppendStateV1", rename_all = "snake_case")]
enum HistoryState {
    WitnessAcknowledged,
    LedgerCommittedUnacknowledged,
}

#[derive(Serialize, Deserialize)]
#[serde(remote = "LedgerAnchor", deny_unknown_fields)]
struct Anchor {
    sequence: u64,
    #[serde(with = "digest")]
    chain_digest: Digest32,
}

#[derive(Serialize, Deserialize)]
#[serde(remote = "LedgerWitnessFrontier", deny_unknown_fields)]
struct Witness {
    #[serde(with = "Anchor")]
    anchor: LedgerAnchor,
    segment: Option<usize>,
    sealed: bool,
}

#[derive(Serialize, Deserialize)]
#[serde(remote = "HistoricalAppendReceiptV1", deny_unknown_fields)]
pub(super) struct History {
    #[serde(with = "HistoryState")]
    state: HistoricalAppendStateV1,
    #[serde(with = "digest")]
    ledger_binding_digest: Digest32,
    #[serde(with = "Append")]
    append: AppendReceipt,
    #[serde(with = "Witness")]
    witness: LedgerWitnessFrontier,
}
