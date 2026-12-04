//! Explicit signed usefulness evidence for an observed native terminal.
//!
//! A physical terminal is not a usefulness label. Only the existing independent
//! Observer can attest an Outcome and its relation to this capture binding.
//! These process-local types grant no dispatch, selection, or training authority.

use std::sync::Arc;

use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_learning_ledger::AppendReceipt;
use codex_hepta_learning_ledger::AuthenticatedOutcomeV1;
use codex_hepta_learning_ledger::ProductionDecisionV2;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_learning_ledger::outcome_signing_payload_v2;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::SharedTerminalRuntimeErrorV1 as Error;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum NativeTerminalPhysicalStatusV1 {
    Completed,
    Failed,
    Interrupted,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum NativeTerminalBoundaryV1 {
    Succeeded,
    Failed,
    Interrupted,
    Cancelled,
    TimedOut,
    Quarantined,
    Indeterminate,
}

/// A claim derived by the driver from its exact durable native observation.
/// This public value is signing material, not an independently trusted receipt.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NativeTerminalObservationV1 {
    pub agent_id: AgentId,
    pub spawn_generation: u64,
    pub run_id: StableId,
    pub handoff_revision: u64,
    pub context_digest: Digest32,
    pub envelope_digest: Digest32,
    pub operation_id: StableId,
    pub native_payload_digest: Digest32,
    pub thread_id: StableId,
    pub turn_id: StableId,
    pub model: String,
    pub model_provider: String,
    pub codex_request_digest: Digest32,
    pub source_admission_digest: Digest32,
    pub correlation_digest: Digest32,
    pub output_digest: Digest32,
    pub output_tokens: Option<u64>,
    pub physical_status: NativeTerminalPhysicalStatusV1,
    pub boundary: NativeTerminalBoundaryV1,
}

impl NativeTerminalObservationV1 {
    pub fn validate(&self) -> Result<(), Error> {
        if self.spawn_generation == 0
            || self.handoff_revision == 0
            || [
                self.context_digest,
                self.envelope_digest,
                self.native_payload_digest,
                self.codex_request_digest,
                self.source_admission_digest,
                self.correlation_digest,
                self.output_digest,
            ]
            .iter()
            .copied()
            .any(Digest32::is_zero)
            || [
                self.agent_id.as_str(),
                self.run_id.as_str(),
                self.operation_id.as_str(),
                self.thread_id.as_str(),
                self.turn_id.as_str(),
                self.model.as_str(),
                self.model_provider.as_str(),
            ]
            .iter()
            .any(|value| {
                value.trim().is_empty() || value.len() > 256 || value.as_bytes().contains(&0)
            })
        {
            return Err(Error::Binding("native observation identity/bounds"));
        }
        Ok(())
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NativeTerminalDecisionV1 {
    pub predecessor: Digest32,
    pub decision: ProductionDecisionV2,
    pub evidence: SignedLearningEvidenceV1,
}

/// Current lifecycle identity read from Agentd's run owner. Its generation is
/// distinct from the process spawn generation carried by the native worker.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NativeTerminalRunBindingV1 {
    pub terminal_revision: u64,
    pub generation: u64,
    pub authority_epoch: u64,
    pub fence_digest: Digest32,
    pub deadline_ms: u64,
}

/// Source and Decision identities derived by the single live owner. The
/// original Decision support and this new Outcome support remain distinct.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NativeTerminalCaptureBindingV1 {
    pub observation: NativeTerminalObservationV1,
    pub run: NativeTerminalRunBindingV1,
    pub decision_record_id: StableId,
    pub decision_event_digest: Digest32,
    pub decision_support_digest: Digest32,
    pub decision_snapshot_digest: Digest32,
    pub source_owner: AgentId,
    pub source_policy_id: Digest32,
    pub source_policy_revision: u64,
    pub source_support_digest: Digest32,
    pub consumer: AgentId,
    pub consumer_workspace_digest: Digest32,
    pub parameter_scope: String,
    pub artifact_consumer: AgentId,
}

