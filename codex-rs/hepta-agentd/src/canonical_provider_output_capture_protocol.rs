//! Canonical provider output capture uses distinct signing domains from native workers.
//! Values returned here do not attest usefulness; the original Observer does.

use std::sync::Arc;

use codex_hepta_codex_adapter::PromptRuntimeTerminalOutcomeV1;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::ProviderInvocationIntent;
use codex_hepta_contracts::ProviderRequestKind;
use codex_hepta_contracts::ProviderTerminal;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_learning_ledger::AppendDisposition;
use codex_hepta_learning_ledger::AppendReceipt;
use codex_hepta_learning_ledger::AuthenticatedOutcomeV1;
use codex_hepta_learning_ledger::RunStartAppendDisposition;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_learning_ledger::outcome_signing_payload_v2;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::CanonicalProviderOutputFactsV1;
use crate::NativeTerminalDecisionV1;
use crate::SharedTerminalRuntimeErrorV1 as Error;
use crate::state::CurrentCanonicalProviderOutputV1;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CanonicalProviderOutputCaptureBindingV1 {
    pub output: CanonicalProviderOutputFactsV1,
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

impl CanonicalProviderOutputCaptureBindingV1 {
    pub fn outcome_support_digest(&self) -> Result<Digest32, Error> {
        Ok(Digest32::of_bytes(
            &canonical_provider_output_capture_payload_v1(self)?,
        ))
    }
}

/// Only the existing runtime mints this preparation after reading live owners.
/// It retains no extra writer and cannot be reconstructed from its public facts.
pub struct PreparedCanonicalProviderOutputCaptureV1 {
    pub(super) owner: Arc<()>,
    pub(super) observed: CurrentCanonicalProviderOutputV1,
    pub(super) ledger_binding_digest: Digest32,
    pub(super) binding: CanonicalProviderOutputCaptureBindingV1,
    pub(super) decision: NativeTerminalDecisionV1,
    pub(super) predecessor: Digest32,
    pub(super) policy_id: Sha256Digest,
}

impl PreparedCanonicalProviderOutputCaptureV1 {
    pub fn binding(&self) -> &CanonicalProviderOutputCaptureBindingV1 {
        &self.binding
    }

    pub fn expected_predecessor(&self) -> Digest32 {
        self.predecessor
    }

    pub fn ledger_binding_digest(&self) -> Digest32 {
        self.ledger_binding_digest
    }
}

/// Exact public append facts. Commit persists both original signatures through
/// the Prompt writer before its Ledger CAS; Persist exposes the same durable
/// boundary without appending. Reconcile reads the original intent and ACK,
/// while Resume separately rechecks current authority. Neither repeats Core.
pub type CanonicalProviderOutputAppendIntentV1 = crate::NativeTerminalAppendIntentV1;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CanonicalProviderOutputCaptureAttemptV1 {
    pub binding: CanonicalProviderOutputCaptureBindingV1,
    pub intent: CanonicalProviderOutputAppendIntentV1,
    pub relation_evidence: SignedLearningEvidenceV1,
}

/// An append acknowledgement is not a Dataset, next artifact or FinalUse permit.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CanonicalProviderOutputCaptureAcknowledgementV1 {
    pub binding: CanonicalProviderOutputCaptureBindingV1,
    pub intent: CanonicalProviderOutputAppendIntentV1,
    pub relation_evidence: SignedLearningEvidenceV1,
    pub append: AppendReceipt,
}

