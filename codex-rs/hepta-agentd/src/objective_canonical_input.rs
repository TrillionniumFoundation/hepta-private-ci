//! Borrowed objective material from the authenticated, durable ObjectiveStart path.
//!
//! Only ObjectiveRuntime can construct this handoff, after publication/readback
//! and current trust validation. It grants no owner, model, effect or adoption
//! authority and cannot be reconstructed from a wire request or a RunStart digest.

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
use codex_hepta_prompt_optimizer::canonical::EnumeratedPromptCandidatesV1;
use codex_hepta_prompt_optimizer::canonical::PromptEnumerationRequestV1;
use codex_hepta_types::AuthorityPosture;

use crate::AgentdError;
use crate::intelligence_product::AgentdInvocationStartV1;
use crate::AgentdPromptPipelineError;
use crate::AgentdPromptPipelineOwner;
use crate::PromptRegistryCurrentV1;

/// Exact host-selected objective inputs for one authenticated publication.
/// Other canonical owner inputs must still come from their authoritative hosts.
pub struct AgentdCanonicalObjectiveMaterialV1<'a> {
    envelope: &'a ObjectiveSourceEnvelopeV1,
    profile: &'a ObjectiveAdmissionProfileV1,
    context: &'a ObjectiveAdmissionContextV1,
    published: &'a PublishedObjectiveRunV1,
    record: &'a RunStartRecordV1,
    prompt: Arc<AgentdPromptPipelineOwner>,
    started: AgentdInvocationStartV1,
}

/// Worker-owned copies of the admitted inputs, with the same live Prompt owner.
pub(crate) struct AgentdCanonicalObjectiveWorkV1 {
    envelope: ObjectiveSourceEnvelopeV1,
    profile: ObjectiveAdmissionProfileV1,
    context: ObjectiveAdmissionContextV1,
    published: PublishedObjectiveRunV1,
    record: RunStartRecordV1,
    prompt: Arc<AgentdPromptPipelineOwner>,
    started: AgentdInvocationStartV1,
}

impl AgentdCanonicalObjectiveWorkV1 {
    pub(crate) fn record(&self) -> &RunStartRecordV1 {
        &self.record
    }

    pub(crate) fn view(&self) -> AgentdCanonicalObjectiveMaterialV1<'_> {
        AgentdCanonicalObjectiveMaterialV1 {
            envelope: &self.envelope,
            profile: &self.profile,
            context: &self.context,
            published: &self.published,
            record: &self.record,
            prompt: Arc::clone(&self.prompt),
            started: self.started,
        }
    }
}

impl<'a> AgentdCanonicalObjectiveMaterialV1<'a> {
    pub(crate) fn to_owned_work(&self) -> AgentdCanonicalObjectiveWorkV1 {
        AgentdCanonicalObjectiveWorkV1 {
            envelope: self.envelope.clone(),
            profile: self.profile.clone(),
            context: self.context.clone(),
            published: self.published.clone(),
            record: self.record.clone(),
            prompt: Arc::clone(&self.prompt),
            started: self.started,
        }
    }

    pub(crate) fn started(&self) -> AgentdInvocationStartV1 {
        self.started
    }

    pub(super) fn new(
        envelope: &'a ObjectiveSourceEnvelopeV1,
        profile: &'a ObjectiveAdmissionProfileV1,
        context: &'a ObjectiveAdmissionContextV1,
        published: &'a PublishedObjectiveRunV1,
        record: &'a RunStartRecordV1,
        prompt: Arc<AgentdPromptPipelineOwner>,
        started: AgentdInvocationStartV1,
    ) -> Self {
        Self {
            envelope,
            profile,
            context,
            published,
            record,
            prompt,
            started,
        }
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

    /// Observe the same live Prompt owner used by this Agentd. The observation
    /// must match the registry already bound into the authenticated RunStart.
    pub fn current_prompt_registry(
        &self,
    ) -> Result<PromptRegistryCurrentV1, AgentdPromptPipelineError> {
        let observed = self.prompt.current_registry()?;
        self.require_prompt_registry(&observed)?;
        Ok(observed)
    }

    /// Enumerate actual registered candidates under one nonblocking owner lock.
    /// This rechecks the expected registry and original Objective, grants no
    /// selection or final-use right, and does not produce gains or calibration.
    /// A caller-supplied time cannot backdate the host's current-owner read.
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
            deadline_unix_micros: admitted.deadline_unix_micros.ok_or_else(|| {
                AgentdError::Invalid("canonical objective material has no deadline".to_string())
            })?,
            authority: admitted.authority,
        };
        let profile_digest = self.profile.digest().map_err(|error| {
            AgentdError::Invalid(format!("canonical objective material profile: {error}"))
        })?;
        if self.record != record
            || self.published.run_start != record.snapshot
            || admission != record.admission
            || record.disposition != RunStartObjectiveDispositionV1::Compiled
            || self.published.objective.disposition != CompileDisposition::Compiled
            || self.published.authority != AuthorityPosture::DENY_ALL
            || admitted.authority != AuthorityPosture::DENY_ALL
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
            return Err(AgentdError::Invalid(
                "canonical objective material differs from the authenticated publication"
                    .to_string(),
            ));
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
            return Err(AgentdError::Invalid(
                "canonical provider substituted host-admitted objective inputs".to_string(),
            ));
        }
        Ok(())
    }
}
