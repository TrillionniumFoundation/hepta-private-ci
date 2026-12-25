//! Explicit Source16d evaluation through the current canonical owner lifecycle.

use super::evaluation_profile::EvaluationInputV1;
use super::*;

impl AgentdIntelligenceProductRunnerV1 {
    /// Select the retained Source16d evaluation receipt explicitly.
    /// Current authority, complete RunStart provenance and absolute budgets remain required.
    pub async fn prepare_with_source16d_evaluation(
        &self,
        coordinator: &crate::AgentRunCoordinator,
        request: CanonicalIntelligenceRunRequestV1,
        inputs: AgentdIntelligenceOwnerInputsV1,
        signed_evaluation: crate::intelligence_evaluation_source16d_v1::AgentdSignedEvaluationV1,
    ) -> Result<AgentdIntelligenceProductOutcomeV1, AgentdIntelligenceProductError> {
        let composition = coordinator.composition().clone();
        self.prepare_for_composition_with_source16d_evaluation(
            &composition,
            request,
            inputs,
            signed_evaluation,
        )
        .await
    }

    /// Select the retained Source16d evaluation receipt explicitly.
    /// Current authority, complete RunStart provenance and absolute budgets remain required.
    pub async fn prepare_for_composition_with_source16d_evaluation(
        &self,
        composition: &crate::RuntimeComposition,
        request: CanonicalIntelligenceRunRequestV1,
        inputs: AgentdIntelligenceOwnerInputsV1,
        signed_evaluation: crate::intelligence_evaluation_source16d_v1::AgentdSignedEvaluationV1,
    ) -> Result<AgentdIntelligenceProductOutcomeV1, AgentdIntelligenceProductError> {
        let generation = composition.agentd_generation;
        let mut fence_bytes = b"hepta:agentd:objective-fence:v1\0".to_vec();
        fence_bytes.extend_from_slice(composition.agent_id.as_bytes());
        fence_bytes.extend_from_slice(&generation.to_be_bytes());
        fence_bytes.extend_from_slice(&generation.to_be_bytes());
        let fence = Digest32::of_bytes(&fence_bytes).to_string();
        self.prepare_with_run_fence_profile(
            request,
            inputs,
            generation,
            fence,
            /*run_start*/ None,
            EvaluationInputV1::Source16d(Box::new(signed_evaluation)),
        )
        .await
    }

    /// Select the retained Source16d evaluation receipt explicitly.
    /// Current authority, complete RunStart provenance and absolute budgets remain required.
    pub async fn prepare_and_admit_with_source16d_evaluation(
        &self,
        coordinator: &mut crate::AgentRunCoordinator,
        request: CanonicalIntelligenceRunRequestV1,
        inputs: AgentdIntelligenceOwnerInputsV1,
        signed_evaluation: crate::intelligence_evaluation_source16d_v1::AgentdSignedEvaluationV1,
    ) -> Result<AgentdIntelligenceAdmittedOutcomeV1, AgentdIntelligenceProductError> {
        match self
            .prepare_with_source16d_evaluation(coordinator, request, inputs, signed_evaluation)
            .await?
        {
            AgentdIntelligenceProductOutcomeV1::Ready(prepared) => {
                prepared
                    .validate_integrity()
                    .map_err(AgentdIntelligenceProductError::Canonical)?;
                let snapshot = prepared.run_snapshot();
                let admitted_at = wall_clock_ms()?;
                let admitted = coordinator
                    .start_run(
                        admitted_at,
                        crate::RunSnapshot {
                            run_id: snapshot.run_id,
                            request_digest: snapshot.request_digest,
                            objective_digest: snapshot.objective_digest,
                            body_digest: snapshot.body_digest,
                            artifact_set_digest: snapshot.artifact_set_digest,
                            authority_epoch: snapshot.authority_epoch,
                            generation: snapshot.generation,
                            fence_digest: snapshot.fence_digest,
                            deadline_ms: snapshot.deadline_ms,
                        },
                    )
                    .map_err(AgentdIntelligenceProductError::Run)?;
                self.telemetry.observe_run_receipt(&admitted, admitted_at);
                let attachment = prepared.context_attachment();
                let attached_at = wall_clock_ms()?;
                let run_receipt = coordinator
                    .attach_context(
                        attached_at,
                        admitted.revision,
                        crate::ContextAttachment {
                            run_id: attachment.run_id,
                            request_digest: attachment.request_digest,
                            objective_digest: attachment.objective_digest,
                            body_digest: attachment.body_digest,
                            artifact_set_digest: attachment.artifact_set_digest,
                            authority_epoch: attachment.authority_epoch,
                            generation: attachment.generation,
                            fence_digest: attachment.fence_digest,
                            deadline_ms: attachment.deadline_ms,
                            context_digest: attachment.context_digest,
                            compilation_receipt_digest: attachment.compilation_receipt_digest,
                        },
                    )
                    .map_err(AgentdIntelligenceProductError::Run)?;
                self.telemetry
                    .observe_run_receipt(&run_receipt, attached_at);
                Ok(AgentdIntelligenceAdmittedOutcomeV1::Ready {
                    prepared,
                    run_receipt,
                })
            }
            AgentdIntelligenceProductOutcomeV1::Abstained => {
                Ok(AgentdIntelligenceAdmittedOutcomeV1::Abstained)
            }
            AgentdIntelligenceProductOutcomeV1::SlowPath => {
                Ok(AgentdIntelligenceAdmittedOutcomeV1::SlowPath)
            }
        }
    }

    /// Select the retained Source16d evaluation receipt explicitly.
    /// Current authority, complete RunStart provenance and absolute budgets remain required.
    pub(crate) async fn prepare_for_run_start_with_source16d_evaluation(
        &self,
        record: &codex_hepta_learning_ledger::RunStartRecordV1,
        request: CanonicalIntelligenceRunRequestV1,
        inputs: AgentdIntelligenceOwnerInputsV1,
        signed_evaluation: Box<
            crate::intelligence_evaluation_source16d_v1::AgentdSignedEvaluationV1,
        >,
    ) -> Result<AgentdIntelligenceProductOutcomeV1, AgentdIntelligenceProductError> {
        let original = crate::intelligence_run_start::RunStartProvenance::from_record(record)
            .inspect_err(|_| self.telemetry.record_run_identity_rejection())?;
        if request.run_id != record.snapshot.run_id
            || request.snapshot.objective_digest() != record.snapshot.objective_digest
            || request.snapshot.authority_epoch() != record.snapshot.authority_epoch
            || request.snapshot.body_generation().get() != record.snapshot.generation
        {
            self.telemetry.record_run_identity_rejection();
            return Err(AgentdIntelligenceProductError::Run(
                crate::AgentRunError::MixedSnapshot,
            ));
        }
        self.prepare_with_run_fence_profile(
            request,
            inputs,
            record.snapshot.generation,
            record.snapshot.fence_digest.to_string(),
            Some(original),
            EvaluationInputV1::Source16d(signed_evaluation),
        )
        .await
    }
}
