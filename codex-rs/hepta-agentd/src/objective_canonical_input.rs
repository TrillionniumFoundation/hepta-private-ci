//! Authenticated ObjectiveStart material borrowed from its existing runtime owner.
//!
//! Only ObjectiveRuntime constructs this handoff after durable publication and
//! current trust validation. It is not a recovery cache or a use authorization.

use std::sync::Arc;

use codex_hepta_intelligence::PublishedObjectiveRunV1;
use codex_hepta_learning_ledger::RunStartAdmissionBindingV1;
use codex_hepta_learning_ledger::RunStartObjectiveDispositionV1;
use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_objective::CompileDisposition;
use codex_hepta_objective::ObjectiveAdmissionContextV1;
use codex_hepta_objective::ObjectiveAdmissionProfileV1;
use codex_hepta_objective::ObjectiveSourceAuthenticationV1;
use codex_hepta_objective::ObjectiveSourceEnvelopeV1;
use codex_hepta_objective::canonical_native_objective_semantic_bytes_v1;
use codex_hepta_objective::decode_source_envelope_json_v1;
use codex_hepta_prompt_optimizer::canonical::EnumeratedPromptCandidatesV1;
use codex_hepta_prompt_optimizer::canonical::PromptEnumerationRequestV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;

use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdIntelligenceInvocationProviderV1;
use crate::AgentdIntelligenceInvocationV1;
use crate::AgentdPromptPipelineError;
use crate::AgentdPromptPipelineOwner;
use crate::AuthBusObjectiveBody;
use crate::PromptRegistryCurrentV1;

/// Exact host-admitted inputs for one authenticated, durable publication.
/// Other owner inputs must still come from their authoritative hosts.
pub struct AgentdCanonicalObjectiveMaterialV1<'a> {
    body: &'a AuthBusObjectiveBody,
    envelope: &'a ObjectiveSourceEnvelopeV1,
    profile: &'a ObjectiveAdmissionProfileV1,
    context: &'a ObjectiveAdmissionContextV1,
    published: &'a PublishedObjectiveRunV1,
    record: &'a RunStartRecordV1,
    prompt: Arc<AgentdPromptPipelineOwner>,
}

/// Worker-owned copies retain the exact authenticated body and the same live
/// Prompt owner. This is a bounded in-flight value, not a recovery cache.
pub(crate) struct AgentdCanonicalObjectiveWorkV1 {
    body: AuthBusObjectiveBody,
    envelope: ObjectiveSourceEnvelopeV1,
    profile: ObjectiveAdmissionProfileV1,
    context: ObjectiveAdmissionContextV1,
    published: PublishedObjectiveRunV1,
    record: RunStartRecordV1,
    prompt: Arc<AgentdPromptPipelineOwner>,
}

impl AgentdCanonicalObjectiveWorkV1 {
    pub(crate) fn record(&self) -> &RunStartRecordV1 {
        &self.record
    }

    pub(crate) fn view(&self) -> AgentdCanonicalObjectiveMaterialV1<'_> {
        AgentdCanonicalObjectiveMaterialV1 {
            body: &self.body,
            envelope: &self.envelope,
            profile: &self.profile,
            context: &self.context,
            published: &self.published,
            record: &self.record,
            prompt: Arc::clone(&self.prompt),
        }
    }
}

impl<'a> AgentdCanonicalObjectiveMaterialV1<'a> {
    pub(crate) fn to_owned_work(&self) -> AgentdCanonicalObjectiveWorkV1 {
        AgentdCanonicalObjectiveWorkV1 {
            body: self.body.clone(),
            envelope: self.envelope.clone(),
            profile: self.profile.clone(),
            context: self.context.clone(),
            published: self.published.clone(),
            record: self.record.clone(),
            prompt: Arc::clone(&self.prompt),
        }
    }

    pub(super) fn new(
        body: &'a AuthBusObjectiveBody,
        envelope: &'a ObjectiveSourceEnvelopeV1,
        profile: &'a ObjectiveAdmissionProfileV1,
        context: &'a ObjectiveAdmissionContextV1,
        published: &'a PublishedObjectiveRunV1,
        record: &'a RunStartRecordV1,
        prompt: Arc<AgentdPromptPipelineOwner>,
    ) -> Self {
        Self {
            body,
            envelope,
            profile,
            context,
            published,
            record,
            prompt,
        }
    }

    /// Includes the original source JSON bytes covered by the AuthBus signature.
    pub fn signed_body(&self) -> &AuthBusObjectiveBody {
        self.body
    }

    pub fn objective_envelope(&self) -> &ObjectiveSourceEnvelopeV1 {
        self.envelope
    }

    pub fn objective_profile(&self) -> &ObjectiveAdmissionProfileV1 {
        self.profile
    }

    pub fn objective_context(&self) -> &ObjectiveAdmissionContextV1 {
        self.context
    }

    pub fn publication(&self) -> &PublishedObjectiveRunV1 {
        self.published
    }

