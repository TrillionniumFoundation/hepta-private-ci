//! Add real product admission to the unchanged actual generation provider.
//! This prepares signatures; the original canonical runtime alone appends Decision.

use std::sync::Arc;
use std::sync::OnceLock;

use codex_hepta_intelligence::IntuitionQualificationEvidenceV2;
use codex_hepta_intuition::canonical_completeness_evidence_payload_v1;
use codex_hepta_intuition::canonical_profile_qualification_payload_v1;
use codex_hepta_intuition::canonical_runtime_commitment_payload_v2;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_types::Digest32;

use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdIntelligenceInvocationProviderV1;
use crate::AgentdIntelligenceInvocationV1;
use crate::AgentdIntelligenceInvocationV2;
use crate::AgentdIntuitionProductInvocationV1;
use crate::AgentdObjectiveMemoryTurnInputV1;
use crate::AgentdPublishedObjectiveInputV1;
use crate::CanonicalProviderOutputDecisionV1;
use crate::PreparedAgentdIntelligenceRunV1;

use super::super::GenerationProvider;
use super::owner::LearningOwners;
use super::owner::original;
use super::policy;

pub(super) struct PolicyProvider {
    pub(super) inner: GenerationProvider,
    pub(super) owners: Arc<OnceLock<Arc<LearningOwners>>>,
}

fn invalid(error: impl std::fmt::Display) -> AgentdError {
    AgentdError::Protocol(format!(
        "canonical production learning qualification: {error}"
    ))
}

impl AgentdIntelligenceInvocationProviderV1 for PolicyProvider {
    fn build(
        &self,
        published: &crate::AgentdPublishedRunStartV1<'_>,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        self.inner.build(published)
    }

    fn memory_turn_input_from_admitted(
        &self,
        identity: &AgentdIdentity,
        objective: &AgentdPublishedObjectiveInputV1<'_>,
        prepared: &PreparedAgentdIntelligenceRunV1,
    ) -> Result<AgentdObjectiveMemoryTurnInputV1, AgentdError> {
        self.inner
            .memory_turn_input_from_admitted(identity, objective, prepared)
    }

    fn build_with_owner_sources(
        &self,
        identity: &AgentdIdentity,
        objective: &AgentdPublishedObjectiveInputV1<'_>,
    ) -> Result<AgentdIntelligenceInvocationV2, AgentdError> {
        let invocation = self.inner.build_with_owner_sources(identity, objective)?;
        let AgentdIntelligenceInvocationV2::CurrentMemoryContext(mut value) = invocation else {
            return Err(invalid(
                "the actual generation provider must retain current Memory/Prompt",
            ));
        };
        let owners = self
            .owners
            .get()
            .ok_or_else(|| invalid("original product owner"))?;
        let memory = self
            .inner
            .observed
            .candidates
            .lock()
            .map_err(|_| invalid("original Memory observation poisoned"))?
            .clone()
            .ok_or_else(|| invalid("original Memory observation absent"))?;
        let feature_snapshot: Digest32 = memory.memory_snapshot_digest.parse().map_err(invalid)?;
        let request = &value.inputs.intuition_request;
        let (scoring, assignment) =
            policy::commitments(request, &owners.profile, feature_snapshot).map_err(invalid)?;
        let sign =
            |role, payload: &[u8]| original(owners.signing.sign(role, payload)).map_err(invalid);
        let completeness_evidence = sign(
            LearningEvidenceRoleV1::Generator,
            &canonical_completeness_evidence_payload_v1(request).map_err(invalid)?,
        )?;
        let profile_qualification_evidence = sign(
            LearningEvidenceRoleV1::Evaluator,
            &canonical_profile_qualification_payload_v1(&owners.profile).map_err(invalid)?,
        )?;
        let runtime_evidence = sign(
            LearningEvidenceRoleV1::Observer,
            &canonical_runtime_commitment_payload_v2(
                request,
                &owners.profile,
                &scoring,
                &assignment,
            )
            .map_err(invalid)?,
        )?;
        let predecessor = owners
            .learning
            .with_writer(|writer| writer.snapshot())
            .map_err(invalid)?
            .map_err(invalid)?
            .head_digest;
        let prepared = owners
            .host
            .prepare_v3(
                &identity.agent_id,
                identity.spawn_generation,
                request.clone(),
                owners.profile.clone(),
                scoring.clone(),
                assignment.clone(),
                IntuitionQualificationEvidenceV2 {
                    completeness: &completeness_evidence,
                    profile_qualification: &profile_qualification_evidence,
                    runtime: &runtime_evidence,
                },
                objective.record().snapshot.run_id.clone(),
                crate::agentd_intelligence_decision_snapshot_digest_v1(
                    objective.record(),
                    value.request.snapshot.digest(),
                )
                .map_err(invalid)?,
                crate::authbus_ingress::now_ms()?,
            )
            .map_err(invalid)?;
        let decision = prepared
            .production_decision()
            .cloned()
            .ok_or_else(|| invalid("real product policy did not select its action"))?;
        let payload = prepared
            .decision_signing_payload()
            .map_err(invalid)?
            .ok_or_else(|| invalid("original policy Decision signing payload absent"))?;
        let evidence = sign(LearningEvidenceRoleV1::Generator, &payload)?;
        owners
            .original
            .set(CanonicalProviderOutputDecisionV1 {
                predecessor,
                decision,
                evidence: evidence.clone(),
            })
            .map_err(|_| invalid("the same production provider cannot prepare twice"))?;
        value.intuition_product = Some(AgentdIntuitionProductInvocationV1 {
            profile: owners.profile.clone(),
            scoring,
            assignment,
            completeness_evidence,
            profile_qualification_evidence,
            runtime_evidence,
            expected_ledger_head: predecessor,
            decision_evidence: Some(evidence),
        });
        Ok(AgentdIntelligenceInvocationV2::CurrentMemoryContext(value))
    }
}
