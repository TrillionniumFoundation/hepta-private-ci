//! Borrowed objective material from the authenticated, durable ObjectiveStart path.
//!
//! Only ObjectiveRuntime can construct this handoff, after publication/readback
//! and current trust validation. It grants no owner, model, effect or adoption
//! authority and cannot be reconstructed from a wire request or a RunStart digest.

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
use codex_hepta_types::AuthorityPosture;

use crate::AgentdError;

/// Exact host-selected objective inputs for one authenticated publication.
/// Other canonical owner inputs must still come from their authoritative hosts.
pub struct AgentdCanonicalObjectiveMaterialV1<'a> {
    envelope: &'a ObjectiveSourceEnvelopeV1,
    profile: &'a ObjectiveAdmissionProfileV1,
    context: &'a ObjectiveAdmissionContextV1,
    published: &'a PublishedObjectiveRunV1,
    record: &'a RunStartRecordV1,
}

impl<'a> AgentdCanonicalObjectiveMaterialV1<'a> {
    pub(super) fn new(
        envelope: &'a ObjectiveSourceEnvelopeV1,
        profile: &'a ObjectiveAdmissionProfileV1,
        context: &'a ObjectiveAdmissionContextV1,
        published: &'a PublishedObjectiveRunV1,
        record: &'a RunStartRecordV1,
    ) -> Self {
        Self {
            envelope,
            profile,
            context,
            published,
            record,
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
