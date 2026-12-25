//! Historical acknowledgement retained from the real canonical policy admission.
//! Public facts are not a current policy permission or a second Ledger writer.

use codex_hepta_learning_ledger::AppendDisposition;
use codex_hepta_learning_ledger::AppendReceipt;
use codex_hepta_types::LogicalSequence;

use super::*;
use crate::AgentdError;
use crate::intuition_policy_service::CanonicalIntuitionAdmissionV2;

/// Exact acknowledged policy append and its original admission relation.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CanonicalPolicyAppendBindingV1 {
    pub production_record_id: StableId,
    pub admission_binding_digest: Digest32,
    pub service_receipt_digest: Digest32,
    pub host_binding_digest: Digest32,
    pub authentication_digest: Digest32,
    pub append: AppendReceipt,
}

/// Only a private canonical admission can create this retained staging input.
#[derive(Clone)]
pub(crate) struct OriginalCanonicalPolicyAcknowledgement(StoredCanonicalPolicyAcknowledgement);

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct StoredCanonicalPolicyAcknowledgement {
    run_id: String,
    snapshot_digest: [u8; 32],
    context_digest: [u8; 32],
    envelope_digest: [u8; 32],
    context_attached_revision: u64,
    selected_candidate_id: String,
    selected_propensity_raw: u64,
    production_record_id: String,
    admission_binding_digest: [u8; 32],
    service_receipt_digest: [u8; 32],
    host_binding_digest: [u8; 32],
    authentication_digest: [u8; 32],
    append_disposition: u8,
    append_sequence: u64,
    append_event_digest: [u8; 32],
    append_chain_digest: [u8; 32],
}

impl OriginalCanonicalPolicyAcknowledgement {
    pub(crate) fn from_admission(
        admission: &CanonicalIntuitionAdmissionV2,
    ) -> Result<Option<Self>, AgentdError> {
        let Some(receipt) = admission.policy_receipt() else {
            if admission.binding_digest().is_some() {
                return Err(policy_error(
                    "policy-free admission has an authenticated binding",
                ));
            }
            return Ok(None);
        };
        let (prepared, attached) = admission
            .ready()
            .ok_or_else(|| policy_error("policy receipt has no selected canonical admission"))?;
        let (envelope, _) = prepared
            .original_context_binding()
            .ok_or_else(|| policy_error("original prepared envelope changed"))?;
        let codex_hepta_intelligence::AdvisoryDecisionV1::Selected {
            candidate_id,
            propensity,
        } = &envelope.decision.decision
        else {
            return Err(policy_error("canonical policy did not select a candidate"));
        };
        let append = receipt
            .learning
            .as_ref()
            .ok_or_else(|| policy_error("selected policy has no durable acknowledgement"))?;
        let record_id = receipt
            .production_record_id
            .as_ref()
            .ok_or_else(|| policy_error("selected policy has no original Decision ID"))?;
        let binding = admission
            .binding_digest()
            .ok_or_else(|| policy_error("original admitted policy binding absent"))?;
        let value = StoredCanonicalPolicyAcknowledgement {
            run_id: envelope.run_id.to_string(),
            snapshot_digest: *envelope.snapshot_digest.as_array(),
            context_digest: *envelope.context_receipt_digest.as_array(),
            envelope_digest: *envelope.envelope_digest.as_array(),
            context_attached_revision: attached.revision,
            selected_candidate_id: candidate_id.to_string(),
            selected_propensity_raw: propensity.raw(),
            production_record_id: record_id.to_string(),
            admission_binding_digest: *binding.as_array(),
            service_receipt_digest: *receipt.service_receipt_digest.as_array(),
            host_binding_digest: *receipt.host_binding_digest.as_array(),
            authentication_digest: *receipt.decision.authentication_digest.as_array(),
            append_disposition: match append.disposition {
                AppendDisposition::Appended => 0,
                AppendDisposition::IdempotentReplay => 1,
            },
            append_sequence: append.sequence.get(),
            append_event_digest: *append.event_digest.as_array(),
            append_chain_digest: *append.chain_digest.as_array(),
        };
        value
            .facts()
            .map_err(|error| policy_error(&error.to_string()))?;
        Ok(Some(Self(value)))
    }

    pub(super) fn stored(&self) -> StoredCanonicalPolicyAcknowledgement {
        self.0.clone()
    }
}

impl StoredCanonicalPolicyAcknowledgement {
    pub(super) fn facts(&self) -> Result<CanonicalPolicyAppendBindingV1, AgentdPromptRuntimeError> {
        if self.context_attached_revision == 0
            || self.selected_propensity_raw == 0
            || [
                self.snapshot_digest,
                self.context_digest,
                self.envelope_digest,
                self.admission_binding_digest,
                self.service_receipt_digest,
                self.host_binding_digest,
                self.authentication_digest,
                self.append_event_digest,
                self.append_chain_digest,
            ]
            .contains(&[0; 32])
        {
            return Err(AgentdPromptRuntimeError::CorruptState);
        }
        parse_id(self.run_id.clone())?;
        parse_id(self.selected_candidate_id.clone())?;
        codex_hepta_types::ProbabilityQ32::from_raw(self.selected_propensity_raw)
            .map_err(|_| AgentdPromptRuntimeError::CorruptState)?;
        Ok(CanonicalPolicyAppendBindingV1 {
            production_record_id: parse_id(self.production_record_id.clone())?,
            admission_binding_digest: Digest32::from_array(self.admission_binding_digest),
            service_receipt_digest: Digest32::from_array(self.service_receipt_digest),
            host_binding_digest: Digest32::from_array(self.host_binding_digest),
            authentication_digest: Digest32::from_array(self.authentication_digest),
            append: AppendReceipt {
                disposition: match self.append_disposition {
                    0 => AppendDisposition::Appended,
                    1 => AppendDisposition::IdempotentReplay,
                    _ => return Err(AgentdPromptRuntimeError::CorruptState),
                },
                sequence: LogicalSequence::new(self.append_sequence)
                    .map_err(|_| AgentdPromptRuntimeError::CorruptState)?,
                event_digest: Digest32::from_array(self.append_event_digest),
                chain_digest: Digest32::from_array(self.append_chain_digest),
            },
        })
    }

    pub(super) fn require_checkpoint(
        &self,
        checkpoint: &CanonicalRunCheckpoint,
    ) -> Result<(), AgentdPromptRuntimeError> {
        self.facts()?;
        let original = checkpoint
            .canonical_binding
            .as_ref()
            .ok_or(AgentdPromptRuntimeError::SourceValidationFailed)?;
        let (selected, propensity) = original.selected_decision()?;
        if self.run_id != checkpoint.run.run_id
            || Digest32::from_array(self.snapshot_digest).to_string()
                != checkpoint.run.artifact_set_digest
            || Digest32::from_array(self.context_digest).to_string() != checkpoint.context_digest
            || Digest32::from_array(self.envelope_digest).to_string()
                != checkpoint.compilation_receipt_digest
            || self.context_attached_revision != checkpoint.context_attached_revision
            || self.selected_candidate_id != selected.as_str()
            || self.selected_propensity_raw != propensity.raw()
        {
            return Err(AgentdPromptRuntimeError::SourceValidationFailed);
        }
        Ok(())
    }
}

fn policy_error(detail: &str) -> AgentdError {
    AgentdError::Protocol(format!(
        "original canonical policy acknowledgement: {detail}"
    ))
}