impl NativeTerminalCaptureBindingV1 {
    /// Required support for a newly signed native Outcome; never rewrites an
    /// already signed Outcome or an existing production Decision.
    pub fn outcome_support_digest(&self) -> Result<Digest32, Error> {
        Ok(Digest32::of_bytes(&native_terminal_capture_payload_v1(
            self,
        )?))
    }
}

/// Opaque preparation from one runtime. Source and signatures are revalidated
/// at Commit; cloning this handle never extends a permission or its lifetime.
#[derive(Clone)]
pub struct PreparedNativeTerminalCaptureV1 {
    pub(super) owner: Arc<()>,
    pub(super) ledger_binding_digest: Digest32,
    pub(super) binding: NativeTerminalCaptureBindingV1,
    pub(super) decision: NativeTerminalDecisionV1,
    pub(super) predecessor: Digest32,
    pub(super) policy_id: Sha256Digest,
    /// Process preflight deadline; legacy in-process preparation has none.
    pub(super) admission_deadline_ms: Option<u64>,
    /// Only a real process preflight supplies this owner-local incarnation pin.
    pub(super) admitted_run: Option<crate::lane_b_runtime::RunSnapshotPinV1>,
}

impl PreparedNativeTerminalCaptureV1 {
    /// Tighten a preparation's lifetime. This cannot extend an existing bound.
    pub(crate) fn limit_admission_deadline_ms(&mut self, deadline_ms: u64) {
        self.admission_deadline_ms = Some(
            self.admission_deadline_ms
                .map_or(deadline_ms, |existing| existing.min(deadline_ms)),
        );
    }

    /// Pin the exact durable ledger behind this preparation for read-only
    /// historical reconciliation. This digest conveys no append authority.
    pub fn ledger_binding_digest(&self) -> Digest32 {
        self.ledger_binding_digest
    }

    pub fn binding(&self) -> &NativeTerminalCaptureBindingV1 {
        &self.binding
    }

    pub fn expected_predecessor(&self) -> Digest32 {
        self.predecessor
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct SignedNativeTerminalOutcomeV1 {
    pub outcome: AuthenticatedOutcomeV1,
    pub outcome_evidence: SignedLearningEvidenceV1,
    pub relation_evidence: SignedLearningEvidenceV1,
}

/// Retain this exact intent before enqueueing Commit. A timeout or lost reply
/// is reconciled with HistoricalOutcome; it must never trigger a model rerun.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NativeTerminalAppendIntentV1 {
    pub predecessor: Digest32,
    pub outcome: AuthenticatedOutcomeV1,
    pub evidence: SignedLearningEvidenceV1,
}

/// Preserve the complete signed capture claim when its durable outcome is
/// unknown. Historical receipt recovery must use this exact append intent.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NativeTerminalCaptureAttemptV1 {
    pub binding: NativeTerminalCaptureBindingV1,
    pub intent: NativeTerminalAppendIntentV1,
    pub relation_evidence: SignedLearningEvidenceV1,
}

/// Keep the full signed relation with the exact durable acknowledgement.
/// It is an auditable capture result, not a FinalUse or training permission.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NativeTerminalCaptureAcknowledgementV1 {
    pub binding: NativeTerminalCaptureBindingV1,
    pub intent: NativeTerminalAppendIntentV1,
    pub relation_evidence: SignedLearningEvidenceV1,
    pub append: AppendReceipt,
}

