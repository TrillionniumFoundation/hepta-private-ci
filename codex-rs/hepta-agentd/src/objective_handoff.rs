//! Borrowed source material from the actual authenticated ObjectiveStart path.
//!
//! RunStart retains compiled objective bytes, not the original source envelope.
//! Only the parent objective owner can join the live admission inputs to its
//! durable publication/readback. This value neither grants use authority nor
//! provides any of the other six canonical owners' inputs.

use codex_hepta_intelligence::PublishedObjectiveRunV1;
use codex_hepta_learning_ledger::RunStartAdmissionBindingV1;
use codex_hepta_learning_ledger::RunStartAppendReceipt;
use codex_hepta_learning_ledger::RunStartObjectiveDispositionV1;
use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_objective::CompileDisposition;
use codex_hepta_objective::ObjectiveAdmissionContextV1;
use codex_hepta_objective::ObjectiveAdmissionProfileV1;
use codex_hepta_objective::ObjectiveSourceAuthenticationV1;
use codex_hepta_objective::ObjectiveSourceEnvelopeV1;
use codex_hepta_objective::canonical_native_objective_semantic_bytes_v1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;

use crate::AgentdError;
use crate::AgentdIdentity;

/// Exact owner inputs after authentication, compilation, durable readback and
/// currentness validation. Fields and construction are not available to wire or
/// provider callers. A provider may borrow these inputs, but must return them
/// unchanged in its canonical invocation.
///
/// This is a live handoff, not a persisted recovery capability. An authenticated
/// retry retains the original RunStart/publication and its own admission clock.
pub struct AgentdAuthenticatedObjectiveHandoffV1<'a> {
    owner: &'a AgentdIdentity,
    record: &'a RunStartRecordV1,
    publication: &'a RunStartAppendReceipt,
    envelope: &'a ObjectiveSourceEnvelopeV1,
    profile: &'a ObjectiveAdmissionProfileV1,
    context: &'a ObjectiveAdmissionContextV1,
}

impl<'a> AgentdAuthenticatedObjectiveHandoffV1<'a> {
    // The parent calls this only after revalidating the authenticated durable
    // record. It never reconstructs a source from the compiled projection.
    pub(super) fn from_authenticated_publication(
        owner: &'a AgentdIdentity,
        record: &'a RunStartRecordV1,
        published: &'a PublishedObjectiveRunV1,
        envelope: &'a ObjectiveSourceEnvelopeV1,
        profile: &'a ObjectiveAdmissionProfileV1,
        context: &'a ObjectiveAdmissionContextV1,
        signed_body_digest: Digest32,
    ) -> Result<Self, AgentdError> {
        let admission = &published.admission;
        let expected_admission = RunStartAdmissionBindingV1 {
            profile_id: admission.profile_id.clone(),
            profile_revision: admission.profile_revision.get(),
            profile_digest: admission.profile_digest,
            supplied_source_digest: admission.supplied_source_digest,
            intent_digest: admission.intent_digest,
            admitted_source_digest: admission.admitted_source_digest,
            observed_at_unix_micros: admission.observed_at_unix_micros,
            deadline_unix_micros: admission
                .deadline_unix_micros
                .ok_or_else(|| invalid("published objective deadline is missing"))?,
            authority: admission.authority,
        };
        let profile_digest = profile
            .digest()
            .map_err(|_| invalid("objective profile identity"))?;
        let expected_authentication = ObjectiveSourceAuthenticationV1::AuthorizedAdapter {
            source_identity: record.authentication.issuer_id.clone(),
            source_digest: admission.supplied_source_digest,
        };
        if record.disposition != RunStartObjectiveDispositionV1::Compiled
            || published.objective.disposition != CompileDisposition::Compiled
            || record.authentication.signed_body_digest != signed_body_digest
            || record.admission != expected_admission
            || record.snapshot != published.run_start
            || record.snapshot.fence_digest
                != super::objective_fence(owner, record.snapshot.generation)
            || record.objective_semantic_bytes
                != canonical_native_objective_semantic_bytes_v1(&published.objective.objective)
            || record.objective_function_v1_digest != published.objective_function_v1_digest
            || Digest32::of_bytes(&record.objective_function_v1_bytes)
                != published.objective_function_v1_digest
            || envelope.intent_digest != admission.intent_digest
            || envelope.structured_intent.provenance.source_digest
                != admission.supplied_source_digest
            || profile.profile_id != admission.profile_id
            || profile.profile_revision != admission.profile_revision
            || profile_digest != admission.profile_digest
            || context.revision != published.objective.objective.revision
            || context.selected_profile_digest != profile_digest
            || context.source_authentication != expected_authentication
            || published.publication.sequence == 0
            || published.publication.record_digest.is_zero()
            || published.publication.chain_digest.is_zero()
            || published.authority.grants_any()
            || admission.authority.grants_any()
        {
            return Err(invalid(
                "authenticated input and durable publication differ",
            ));
        }
        Ok(Self {
            owner,
            record,
            publication: &published.publication,
            envelope,
            profile,
            context,
        })
    }

    pub fn owner(&self) -> &AgentdIdentity {
        self.owner
    }

    pub fn record(&self) -> &RunStartRecordV1 {
        self.record
    }

    pub fn publication(&self) -> &RunStartAppendReceipt {
        self.publication
    }

    pub fn envelope(&self) -> &ObjectiveSourceEnvelopeV1 {
        self.envelope
    }

    pub fn profile(&self) -> &ObjectiveAdmissionProfileV1 {
        self.profile
    }

    /// The real clock sampled for this admission attempt, including a retry;
    /// it is not the timestamp of the original durable publication.
    pub fn context(&self) -> &ObjectiveAdmissionContextV1 {
        self.context
    }

    pub fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }

    pub(crate) fn owned_build_task(
        &self,
        provider: std::sync::Arc<dyn crate::AgentdIntelligenceInvocationProviderV1>,
        deadline: std::time::Instant,
    ) -> impl FnOnce() -> Result<crate::AgentdIntelligenceInvocationV1, AgentdError> + Send + 'static
    {
        // Copy only this live authenticated handoff; no public constructor,
        // reconstruction, renewed admission clock or persisted capability.
        let owner = self.owner.clone();
        let record = self.record.clone();
        let publication = self.publication.clone();
        let envelope = self.envelope.clone();
        let profile = self.profile.clone();
        let context = self.context.clone();
        move || {
            let objective = AgentdAuthenticatedObjectiveHandoffV1 {
                owner: &owner,
                record: &record,
                publication: &publication,
                envelope: &envelope,
                profile: &profile,
                context: &context,
            };
            provider.build_before(&owner, &objective, deadline)
        }
    }

    pub(crate) fn require_exact_inputs(
        &self,
        owner: &AgentdIdentity,
        envelope: &ObjectiveSourceEnvelopeV1,
        profile: &ObjectiveAdmissionProfileV1,
        context: &ObjectiveAdmissionContextV1,
    ) -> Result<(), AgentdError> {
        if owner != self.owner
            || envelope != self.envelope
            || profile != self.profile
            || context != self.context
        {
            return Err(invalid("canonical invocation substituted objective inputs"));
        }
        Ok(())
    }
}

fn invalid(message: &str) -> AgentdError {
    AgentdError::Invalid(format!("authenticated objective handoff: {message}"))
}