pub fn canonical_provider_output_capture_payload_v1(
    binding: &CanonicalProviderOutputCaptureBindingV1,
) -> Result<Vec<u8>, Error> {
    let facts = &binding.output;
    require_physical_join(facts)?;
    facts
        .dispatch
        .validate()
        .map_err(|_| Error::Binding("canonical output dispatch"))?;
    facts
        .terminal
        .validate()
        .map_err(|_| Error::Binding("canonical output terminal"))?;
    facts
        .provider_receipt
        .receipt
        .validate()
        .map_err(|_| Error::Binding("canonical provider receipt"))?;
    let output = facts
        .terminal
        .completed_output
        .ok_or(Error::Binding("canonical physical completed output absent"))?;
    let selected = &facts.provider_receipt.receipt;
    let source_digests = [
        binding.decision_event_digest,
        binding.decision_support_digest,
        binding.decision_snapshot_digest,
        binding.source_policy_id,
        binding.source_support_digest,
        binding.consumer_workspace_digest,
        facts.context_digest,
        facts.compilation_receipt_digest,
        facts.publication.record_digest,
        facts.publication.chain_digest,
        facts.original_policy.admission_binding_digest,
        facts.original_policy.service_receipt_digest,
        facts.original_policy.host_binding_digest,
        facts.original_policy.authentication_digest,
        facts.original_policy.append.event_digest,
        facts.original_policy.append.chain_digest,
    ];
    if source_digests.iter().copied().any(Digest32::is_zero)
        || binding.decision_record_id != facts.original_policy.production_record_id
        || binding.decision_event_digest != facts.original_policy.append.event_digest
        || binding.decision_snapshot_digest.to_string() != facts.snapshot.artifact_set_digest
        || facts.spawn_generation == 0
        || facts.snapshot.authority_epoch == 0
        || facts.snapshot.generation == 0
        || facts.publication.sequence == 0
        || facts.publication.disposition != RunStartAppendDisposition::Appended
        || facts.context_attached_revision == 0
        || facts.run_revision <= facts.context_attached_revision
        || facts.observed_unix_ms < facts.terminal.observed_unix_ms
        || facts.observed_unix_ms >= facts.deadline_unix_ms
        || facts.deadline_unix_ms > facts.snapshot.deadline_ms
        || facts.selected_propensity.raw() == 0
        || facts.provider_receipt.seq <= 0
        || binding.source_policy_revision == 0
        || binding.consumer != facts.agent_id
        || binding.consumer != binding.artifact_consumer
        || binding.parameter_scope.len() > 128
    {
        return Err(Error::Binding("canonical output identity/clock"));
    }
    let mut bytes = b"hepta.agentd.canonical-provider-output-capture.v1\0".to_vec();
    for text in [
        facts.agent_id.as_str(),
        facts.snapshot.run_id.as_str(),
        facts.snapshot.request_digest.as_str(),
        facts.snapshot.objective_digest.as_str(),
        facts.snapshot.body_digest.as_str(),
        facts.snapshot.artifact_set_digest.as_str(),
        facts.snapshot.fence_digest.as_str(),
        facts.selected_candidate_id.as_str(),
        facts.dispatch.compilation_id.as_str(),
        facts.dispatch.thread_id.as_str(),
        facts.dispatch.turn_id.as_str(),
        facts.dispatch.attempt_id.as_str(),
        facts.dispatch.request_binding_id.as_str(),
        selected.intent.binding.provider_id.as_str(),
        selected.intent.binding.model.as_str(),
        binding.decision_record_id.as_str(),
        binding.source_owner.as_str(),
        facts.original_policy.production_record_id.as_str(),
        binding.consumer.as_str(),
        binding.parameter_scope.as_str(),
        binding.artifact_consumer.as_str(),
    ] {
        push_string(&mut bytes, text)?;
    }
    for value in [
        facts.spawn_generation,
        facts.snapshot.authority_epoch,
        facts.snapshot.generation,
        facts.snapshot.deadline_ms,
        facts.publication.sequence,
        facts.context_attached_revision,
        facts.run_revision,
        facts.selected_propensity.raw(),
        facts.dispatch.dispatched_unix_ms,
        facts.terminal.observed_unix_ms,
        facts.observed_unix_ms,
        facts.deadline_unix_ms,
        u64::try_from(facts.provider_receipt.seq)
            .map_err(|_| Error::Binding("provider sequence"))?,
        binding.source_policy_revision,
        facts.original_policy.append.sequence.get(),
    ] {
        bytes.extend_from_slice(&value.to_be_bytes());
    }
    for digest in source_digests.into_iter().chain([
        facts.dispatch.context_attachment_digest,
        facts.dispatch.context_payload_digest,
        facts.dispatch.source_binding_digest,
        facts.dispatch.provider_request_digest,
        output.response_id_digest,
        output.response_items_digest,
        output.token_usage_digest,
    ]) {
        bytes.extend_from_slice(digest.as_array());
    }
    bytes.push(match facts.original_policy.append.disposition {
        AppendDisposition::Appended => 0,
        AppendDisposition::IdempotentReplay => 1,
    });
    bytes.push(match facts.terminal.end_turn {
        None => 0,
        Some(false) => 1,
        Some(true) => 2,
    });
    // Exact original contract serialization binds every intent/terminal field.
    let receipt =
        serde_json::to_vec(selected).map_err(|_| Error::Binding("provider receipt bytes"))?;
    bytes.extend_from_slice(Digest32::of_bytes(&receipt).as_array());
    Ok(bytes)
}