pub fn native_terminal_capture_payload_v1(
    binding: &NativeTerminalCaptureBindingV1,
) -> Result<Vec<u8>, Error> {
    let value = &binding.observation;
    value.validate()?;
    let digests = [
        value.context_digest,
        value.envelope_digest,
        value.native_payload_digest,
        value.codex_request_digest,
        value.source_admission_digest,
        value.correlation_digest,
        value.output_digest,
        binding.run.fence_digest,
        binding.decision_event_digest,
        binding.decision_support_digest,
        binding.decision_snapshot_digest,
        binding.source_policy_id,
        binding.source_support_digest,
        binding.consumer_workspace_digest,
    ];
    if digests.iter().copied().any(Digest32::is_zero)
        || value.spawn_generation == 0
        || value.handoff_revision == 0
        || binding.run.terminal_revision <= value.handoff_revision
        || binding.run.generation == 0
        || binding.run.authority_epoch == 0
        || binding.run.deadline_ms == 0
        || binding.source_policy_revision == 0
        || binding.consumer != value.agent_id
        || binding.consumer != binding.artifact_consumer
    {
        return Err(Error::Binding("native terminal capture identity"));
    }
    let strings = [
        value.agent_id.as_str(),
        value.run_id.as_str(),
        value.operation_id.as_str(),
        value.thread_id.as_str(),
        value.turn_id.as_str(),
        &value.model,
        &value.model_provider,
        binding.decision_record_id.as_str(),
        binding.source_owner.as_str(),
        binding.consumer.as_str(),
        binding.artifact_consumer.as_str(),
        &binding.parameter_scope,
    ];
    if strings
        .iter()
        .any(|value| value.trim().is_empty() || value.len() > 256 || value.as_bytes().contains(&0))
        || binding.parameter_scope.len() > 128
    {
        return Err(Error::Binding("native terminal capture bounds"));
    }
    let mut bytes = b"hepta.agentd.native-terminal-capture.v1\0".to_vec();
    for value in strings {
        bytes.extend_from_slice(&(value.len() as u64).to_be_bytes());
        bytes.extend_from_slice(value.as_bytes());
    }
    for digest in digests {
        bytes.extend_from_slice(digest.as_array());
    }
    for value in [
        value.spawn_generation,
        value.handoff_revision,
        binding.run.terminal_revision,
        binding.run.generation,
        binding.run.authority_epoch,
        binding.run.deadline_ms,
        binding.source_policy_revision,
    ] {
        bytes.extend_from_slice(&value.to_be_bytes());
    }
    match value.output_tokens {
        Some(tokens) => {
            bytes.push(1);
            bytes.extend_from_slice(&tokens.to_be_bytes());
        }
        None => bytes.push(0),
    }
    bytes.push(match value.physical_status {
        NativeTerminalPhysicalStatusV1::Completed => 0,
        NativeTerminalPhysicalStatusV1::Failed => 1,
        NativeTerminalPhysicalStatusV1::Interrupted => 2,
    });
    bytes.push(match value.boundary {
        NativeTerminalBoundaryV1::Succeeded => 0,
        NativeTerminalBoundaryV1::Failed => 1,
        NativeTerminalBoundaryV1::Cancelled => 2,
        NativeTerminalBoundaryV1::TimedOut => 3,
        NativeTerminalBoundaryV1::Quarantined => 4,
        NativeTerminalBoundaryV1::Indeterminate => 5,
        NativeTerminalBoundaryV1::Interrupted => 6,
    });
    Ok(bytes)
}

/// The same existing Observer signs this relation and the complete Outcome.
/// A terminal, pending or censored usefulness state is chosen by that Observer.
pub fn native_terminal_outcome_relation_payload_v1(
    binding: &NativeTerminalCaptureBindingV1,
    outcome: &AuthenticatedOutcomeV1,
) -> Result<Vec<u8>, Error> {
    let capture = native_terminal_capture_payload_v1(binding)?;
    if outcome.episode_id != binding.observation.run_id
        || outcome.support_digest != Digest32::of_bytes(&capture)
    {
        return Err(Error::Binding("native Outcome episode/support"));
    }
    let mut bytes = b"hepta.agentd.native-terminal-outcome-relation.v1\0".to_vec();
    bytes.extend_from_slice(Digest32::of_bytes(&capture).as_array());
    bytes.extend_from_slice(Digest32::of_bytes(&outcome_signing_payload_v2(outcome)).as_array());
    Ok(bytes)
}
