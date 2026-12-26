//! Durable original append intent, separate from a current permission or ACK.
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_learning_ledger::AppendReceipt;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::outcome_signing_payload_v2;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;

use super::super::AgentdPromptRuntimeError as Error;
use super::super::parse_id;
use super::decision::StoredDecision;
use super::outcome::StoredAppend;
use super::outcome::StoredOutcome;
use super::signed::StoredEvidence;
use crate::CanonicalProviderOutputCaptureBindingV1;
use crate::CanonicalProviderOutputFactsV1;
use crate::NativeTerminalDecisionV1;
use crate::SignedCanonicalProviderOutputOutcomeV1;
use crate::canonical_provider_output_capture_payload_v1;
use crate::canonical_provider_output_outcome_relation_payload_v1;

const MAX_CAPTURE_BYTES: usize = 64 * 1024;

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct StoredCanonicalLearningIntent {
    run_id: String,
    host_attempt_id: String,
    agent_id: String,
    spawn_generation: u64,
    run_revision: u64,
    observed_unix_ms: u64,
    deadline_unix_ms: u64,
    verified_unix_ms: u64,
    source_owner: String,
    source_policy_id: [u8; 32],
    source_policy_revision: u64,
    source_support_digest: [u8; 32],
    consumer: String,
    consumer_workspace_digest: [u8; 32],
    parameter_scope: String,
    artifact_consumer: String,
    capture_payload: Vec<u8>,
    ledger_binding_digest: [u8; 32],
    predecessor: [u8; 32],
    decision: StoredDecision,
    outcome: StoredOutcome,
    outcome_evidence: StoredEvidence,
    relation_evidence: StoredEvidence,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    append: Option<StoredAppend>,
}

impl StoredCanonicalLearningIntent {
    /// Only the runtime calls this after both original Observer signatures have
    /// passed under the configured writer. Serialization grants no authority.
    pub(crate) fn from_verified(
        binding: &CanonicalProviderOutputCaptureBindingV1,
        decision: &NativeTerminalDecisionV1,
        predecessor: Digest32,
        ledger_binding_digest: Digest32,
        signed: &SignedCanonicalProviderOutputOutcomeV1,
        verified_unix_ms: u64,
    ) -> Result<Self, Error> {
        let f = &binding.output;
        let value = Self {
            run_id: f.snapshot.run_id.clone(),
            host_attempt_id: f.dispatch.attempt_id.clone(),
            agent_id: f.agent_id.to_string(),
            spawn_generation: f.spawn_generation,
            run_revision: f.run_revision,
            observed_unix_ms: f.observed_unix_ms,
            deadline_unix_ms: f.deadline_unix_ms,
            verified_unix_ms,
            source_owner: binding.source_owner.to_string(),
            source_policy_id: binding.source_policy_id.into_array(),
            source_policy_revision: binding.source_policy_revision,
            source_support_digest: binding.source_support_digest.into_array(),
            consumer: binding.consumer.to_string(),
            consumer_workspace_digest: binding.consumer_workspace_digest.into_array(),
            parameter_scope: binding.parameter_scope.clone(),
            artifact_consumer: binding.artifact_consumer.to_string(),
            capture_payload: canonical_provider_output_capture_payload_v1(binding)
                .map_err(|_| Error::CorruptState)?,
            ledger_binding_digest: ledger_binding_digest.into_array(),
            predecessor: predecessor.into_array(),
            decision: decision.into(),
            outcome: (&signed.outcome).into(),
            outcome_evidence: (&signed.outcome_evidence).into(),
            relation_evidence: (&signed.relation_evidence).into(),
            append: None,
        };
        value.validate()?;
        Ok(value)
    }

