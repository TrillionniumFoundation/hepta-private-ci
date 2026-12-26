//! Digest-only canonical material captured by the original Prompt writer.
//! These historical compiler inputs are not renewed authority or an external
//! signature. Their provenance is the private Prepared constructor and the
//! original atomic Prompt checkpoint; source intent stays in RunStart's domain.

use codex_hepta_intelligence::AdvisoryDecisionReceiptV1;
use codex_hepta_intelligence::AdvisoryDecisionV1;
use codex_hepta_intelligence::CanonicalIntelligenceSnapshotV1;
use codex_hepta_intelligence::CanonicalSnapshotRequestV1;
use codex_hepta_intelligence::IntelligenceHostEnvelopeV1;
use codex_hepta_intelligence::OwnerBindingV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Generation;
use codex_hepta_types::ProbabilityQ32;

use super::*;

const OWNERS: [&str; 7] = [
    "objective.compiler",
    "utility.ndu",
    "neuron.runtime",
    "prompt.optimizer",
    "intuition.policy",
    "context.compiler",
    "learning.eval",
];

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct StoredCanonicalBinding {
    source_intent_digest: [u8; 32],
    snapshot: StoredSnapshot,
    envelope: StoredEnvelope,
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct StoredSnapshot {
    objective_digest: [u8; 32],
    authority_epoch: u64,
    body_generation: u64,
    configuration_digest: [u8; 32],
    revocation_frontier_digest: [u8; 32],
    owners: Vec<StoredOwner>,
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct StoredOwner {
    owner_id: String,
    generation: u64,
    implementation_digest: [u8; 32],
    key_digest: [u8; 32],
    key_epoch: u64,
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct StoredEnvelope {
    run_id: String,
    snapshot_digest: [u8; 32],
    objective_digest: [u8; 32],
    candidate_set_digest: [u8; 32],
    utility_receipt_digest: [u8; 32],
    neural_receipt_digest: [u8; 32],
    prompt_receipt_digest: [u8; 32],
    intuition_receipt_digest: [u8; 32],
    selected_candidate: String,
    selected_propensity_raw: u64,
    decision_digest: [u8; 32],
    context_receipt_digest: [u8; 32],
    context_binding_digest: [u8; 32],
    evaluation_receipt_digest: [u8; 32],
    trace_digest: [u8; 32],
    envelope_digest: [u8; 32],
}

impl StoredCanonicalBinding {
    pub(super) fn from_prepared(
        record: &RunStartRecordV1,
        prepared: &PreparedAgentdIntelligenceRunV1,
    ) -> Result<Self, AgentdPromptRuntimeError> {
        let (snapshot, envelope) = prepared
            .original_recovery_material()
            .ok_or(AgentdPromptRuntimeError::SourceValidationFailed)?;
        Self::capture(record, snapshot, envelope)
    }

    pub(super) fn capture(
        record: &RunStartRecordV1,
        snapshot: &CanonicalIntelligenceSnapshotV1,
        envelope: &IntelligenceHostEnvelopeV1,
    ) -> Result<Self, AgentdPromptRuntimeError> {
        // The real Agentd Objective port returns its compiled semantic digest.
        // The generic canonical contract permits a different port receipt, so
        // this equality is deliberately confined to this actual owner route.
        envelope
            .verify_historical_identity(snapshot, record.snapshot.objective_digest)
            .map_err(|_| AgentdPromptRuntimeError::SourceValidationFailed)?;
        let AdvisoryDecisionV1::Selected {
            candidate_id,
            propensity,
        } = &envelope.decision.decision
        else {
            return Err(AgentdPromptRuntimeError::SourceValidationFailed);
        };
        let owners = OWNERS
            .iter()
            .map(|owner| {
                let value = snapshot
                    .binding(owner)
                    .map_err(|_| AgentdPromptRuntimeError::SourceValidationFailed)?;
                Ok(StoredOwner {
                    owner_id: value.owner_id.to_string(),
                    generation: value.generation.get(),
                    implementation_digest: *value.implementation_digest.as_array(),
                    key_digest: *value.key_digest.as_array(),
                    key_epoch: value.key_epoch,
                })
            })
            .collect::<Result<Vec<_>, AgentdPromptRuntimeError>>()?;
        let value = Self {
            source_intent_digest: *record.admission.intent_digest.as_array(),
            snapshot: StoredSnapshot {
                objective_digest: *snapshot.objective_digest().as_array(),
                authority_epoch: snapshot.authority_epoch(),
                body_generation: snapshot.body_generation().get(),
                configuration_digest: *snapshot.configuration_digest().as_array(),
                revocation_frontier_digest: *snapshot.revocation_frontier_digest().as_array(),
                owners,
            },
            envelope: StoredEnvelope {
                run_id: envelope.run_id.to_string(),
                snapshot_digest: *envelope.snapshot_digest.as_array(),
                objective_digest: *envelope.objective_digest.as_array(),
                candidate_set_digest: *envelope.candidate_set_digest.as_array(),
                utility_receipt_digest: *envelope.utility_receipt_digest.as_array(),
                neural_receipt_digest: *envelope.neural_receipt_digest.as_array(),
                prompt_receipt_digest: *envelope.prompt_receipt_digest.as_array(),
                intuition_receipt_digest: *envelope.decision.intuition_receipt_digest.as_array(),
                selected_candidate: candidate_id.to_string(),
                selected_propensity_raw: propensity.raw(),
                decision_digest: *envelope.decision.decision_digest.as_array(),
                context_receipt_digest: *envelope.context_receipt_digest.as_array(),
                context_binding_digest: *envelope.context_binding_digest.as_array(),
                evaluation_receipt_digest: *envelope.evaluation_receipt_digest.as_array(),
                trace_digest: *envelope.trace_digest.as_array(),
                envelope_digest: *envelope.envelope_digest.as_array(),
            },
        };
        value.require_publication(record)?;
        Ok(value)
    }

    pub(super) fn selected_decision(
        &self,
    ) -> Result<(StableId, ProbabilityQ32), AgentdPromptRuntimeError> {
        let snapshot = self.snapshot.restore()?;
        let envelope = self.envelope.restore()?;
        envelope
            .verify_historical_identity(&snapshot, snapshot.objective_digest())
            .map_err(|_| AgentdPromptRuntimeError::SourceValidationFailed)?;
        let AdvisoryDecisionV1::Selected {
            candidate_id,
            propensity,
        } = envelope.decision.decision
        else {
            return Err(AgentdPromptRuntimeError::SourceValidationFailed);
        };
        Ok((candidate_id, propensity))
    }

    pub(super) fn require_publication(
        &self,
        record: &RunStartRecordV1,
    ) -> Result<(), AgentdPromptRuntimeError> {
        if self.source_intent_digest == [0; 32]
            || self.source_intent_digest != *record.admission.intent_digest.as_array()
            || self.envelope.run_id != record.snapshot.run_id.as_str()
            || self.snapshot.objective_digest != *record.snapshot.objective_digest.as_array()
            || self.snapshot.authority_epoch != record.snapshot.authority_epoch
            || self.snapshot.body_generation != record.snapshot.generation
        {
            return Err(AgentdPromptRuntimeError::SourceValidationFailed);
        }
        Ok(())
    }

    pub(super) fn require_snapshot(
        &self,
        run: &RunSnapshot,
        context: &str,
        compilation: &str,
    ) -> Result<(), AgentdPromptRuntimeError> {
        let snapshot = self.snapshot.restore()?;
        let envelope = self.envelope.restore()?;
        envelope
            .verify_historical_identity(&snapshot, snapshot.objective_digest())
            .map_err(|_| AgentdPromptRuntimeError::SourceValidationFailed)?;
        let mut body = b"hepta.agentd.intelligence-body.v1\0".to_vec();
        body.extend_from_slice(snapshot.digest().as_array());
        body.extend_from_slice(&snapshot.body_generation().get().to_be_bytes());
        if self.source_intent_digest == [0; 32]
            || run.run_id != envelope.run_id.as_str()
            || run.objective_digest != envelope.objective_digest.to_string()
            || run.request_digest != envelope.trace_digest.to_string()
            || run.body_digest != Digest32::of_bytes(&body).to_string()
            || run.artifact_set_digest != snapshot.digest().to_string()
            || run.authority_epoch != snapshot.authority_epoch()
            || run.generation != snapshot.body_generation().get()
            || context != envelope.context_receipt_digest.to_string()
            || compilation != envelope.envelope_digest.to_string()
        {
            return Err(AgentdPromptRuntimeError::SourceValidationFailed);
        }
        Ok(())
    }
}

impl StoredSnapshot {
    fn restore(&self) -> Result<CanonicalIntelligenceSnapshotV1, AgentdPromptRuntimeError> {
        if self.owners.len() != OWNERS.len() {
            return Err(AgentdPromptRuntimeError::CorruptState);
        }
        let owner_bindings = self
            .owners
            .iter()
            .map(|owner| {
                Ok(OwnerBindingV1 {
                    owner_id: parse_id(owner.owner_id.clone())?,
                    generation: Generation::new(owner.generation)
                        .map_err(|_| AgentdPromptRuntimeError::CorruptState)?,
                    implementation_digest: Digest32::from_array(owner.implementation_digest),
                    key_digest: Digest32::from_array(owner.key_digest),
                    key_epoch: owner.key_epoch,
                })
            })
            .collect::<Result<Vec<_>, AgentdPromptRuntimeError>>()?;
        CanonicalIntelligenceSnapshotV1::admit(CanonicalSnapshotRequestV1 {
            objective_digest: Digest32::from_array(self.objective_digest),
            authority_epoch: self.authority_epoch,
            body_generation: Generation::new(self.body_generation)
                .map_err(|_| AgentdPromptRuntimeError::CorruptState)?,
            configuration_digest: Digest32::from_array(self.configuration_digest),
            revocation_frontier_digest: Digest32::from_array(self.revocation_frontier_digest),
            owner_bindings,
        })
        .map_err(|_| AgentdPromptRuntimeError::CorruptState)
    }
}

impl StoredEnvelope {
    fn restore(&self) -> Result<IntelligenceHostEnvelopeV1, AgentdPromptRuntimeError> {
        let run_id = parse_id(self.run_id.clone())?;
        let candidate_set_digest = Digest32::from_array(self.candidate_set_digest);
        let decision = AdvisoryDecisionReceiptV1 {
            run_id: run_id.clone(),
            candidate_set_digest,
            intuition_receipt_digest: Digest32::from_array(self.intuition_receipt_digest),
            decision: AdvisoryDecisionV1::Selected {
                candidate_id: parse_id(self.selected_candidate.clone())?,
                propensity: ProbabilityQ32::from_raw(self.selected_propensity_raw)
                    .map_err(|_| AgentdPromptRuntimeError::CorruptState)?,
            },
            decision_digest: Digest32::from_array(self.decision_digest),
            authority: AuthorityPosture::DENY_ALL,
        };
        Ok(IntelligenceHostEnvelopeV1 {
            run_id,
            snapshot_digest: Digest32::from_array(self.snapshot_digest),
            objective_digest: Digest32::from_array(self.objective_digest),
            candidate_set_digest,
            utility_receipt_digest: Digest32::from_array(self.utility_receipt_digest),
            neural_receipt_digest: Digest32::from_array(self.neural_receipt_digest),
            prompt_receipt_digest: Digest32::from_array(self.prompt_receipt_digest),
            decision,
            context_receipt_digest: Digest32::from_array(self.context_receipt_digest),
            context_binding_digest: Digest32::from_array(self.context_binding_digest),
            evaluation_receipt_digest: Digest32::from_array(self.evaluation_receipt_digest),
            trace_digest: Digest32::from_array(self.trace_digest),
            envelope_digest: Digest32::from_array(self.envelope_digest),
            authority: AuthorityPosture::DENY_ALL,
        })
    }
}
