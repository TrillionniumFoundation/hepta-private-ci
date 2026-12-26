//! Explicit Cell preparation through Current supervised owners and RunStart integrity.

use super::*;

/// Canonical preparation only. This is not authenticated RunStart admission,
/// V3 Intuition admission or an effect grant. The consuming host must still
/// check currentness and authenticate the returned product before admission.
/// External callers cannot construct, deserialize or replace these fields.
pub struct AgentdPreparedCellRunV1 {
    pub(crate) outcome: AgentdIntelligenceProductOutcomeV1,
    pub(crate) policy: crate::AgentdCellScoredPolicyV1,
}

impl AgentdPreparedCellRunV1 {
    pub fn outcome(&self) -> &AgentdIntelligenceProductOutcomeV1 {
        &self.outcome
    }
    pub fn policy(&self) -> &crate::AgentdCellScoredPolicyV1 {
        &self.policy
    }
}

pub(super) struct CellRunWindowV1 {
    pub(super) stage: crate::AgentdCanonicalCellStageV3,
    pub(super) expected_scopes: crate::AgentdCanonicalCellScopesV1,
    pub(super) selected_evaluation: Option<Box<dyn AgentdSelectedEvaluationPortV1>>,
    pub(super) deadline: Instant,
}

impl AgentdIntelligenceProductRunnerV1 {
    /// Prepare the exact post-commit policy consumed by the canonical stage.
    /// For trusted embedding hosts; callers must authenticate the durable record
    /// before this call and recheck currentness/V3 product evidence afterward.
    /// No token in this API authenticates RunStart or grants external effects.
    pub async fn prepare_cell_for_run_start(
        &self,
        record: &codex_hepta_learning_ledger::RunStartRecordV1,
        request: CanonicalIntelligenceRunRequestV1,
        inputs: AgentdIntelligenceOwnerInputsV1,
        expected_scope: codex_hepta_neuron::CellScopeV1,
        cell: Box<dyn crate::AgentdCellStageV1>,
        selected_evaluation: Option<Box<dyn AgentdSelectedEvaluationPortV1>>,
    ) -> Result<AgentdPreparedCellRunV1, AgentdIntelligenceProductError> {
        self.prepare_canonical_cell_for_run_start(
            record,
            request,
            inputs,
            expected_scope,
            crate::AgentdCanonicalCellStageV2::Sparse(cell),
            selected_evaluation,
        )
        .await
    }

    /// Typed counterpart of the original Sparse entry point. The same durable
    /// RunStart, currentness, policy and selected-evaluation checks apply; the
    /// state kind grants no additional admission or effect authority.
    pub async fn prepare_canonical_cell_for_run_start(
        &self,
        record: &codex_hepta_learning_ledger::RunStartRecordV1,
        request: CanonicalIntelligenceRunRequestV1,
        inputs: AgentdIntelligenceOwnerInputsV1,
        expected_scope: codex_hepta_neuron::CellScopeV1,
        cell: crate::AgentdCanonicalCellStageV2,
        selected_evaluation: Option<Box<dyn AgentdSelectedEvaluationPortV1>>,
    ) -> Result<AgentdPreparedCellRunV1, AgentdIntelligenceProductError> {
        self.prepare_canonical_cell_v3_for_run_start(
            record,
            request,
            inputs,
            crate::AgentdCanonicalCellScopesV1::Single(expected_scope),
            crate::AgentdCanonicalCellStageV3::Single(cell),
            selected_evaluation,
        )
        .await
    }

    /// Bind every member to the actual RunStart/objective principal before owner
    /// work. A fixed pair changes neither the admission nor effect authority.
    pub async fn prepare_canonical_cell_v3_for_run_start(
        &self,
        record: &codex_hepta_learning_ledger::RunStartRecordV1,
        request: CanonicalIntelligenceRunRequestV1,
        inputs: AgentdIntelligenceOwnerInputsV1,
        expected_scopes: crate::AgentdCanonicalCellScopesV1,
        cell: crate::AgentdCanonicalCellStageV3,
        selected_evaluation: Option<Box<dyn AgentdSelectedEvaluationPortV1>>,
    ) -> Result<AgentdPreparedCellRunV1, AgentdIntelligenceProductError> {
        let snapshot = &record.snapshot;
        let expected_scope = expected_scopes.primary();
        let mut scope_bytes = b"hepta:agentd:signed-objective:v1\0".to_vec();
        scope_bytes.extend_from_slice(expected_scope.agent_id.as_str().as_bytes());
        if record.disposition
            != codex_hepta_learning_ledger::RunStartObjectiveDispositionV1::Compiled
            || request.run_id != snapshot.run_id
            || request.snapshot.objective_digest() != snapshot.objective_digest
            || request.snapshot.authority_epoch() != snapshot.authority_epoch
            || request.snapshot.body_generation().get() != snapshot.generation
            || request.legal_candidates.state_digest != snapshot.objective_digest
            || inputs.intuition_request.objective_digest != snapshot.objective_digest
            || expected_scope.run_id != snapshot.run_id
            || expected_scope.principal_digest != inputs.objective_profile.principal_scope_digest
            || inputs.objective_envelope.principal_scope_digest != expected_scope.principal_digest
            || !expected_scopes.compatible()
            || expected_scopes.members().any(|scope| {
                scope.run_id != snapshot.run_id
                    || scope.principal_digest != inputs.objective_profile.principal_scope_digest
                    || scope.agent_id != expected_scope.agent_id
            })
            || cell.scopes() != expected_scopes
            || record.authentication.scope_digest != Digest32::of_bytes(&scope_bytes)
            || record.admission.profile_id != inputs.objective_profile.profile_id
            || record.admission.profile_revision != inputs.objective_profile.profile_revision.get()
            || !inputs
                .objective_profile
                .digest()
                .is_ok_and(|digest| digest == record.admission.profile_digest)
            || snapshot.fence_digest.is_zero()
        {
            return Err(AgentdIntelligenceProductError::CellRunBindingMismatch);
        }
        let (deadline, _deadline_ms) = super::deadline::run_start_window(record)?;
        let original = crate::intelligence_run_start::RunStartProvenance::from_record(record)
            .inspect_err(|_| self.telemetry.record_run_identity_rejection())?;
        let (outcome, policy) = self
            .prepare_with_run_fence_profile_cell(
                request,
                inputs,
                record.snapshot.generation,
                record.snapshot.fence_digest.to_string(),
                Some(original),
                super::evaluation_profile::EvaluationInputV1::Current,
                Some(CellRunWindowV1 {
                    stage: cell,
                    expected_scopes,
                    selected_evaluation,
                    deadline,
                }),
            )
            .await?;
        Ok(AgentdPreparedCellRunV1 {
            outcome,
            policy: policy.ok_or(AgentdIntelligenceProductError::MissingCellPolicy)?,
        })
    }

}