    pub(crate) fn validate(&self) -> Result<(), Error> {
        parse_id(self.run_id.clone())?;
        for value in [
            &self.agent_id,
            &self.source_owner,
            &self.consumer,
            &self.artifact_consumer,
        ] {
            AgentId::parse(value.clone()).map_err(|_| Error::CorruptState)?;
        }
        if self.host_attempt_id.trim().is_empty()
            || self.host_attempt_id.len() > 256
            || self.host_attempt_id.as_bytes().contains(&0)
            || self.parameter_scope.trim().is_empty()
            || self.parameter_scope.len() > 128
            || self.parameter_scope.as_bytes().contains(&0)
            || self.spawn_generation == 0
            || self.run_revision == 0
            || self.source_policy_revision == 0
            || self.observed_unix_ms == 0
            || self.verified_unix_ms < self.observed_unix_ms
            || self.verified_unix_ms >= self.deadline_unix_ms
            || self.capture_payload.is_empty()
            || self.capture_payload.len() > MAX_CAPTURE_BYTES
            || !self
                .capture_payload
                .starts_with(b"hepta.agentd.canonical-provider-output-capture.v1\0")
            || [
                self.source_policy_id,
                self.source_support_digest,
                self.consumer_workspace_digest,
                self.ledger_binding_digest,
            ]
            .contains(&[0; 32])
            || self.consumer != self.agent_id
            || self.artifact_consumer != self.consumer
        {
            return Err(Error::CorruptState);
        }
        let original = self.original_decision()?;
        let signed = self.signed_outcome()?;
        let outcome_payload = outcome_signing_payload_v2(&signed.outcome);
        let mut relation = b"hepta.agentd.canonical-provider-output-outcome-relation.v1\0".to_vec();
        relation.extend_from_slice(Digest32::of_bytes(&self.capture_payload).as_array());
        relation.extend_from_slice(Digest32::of_bytes(&outcome_payload).as_array());
        if original.decision.episode_id.as_str() != self.run_id
            || signed.outcome.episode_id.as_str() != self.run_id
            || signed.outcome.support_digest != Digest32::of_bytes(&self.capture_payload)
            || signed.outcome_evidence.role != LearningEvidenceRoleV1::Observer
            || signed.relation_evidence.role != LearningEvidenceRoleV1::Observer
            || signed.outcome_evidence.principal_id != signed.outcome.observer.principal_id
            || signed.outcome_evidence.principal_id != signed.relation_evidence.principal_id
            || signed.outcome_evidence.payload_digest != Digest32::of_bytes(&outcome_payload)
            || signed.relation_evidence.payload_digest != Digest32::of_bytes(&relation)
            || signed.outcome_evidence.trust_digest != signed.relation_evidence.trust_digest
            || signed.outcome_evidence.scope_digest != signed.relation_evidence.scope_digest
            || signed.outcome_evidence.objective_digest != signed.relation_evidence.objective_digest
            || signed.outcome_evidence.authority_epoch != signed.relation_evidence.authority_epoch
        {
            return Err(Error::CorruptState);
        }
        for evidence in [&signed.outcome_evidence, &signed.relation_evidence] {
            if self.verified_unix_ms < evidence.issued_at
                || self.verified_unix_ms > evidence.expires_at
            {
                return Err(Error::CorruptState);
            }
        }
        signed
            .outcome
            .observer
            .validate(self.verified_unix_ms)
            .map_err(|_| Error::CorruptState)?;
        self.append
            .as_ref()
            .map(StoredAppend::restore)
            .transpose()?;
        Ok(())
    }

