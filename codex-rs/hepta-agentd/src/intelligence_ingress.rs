//! Host-owned canonical intelligence invocation at the existing ObjectiveStart boundary.
//!
//! The daemon wire carries the authenticated objective. It never carries the
//! seven owners' internal profiles, model state, current artifacts, trust
//! material, policy evidence, or ledger predecessor. A composition owner derives
//! those inputs from the already-durable RunStart record and the current owner
//! generation.

use codex_hepta_intelligence::CanonicalIntelligenceRunRequestV1;
use codex_hepta_intelligence::IntuitionQualificationEvidenceV2;
use codex_hepta_intuition::AssignmentCommitmentV2;
use codex_hepta_intuition::CanonicalPolicyProfileV1;
use codex_hepta_intuition::ScoringCommitmentV2;
use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_types::Digest32;

use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdIntelligenceOwnerInputsV1;

/// Host-owned authenticated product material for the intuition stage.
///
/// This value is built by the same trusted invocation provider that supplies the
/// seven canonical owner inputs. Request/wire callers cannot choose a policy
/// profile, signer evidence, assignment draw, or learning-ledger predecessor.
pub struct AgentdIntuitionProductInvocationV1 {
    pub profile: CanonicalPolicyProfileV1,
    pub scoring: ScoringCommitmentV2,
    pub assignment: AssignmentCommitmentV2,
    pub completeness_evidence: SignedLearningEvidenceV1,
    pub profile_qualification_evidence: SignedLearningEvidenceV1,
    pub runtime_evidence: SignedLearningEvidenceV1,
    pub expected_ledger_head: Digest32,
    pub decision_evidence: Option<SignedLearningEvidenceV1>,
}

impl AgentdIntuitionProductInvocationV1 {
    #[must_use]
    pub fn qualification(&self) -> IntuitionQualificationEvidenceV2<'_> {
        IntuitionQualificationEvidenceV2 {
            completeness: &self.completeness_evidence,
            profile_qualification: &self.profile_qualification_evidence,
            runtime: &self.runtime_evidence,
        }
    }
}

pub struct AgentdIntelligenceInvocationV1 {
    pub request: CanonicalIntelligenceRunRequestV1,
    pub inputs: AgentdIntelligenceOwnerInputsV1,
    /// `None` is explicit compatibility mode and is accepted only when no
    /// intuition product host is attached to Agentd.
    pub intuition_product: Option<AgentdIntuitionProductInvocationV1>,
}

impl AgentdIntelligenceInvocationV1 {
    pub(crate) fn validate(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> Result<(), AgentdError> {
        let snapshot = &record.snapshot;
        if self.request.run_id != snapshot.run_id
            || self.request.snapshot.objective_digest() != snapshot.objective_digest
            || self.request.snapshot.authority_epoch() != snapshot.authority_epoch
            || self.request.snapshot.body_generation().get() != snapshot.generation
            || self.request.legal_candidates.state_digest != snapshot.objective_digest
            || identity.spawn_generation.checked_add(1) != Some(snapshot.generation)
            || snapshot.fence_digest.to_string()
                != crate::state::objective_run_fence(identity, snapshot.generation)
        {
            return Err(AgentdError::Invalid(
                "canonical intelligence invocation does not match the durable RunStart identity"
                    .to_string(),
            ));
        }

        if let Some(product) = &self.intuition_product {
            let request = &self.inputs.intuition_request;
            if request.objective_digest != snapshot.objective_digest
                || product.profile.policy_digest != request.policy_digest
                || product.scoring.policy_digest != request.policy_digest
                || product.profile.objective_class_digest != request.objective_class_digest
                || product.profile.generation != request.policy_generation
                || product.scoring.policy_generation.get() != request.policy_generation
                || product.profile.calibration_artifact_digest
                    != request.calibration.artifact_digest
                || product.profile.ood_artifact_digest != request.ood.artifact_digest
            {
                return Err(AgentdError::Invalid(
                    "intuition product material does not match the durable canonical invocation"
                        .to_string(),
                ));
            }
            for evidence in [
                &product.completeness_evidence,
                &product.profile_qualification_evidence,
                &product.runtime_evidence,
            ] {
                if evidence.objective_digest != request.objective_digest {
                    return Err(AgentdError::Invalid(
                        "intuition qualification evidence does not match the durable objective"
                            .to_string(),
                    ));
                }
            }
            if product
                .decision_evidence
                .as_ref()
                .is_some_and(|evidence| evidence.objective_digest != request.objective_digest)
            {
                return Err(AgentdError::Invalid(
                    "intuition Decision evidence does not match the durable objective".to_string(),
                ));
            }
        }
        Ok(())
    }
}

/// A trusted host selects the policy source before opening any cell owner.
/// The wire request cannot select a mode or authorize a fallback.
#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub enum AgentdRunStartPolicySourceV1 {
    #[default]
    Supplied,
    CommittedCell,
}

pub(crate) struct PreparedInvocation {
    pub(crate) outcome: crate::AgentdIntelligenceProductOutcomeV1,
    pub(crate) intuition_product: Option<AgentdIntuitionProductInvocationV1>,
    pub(crate) intuition_request: codex_hepta_intuition::CalibratedDecisionRequestV1,
}