    /// Observe this Agentd's original live owner. A snapshot is not a lease;
    /// enumeration rechecks it against the registry bound in the signed RunStart.
    pub fn current_prompt_registry(
        &self,
    ) -> Result<PromptRegistryCurrentV1, AgentdPromptPipelineError> {
        let observed = self.prompt.current_registry()?;
        self.require_prompt_registry(&observed)?;
        Ok(observed)
    }

    /// Read real registered candidates under one nonblocking owner lock. This
    /// grants no selection, final-use, calibration or evaluation authority.
    pub fn enumerate_prompt_candidates(
        &self,
        expected: &PromptRegistryCurrentV1,
        request: PromptEnumerationRequestV1,
    ) -> Result<EnumeratedPromptCandidatesV1, AgentdPromptPipelineError> {
        self.require_prompt_registry(expected)?;
        if request.model_tuple.digest() != self.record.snapshot.model_tuple_digest {
            return Err(AgentdPromptPipelineError::CandidateSource(
                "prompt model tuple differs from the authenticated RunStart".to_string(),
            ));
        }
        self.prompt.enumerate_current_candidates(
            self.record.snapshot.objective_digest,
            expected,
            request,
        )
    }

    fn require_prompt_registry(
        &self,
        observed: &PromptRegistryCurrentV1,
    ) -> Result<(), AgentdPromptPipelineError> {
        if observed.snapshot_digest != self.record.snapshot.prompt_registry_digest {
            return Err(AgentdPromptPipelineError::CandidateSource(
                "prompt registry differs from the authenticated RunStart".to_string(),
            ));
        }
        Ok(())
    }

    pub(crate) fn build_invocation(
        &self,
        provider: &dyn AgentdIntelligenceInvocationProviderV1,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        self.require_record(record)?;
        let invocation = provider.build_published(identity, record, self)?;
        self.require_inputs(
            &invocation.inputs.objective_envelope,
            &invocation.inputs.objective_profile,
            &invocation.inputs.objective_context,
        )?;
        Ok(invocation)
    }

    pub(crate) fn require_record(&self, record: &RunStartRecordV1) -> Result<(), AgentdError> {
        let admitted = &self.published.admission;
        let admission = RunStartAdmissionBindingV1 {
            profile_id: admitted.profile_id.clone(),
            profile_revision: admitted.profile_revision.get(),
            profile_digest: admitted.profile_digest,
            supplied_source_digest: admitted.supplied_source_digest,
            intent_digest: admitted.intent_digest,
            admitted_source_digest: admitted.admitted_source_digest,
            observed_at_unix_micros: admitted.observed_at_unix_micros,
            deadline_unix_micros: admitted
                .deadline_unix_micros
                .ok_or_else(|| invalid("deadline"))?,
            authority: admitted.authority,
        };
        let profile_digest = self.profile.digest().map_err(|_| invalid("profile"))?;
        let body = serde_json::to_vec(self.body).map_err(|_| invalid("signed body"))?;
        let envelope = decode_source_envelope_json_v1(self.body.source_envelope_json.as_bytes())
            .map_err(|_| invalid("source bytes"))?;
        if self.record != record
            || self.published.run_start != record.snapshot
            || admission != record.admission
            || record.disposition != RunStartObjectiveDispositionV1::Compiled
            || self.published.objective.disposition != CompileDisposition::Compiled
            || self.published.authority != AuthorityPosture::DENY_ALL
            || admitted.authority != AuthorityPosture::DENY_ALL
            || Digest32::of_bytes(&body) != record.authentication.signed_body_digest
            || self.body.run_id != record.snapshot.run_id.as_str()
            || &envelope != self.envelope
            || profile_digest != admitted.profile_digest
            || self.context.selected_profile_digest != profile_digest
            || self.context.revision != self.published.objective.objective.revision
            || self.envelope.intent_digest != admitted.intent_digest
            || self.envelope.structured_intent.provenance.source_digest
                != admitted.supplied_source_digest
            || !matches!(
                &self.context.source_authentication,
                ObjectiveSourceAuthenticationV1::AuthorizedAdapter { source_identity, source_digest }
                    if source_identity == &record.authentication.issuer_id
                        && *source_digest == admitted.supplied_source_digest
            )
            || canonical_native_objective_semantic_bytes_v1(&self.published.objective.objective)
                != record.objective_semantic_bytes
            || self.published.objective_function_v1_digest != record.objective_function_v1_digest
            || self.published.publication.sequence == 0
            || self.published.publication.record_digest.is_zero()
            || self.published.publication.chain_digest.is_zero()
        {
            return Err(invalid("authenticated publication binding"));
        }
        Ok(())
    }

    pub(crate) fn require_inputs(
        &self,
        envelope: &ObjectiveSourceEnvelopeV1,
        profile: &ObjectiveAdmissionProfileV1,
        context: &ObjectiveAdmissionContextV1,
    ) -> Result<(), AgentdError> {
        if envelope != self.envelope || profile != self.profile || context != self.context {
            return Err(invalid(
                "provider substituted host-admitted objective inputs",
            ));
        }
        Ok(())
    }
}

fn invalid(message: &str) -> AgentdError {
    AgentdError::Invalid(format!("canonical objective material: {message}"))
}
