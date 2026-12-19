//! Original pure-stage numerics retained for the admitted Agentd result.
//!
//! These values are observations, not producer authentication, current-use
//! permission, durable checkpoint publication, or evidence of model execution.
//! The old prepared envelope and all admission/effect gates remain in force.

use codex_hepta_intelligence::CanonicalIntelligenceError;
use codex_hepta_intelligence::IntelligenceHostEnvelopeV1;
use codex_hepta_ndu::NduEvaluationReceiptV2;
use codex_hepta_neuron::SparseCheckpoint;
use codex_hepta_neuron::SparseSignalReceipt;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::AgentdIntelligenceAdmittedOutcomeV1;

/// Immutable results of the actual utility and pure sparse stages. There is no
/// public constructor and no serialization or conversion to a dispatch grant.
#[derive(Debug, Eq, PartialEq)]
pub struct AgentdPreparedNumericFactsV1 {
    run_id: StableId,
    snapshot_digest: Digest32,
    envelope_digest: Digest32,
    utility: NduEvaluationReceiptV2,
    checkpoint: SparseCheckpoint,
    signal: SparseSignalReceipt,
}

impl AgentdPreparedNumericFactsV1 {
    pub(super) fn from_stages(
        envelope: &IntelligenceHostEnvelopeV1,
        utility: Option<NduEvaluationReceiptV2>,
        neural: Option<(SparseCheckpoint, SparseSignalReceipt)>,
    ) -> Result<Self, CanonicalIntelligenceError> {
        let utility = utility.ok_or(CanonicalIntelligenceError::StageMismatch)?;
        let (checkpoint, signal) = neural.ok_or(CanonicalIntelligenceError::StageMismatch)?;
        if utility.base.objective_digest != envelope.objective_digest
            || utility.evaluation_digest_v2 != envelope.utility_receipt_digest
            || checkpoint.digest() != signal.checkpoint_after
            || signal.checkpoint_after != envelope.neural_receipt_digest
        {
            return Err(CanonicalIntelligenceError::PredecessorMismatch);
        }
        if signal.authority.grants_any() || envelope.authority.grants_any() {
            return Err(CanonicalIntelligenceError::AuthorityWidening);
        }
        Ok(Self {
            run_id: envelope.run_id.clone(),
            snapshot_digest: envelope.snapshot_digest,
            envelope_digest: envelope.envelope_digest,
            utility,
            checkpoint,
            signal,
        })
    }

    #[must_use]
    pub fn run_id(&self) -> &StableId {
        &self.run_id
    }

    #[must_use]
    pub fn snapshot_digest(&self) -> Digest32 {
        self.snapshot_digest
    }

    #[must_use]
    pub fn envelope_digest(&self) -> Digest32 {
        self.envelope_digest
    }

    #[must_use]
    pub fn utility_receipt(&self) -> &NduEvaluationReceiptV2 {
        &self.utility
    }

    #[must_use]
    pub fn neural_checkpoint(&self) -> &SparseCheckpoint {
        &self.checkpoint
    }

    #[must_use]
    pub fn neural_receipt(&self) -> &SparseSignalReceipt {
        &self.signal
    }
}

impl AgentdIntelligenceAdmittedOutcomeV1 {
    /// Borrow the original preparation results after the existing admission
    /// path. This historical view neither revalidates currentness nor changes
    /// the existing public envelope/receipt into an authentication oracle.
    #[must_use]
    pub fn prepared_numerics(&self) -> Option<&AgentdPreparedNumericFactsV1> {
        match self {
            Self::Ready { prepared, .. } => Some(prepared.numeric_facts.as_ref()),
            Self::Abstained | Self::SlowPath => None,
        }
    }
}