pub fn canonical_provider_output_outcome_relation_payload_v1(
    binding: &CanonicalProviderOutputCaptureBindingV1,
    outcome: &AuthenticatedOutcomeV1,
) -> Result<Vec<u8>, Error> {
    let capture = canonical_provider_output_capture_payload_v1(binding)?;
    if outcome.episode_id.as_str() != binding.output.snapshot.run_id
        || outcome.support_digest != Digest32::of_bytes(&capture)
    {
        return Err(Error::Binding("canonical Outcome episode/support"));
    }
    let mut bytes = b"hepta.agentd.canonical-provider-output-outcome-relation.v1\0".to_vec();
    bytes.extend_from_slice(Digest32::of_bytes(&capture).as_array());
    bytes.extend_from_slice(Digest32::of_bytes(&outcome_signing_payload_v2(outcome)).as_array());
    Ok(bytes)
}

fn push_string(bytes: &mut Vec<u8>, text: &str) -> Result<(), Error> {
    if text.trim().is_empty() || text.len() > 256 || text.as_bytes().contains(&0) {
        return Err(Error::Binding("canonical capture string bound"));
    }
    bytes.extend_from_slice(&(text.len() as u64).to_be_bytes());
    bytes.extend_from_slice(text.as_bytes());
    Ok(())
}

fn require_physical_join(facts: &CanonicalProviderOutputFactsV1) -> Result<(), Error> {
    let dispatch = &facts.dispatch;
    let terminal = &facts.terminal;
    let receipt = &facts.provider_receipt.receipt;
    let intent = &receipt.intent;
    let request = &intent.binding;
    let ProviderTerminal::Completed {
        response_id_sha256,
        response_items_sha256,
        token_usage_sha256,
        end_turn,
    } = &receipt.terminal
    else {
        return Err(Error::Binding(
            "canonical capture requires streaming completion",
        ));
    };
    let output = terminal
        .completed_output
        .ok_or(Error::Binding("canonical capture physical output absent"))?;
    if terminal.outcome != PromptRuntimeTerminalOutcomeV1::Delivered
        || terminal.compilation_id != dispatch.compilation_id
        || terminal.context_attachment_digest != dispatch.context_attachment_digest
        || terminal.context_payload_digest != dispatch.context_payload_digest
        || terminal.source_binding_digest != dispatch.source_binding_digest
        || terminal.thread_id != dispatch.thread_id
        || terminal.turn_id != dispatch.turn_id
        || terminal.attempt_id != dispatch.attempt_id
        || terminal.request_binding_id != dispatch.request_binding_id
        || terminal.provider_request_digest != dispatch.provider_request_digest
        || terminal.observed_unix_ms < dispatch.dispatched_unix_ms
        || terminal.end_turn != *end_turn
        || output.response_id_digest.to_string() != response_id_sha256.as_str()
        || output.response_items_digest.to_string() != response_items_sha256.as_str()
        || output.token_usage_digest.to_string() != token_usage_sha256.as_str()
        || intent.attempt_nonce_sha256 != Sha256Digest::for_bytes(dispatch.attempt_id.as_bytes())
        || ProviderInvocationIntent::for_host_attempt_id(&dispatch.attempt_id, request.clone())
            != *intent
        || request.host_request_binding_id_sha256
            != Sha256Digest::for_bytes(dispatch.request_binding_id.as_bytes())
        || request.thread_id != dispatch.thread_id
        || request.turn_id != dispatch.turn_id
        || request.wire_semantic_sha256.as_str() != dispatch.provider_request_digest.to_string()
        || request.request_kind != ProviderRequestKind::Turn
        || !request.generate
        || request.ephemeral_input_sha256.is_none()
        || request.ephemeral_input_witness_sha256.is_none()
    {
        return Err(Error::Binding(
            "canonical original dispatch/output/intent join",
        ));
    }
    Ok(())
}