    pub(crate) fn bind_output(
        &self,
        output: CanonicalProviderOutputFactsV1,
    ) -> Result<CanonicalProviderOutputCaptureBindingV1, Error> {
        self.validate()?;
        let decision = self.original_decision()?.decision;
        if output.snapshot.run_id != self.run_id
            || output.dispatch.attempt_id != self.host_attempt_id
            || output.agent_id.as_str() != self.agent_id
            || output.spawn_generation != self.spawn_generation
            || output.run_revision != self.run_revision
            || output.observed_unix_ms != self.observed_unix_ms
            || output.deadline_unix_ms != self.deadline_unix_ms
        {
            return Err(Error::CorruptState);
        }
        let binding = CanonicalProviderOutputCaptureBindingV1 {
            decision_event_digest: output.original_policy.append.event_digest,
            output,
            decision_record_id: decision.record_id,
            decision_support_digest: decision.support_digest,
            decision_snapshot_digest: decision.run_snapshot_digest,
            source_owner: AgentId::parse(self.source_owner.clone())
                .map_err(|_| Error::CorruptState)?,
            source_policy_id: Digest32::from_array(self.source_policy_id),
            source_policy_revision: self.source_policy_revision,
            source_support_digest: Digest32::from_array(self.source_support_digest),
            consumer: AgentId::parse(self.consumer.clone()).map_err(|_| Error::CorruptState)?,
            consumer_workspace_digest: Digest32::from_array(self.consumer_workspace_digest),
            parameter_scope: self.parameter_scope.clone(),
            artifact_consumer: AgentId::parse(self.artifact_consumer.clone())
                .map_err(|_| Error::CorruptState)?,
        };
        if canonical_provider_output_capture_payload_v1(&binding)
            .map_err(|_| Error::CorruptState)?
            != self.capture_payload
        {
            return Err(Error::CorruptState);
        }
        canonical_provider_output_outcome_relation_payload_v1(
            &binding,
            &self.signed_outcome()?.outcome,
        )
        .map_err(|_| Error::CorruptState)?;
        Ok(binding)
    }

    pub(crate) fn original_decision(&self) -> Result<NativeTerminalDecisionV1, Error> {
        self.decision.restore()
    }
    pub(crate) fn signed_outcome(&self) -> Result<SignedCanonicalProviderOutputOutcomeV1, Error> {
        Ok(SignedCanonicalProviderOutputOutcomeV1 {
            outcome: self.outcome.restore()?,
            outcome_evidence: self.outcome_evidence.restore()?,
            relation_evidence: self.relation_evidence.restore()?,
        })
    }
    pub(crate) fn policy_id(&self) -> Result<Sha256Digest, Error> {
        Sha256Digest::parse(Digest32::from_array(self.source_policy_id).to_string())
            .map_err(|_| Error::CorruptState)
    }
    pub(crate) fn run_id(&self) -> &str {
        &self.run_id
    }
    pub(crate) fn attempt_id(&self) -> &str {
        &self.host_attempt_id
    }
    pub(crate) fn agent_id(&self) -> Result<AgentId, Error> {
        AgentId::parse(self.agent_id.clone()).map_err(|_| Error::CorruptState)
    }
    pub(crate) fn spawn_generation(&self) -> u64 {
        self.spawn_generation
    }
    pub(crate) fn run_revision(&self) -> u64 {
        self.run_revision
    }
    pub(crate) fn observed_unix_ms(&self) -> u64 {
        self.observed_unix_ms
    }
    pub(crate) fn deadline_unix_ms(&self) -> u64 {
        self.deadline_unix_ms
    }
    pub(crate) fn verified_unix_ms(&self) -> u64 {
        self.verified_unix_ms
    }
    pub(crate) fn ledger_binding_digest(&self) -> Digest32 {
        Digest32::from_array(self.ledger_binding_digest)
    }
    pub(crate) fn predecessor(&self) -> Digest32 {
        Digest32::from_array(self.predecessor)
    }
    pub(crate) fn acknowledgement(&self) -> Result<Option<AppendReceipt>, Error> {
        self.append.as_ref().map(StoredAppend::restore).transpose()
    }
    pub(crate) fn same_persisted_intent(&self, other: &Self) -> bool {
        let mut left = self.clone();
        let mut right = other.clone();
        left.append = None;
        right.append = None;
        left == right
    }
    pub(super) fn same_intent(&self, other: &Self) -> bool {
        let mut left = self.clone();
        let mut right = other.clone();
        left.verified_unix_ms = 0;
        right.verified_unix_ms = 0;
        left.append = None;
        right.append = None;
        left == right
    }
    pub(super) fn with_acknowledgement(&self, append: &AppendReceipt) -> Result<Self, Error> {
        if let Some(original) = self.acknowledgement()?
            && (original.sequence != append.sequence
                || original.event_digest != append.event_digest
                || original.chain_digest != append.chain_digest)
        {
            return Err(Error::StageConflict);
        }
        let mut next = self.clone();
        if next.append.is_none() {
            next.append = Some(append.into());
        }
        next.validate()?;
        Ok(next)
    }
}
