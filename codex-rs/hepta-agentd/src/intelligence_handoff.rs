//! Process-local retention of the original policy intent and canonical admission.
//!
//! These objects cross only an explicitly installed host Composer. They have no
//! wire codec, grant no authority, and deliberately redact the signed material
//! from Debug. An original intent may have committed even when admission failed.
//! Retention here is not a durable journal or process-restart recovery.

use std::fmt;
use std::sync::Arc;

use codex_hepta_contracts::AgentId;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdIntuitionDecisionReceiptV2;
use crate::AgentdIntuitionPolicyError;
use crate::AgentdIntuitionServiceErrorV1;
use crate::NativeTerminalDecisionV1;
use crate::PreparedAgentdIntelligenceRunV1;
use crate::PreparedAgentdIntuitionDecisionV3;
use crate::RunReceipt;

#[path = "intelligence_handoff_owner.rs"]
mod owner;
pub use owner::AgentdCanonicalHandoffClaimV1;
pub use owner::AgentdCanonicalHandoffOwnerV1;
pub use owner::AgentdRetainingIntelligenceComposerV1;

/// The exact original append intent, retained before the sole learning writer
/// is called. Its existence does not establish authentication or commitment.
/// Only Agentd's authenticated preparation path constructs this value.
#[derive(Clone, Eq, PartialEq)]
pub struct AgentdOriginalDecisionHandoffV1 {
    owner: AgentId,
    spawn_generation: u64,
    host_binding_digest: Digest32,
    prepared_digest: Digest32,
    original: NativeTerminalDecisionV1,
}

impl fmt::Debug for AgentdOriginalDecisionHandoffV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.debug_struct("AgentdOriginalDecisionHandoffV1")
            .field("owner", &self.owner)
            .field("spawn_generation", &self.spawn_generation)
            .field("run_id", &self.original.decision.episode_id)
            .finish_non_exhaustive()
    }
}

impl AgentdOriginalDecisionHandoffV1 {
    pub fn owner(&self) -> &AgentId {
        &self.owner
    }

    pub fn spawn_generation(&self) -> u64 {
        self.spawn_generation
    }

    pub fn run_id(&self) -> &StableId {
        &self.original.decision.episode_id
    }

    /// Original signed material for this already installed host owner. This
    /// accessor never re-signs, refreshes a lease, or authorizes an append.
    pub fn original(&self) -> &NativeTerminalDecisionV1 {
        &self.original
    }

    pub(crate) fn from_prepared(
        identity: &AgentdIdentity,
        prepared: &PreparedAgentdIntuitionDecisionV3,
        predecessor: Digest32,
        evidence: Option<&SignedLearningEvidenceV1>,
    ) -> Result<Option<Arc<Self>>, AgentdError> {
        let original = match (prepared.production_decision(), evidence) {
            (Some(decision), Some(evidence)) => NativeTerminalDecisionV1 {
                predecessor,
                decision: decision.clone(),
                evidence: evidence.clone(),
            },
            (None, None) => return Ok(None),
            (Some(_), None) => {
                return Err(AgentdIntuitionServiceErrorV1::Policy(
                    AgentdIntuitionPolicyError::MissingDecisionEvidence,
                )
                .into());
            }
            (None, Some(_)) => {
                return Err(AgentdIntuitionServiceErrorV1::Policy(
                    AgentdIntuitionPolicyError::UnexpectedDecisionEvidence,
                )
                .into());
            }
        };
        Ok(Some(Arc::new(Self {
            owner: identity.agent_id.clone(),
            spawn_generation: identity.spawn_generation,
            host_binding_digest: prepared.host_binding_digest(),
            prepared_digest: prepared.prepared_digest(),
            original,
        })))
    }
}

/// Canonical preparation that actually reached ContextAttached with the exact
/// policy receipt. No public constructor or Deserialize implementation exists.
/// A worker must still use the current Agentd and FinalUse authorization paths.
#[derive(Clone, Eq, PartialEq)]
pub struct AgentdCanonicalReadyHandoffV1 {
    original: Arc<AgentdOriginalDecisionHandoffV1>,
    prepared: PreparedAgentdIntelligenceRunV1,
    run_receipt: RunReceipt,
    policy_receipt: AgentdIntuitionDecisionReceiptV2,
    admission_binding_digest: Digest32,
}

impl fmt::Debug for AgentdCanonicalReadyHandoffV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.debug_struct("AgentdCanonicalReadyHandoffV1")
            .field("run_id", &self.original.run_id())
            .field("admission_binding_digest", &self.admission_binding_digest)
            .finish_non_exhaustive()
    }
}

impl AgentdCanonicalReadyHandoffV1 {
    pub fn original(&self) -> &AgentdOriginalDecisionHandoffV1 {
        &self.original
    }

    pub fn prepared(&self) -> &PreparedAgentdIntelligenceRunV1 {
        &self.prepared
    }

    pub fn run_receipt(&self) -> &RunReceipt {
        &self.run_receipt
    }

    pub fn policy_receipt(&self) -> &AgentdIntuitionDecisionReceiptV2 {
        &self.policy_receipt
    }

    pub fn admission_binding_digest(&self) -> Digest32 {
        self.admission_binding_digest
    }

    pub(crate) fn from_admitted(
        original: Arc<AgentdOriginalDecisionHandoffV1>,
        prepared: PreparedAgentdIntelligenceRunV1,
        run_receipt: RunReceipt,
        policy_receipt: AgentdIntuitionDecisionReceiptV2,
        admission_binding_digest: Digest32,
    ) -> Result<Self, AgentdError> {
        let decision = &original.original.decision;
        if decision.episode_id != prepared.envelope.run_id
            || decision.run_snapshot_digest != prepared.envelope.snapshot_digest
            || decision.objective_digest != prepared.envelope.objective_digest
            || original.host_binding_digest != policy_receipt.host_binding_digest
            || policy_receipt.production_record_id.as_ref() != Some(&decision.record_id)
            || policy_receipt.learning.is_none()
            || admission_binding_digest.is_zero()
        {
            return Err(AgentdError::Protocol(
                "agentd.intelligence.handoff.original_binding_mismatch".to_string(),
            ));
        }
        Ok(Self {
            original,
            prepared,
            run_receipt,
            policy_receipt,
            admission_binding_digest,
        })
    }
}

pub(crate) struct CommittedIntuitionHandoffV1 {
    pub(crate) receipt: AgentdIntuitionDecisionReceiptV2,
    pub(crate) original: Option<Arc<AgentdOriginalDecisionHandoffV1>>,
}