impl AgentdIntelligenceInvocationV1 {
    /// Prepare one policy source. The caller still owns authentication of the
    /// durable RunStart, freshness checks before and after, and final admission.
    pub(crate) async fn prepare_for_host(
        self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
        provider: &dyn AgentdIntelligenceInvocationProviderV1,
        runner: &crate::AgentdIntelligenceProductRunnerV1,
    ) -> Result<PreparedInvocation, AgentdError> {
        self.validate(identity, record)?;
        let Self {
            request,
            inputs,
            intuition_product,
        } = self;
        let protocol = |error| {
            AgentdError::Protocol(format!(
                "canonical intelligence preparation failed: {error}"
            ))
        };
        match provider.run_start_policy_source() {
            AgentdRunStartPolicySourceV1::Supplied => {
                let intuition_request = inputs.intuition_request.clone();
                let outcome = runner
                    .prepare_for_run_start(record, request, inputs)
                    .await
                    .map_err(protocol)?;
                Ok(PreparedInvocation {
                    outcome,
                    intuition_product,
                    intuition_request,
                })
            }
            AgentdRunStartPolicySourceV1::CommittedCell => {
                if intuition_product.is_some() {
                    return Err(AgentdError::Invalid(
                        "agentd.intelligence.ambiguous_policy_source".to_string(),
                    ));
                }
                let cell = provider.canonical_cell_stage_v3(identity, record)?;
                let scopes = cell.scopes();
                let agent_id = identity.agent_id.to_string();
                if !scopes.compatible()
                    || scopes.members().any(|scope| {
                        scope.agent_id.as_str() != agent_id
                            || scope.run_id != record.snapshot.run_id
                            || scope.principal_digest
                                != inputs.objective_profile.principal_scope_digest
                    })
                {
                    return Err(AgentdError::Invalid(
                        "agentd.intelligence.cell_scope_mismatch".to_string(),
                    ));
                }
                let evaluation =
                    provider
                        .selected_evaluation(identity, record)?
                        .ok_or_else(|| {
                            AgentdError::Invalid(
                                "agentd.intelligence.selected_evaluation_required".to_string(),
                            )
                        })?;
                let prepared = runner
                    .prepare_canonical_cell_v3_for_run_start(
                        record,
                        request,
                        inputs,
                        scopes,
                        cell,
                        Some(evaluation),
                    )
                    .await
                    .map_err(protocol)?;
                Ok(PreparedInvocation {
                    outcome: prepared.outcome,
                    intuition_product: Some(prepared.policy.product),
                    intuition_request: prepared.policy.request,
                })
            }
        }
    }
}

/// Composition seam for the seven canonical intelligence owners.
///
/// Implementations are host-owned and must derive current stage inputs from
/// their authoritative owners. Request/wire callers cannot provide this object
/// and therefore cannot substitute policy, model, artifact, trust, currentness,
/// signer evidence, or learning-ledger predecessor inputs.
pub trait AgentdIntelligenceInvocationProviderV1: Send + Sync {
    fn build(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError>;

    /// Choose the policy construction path for this host. Existing providers
    /// retain their own inputs. A committed host never retries with those inputs.
    fn run_start_policy_source(&self) -> AgentdRunStartPolicySourceV1 {
        AgentdRunStartPolicySourceV1::Supplied
    }

    /// Open the original run's Cell journal/witness and authenticated control,
    /// readback and scoring owners. Missing deployment bindings cannot fall back
    /// to caller drive vectors or precomputed policy scores.
    fn cell_stage(
        &self,
        _identity: &AgentdIdentity,
        _record: &RunStartRecordV1,
    ) -> Result<Box<dyn crate::AgentdCellStageV1>, AgentdError> {
        Err(AgentdError::Invalid(
            "agentd.intelligence.committed_cell_owner_required".to_string(),
        ))
    }

    /// Select one typed committed state for the canonical neural stage. The
    /// default preserves existing Sparse providers without changing their API.
    /// MEM hosts must install their original result, journal, clock and scorer.
    fn canonical_cell_stage(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> Result<crate::AgentdCanonicalCellStageV2, AgentdError> {
        self.cell_stage(identity, record)
            .map(crate::AgentdCanonicalCellStageV2::Sparse)
    }

    /// Explicit outer version for a fixed two-state readset. Existing providers
    /// keep their V2 behavior; no default combined owner/scorer is installed.
    fn canonical_cell_stage_v3(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> Result<crate::AgentdCanonicalCellStageV3, AgentdError> {
        self.canonical_cell_stage(identity, record)
            .map(crate::AgentdCanonicalCellStageV3::Single)
    }

    /// Open a port for independently signed evaluation after candidate selection
    /// and context compilation. CommittedCell requires this port before updating
    /// any Cell state. Supplied providers never need to open it.
    fn selected_evaluation(
        &self,
        _identity: &AgentdIdentity,
        _record: &RunStartRecordV1,
    ) -> Result<Option<Box<dyn crate::AgentdSelectedEvaluationPortV1>>, AgentdError> {
        Ok(None)
    }
}
