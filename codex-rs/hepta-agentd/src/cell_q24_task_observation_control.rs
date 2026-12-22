//! The original producer supplies task data while its real Source, Cell,
//! CURRENT and signature owners remain live. No external data becomes a cap.

use codex_hepta_agent_protocol::MAX_Q24_DECISION_PREIMAGE_BYTES;
use codex_hepta_agent_protocol::Q24OriginalTaskObservationV1;

use super::*;

impl OriginalCellQ24TaskLedgerProducerV1 {
    pub(crate) fn require_original_initial_request(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> Result<(), crate::AgentdError> {
        let _original_a_producer_scope = crate::control::OriginalAProducerScopeV20::begin();
        crate::control::original_a_producer_phase_v20("producer.identity_before");
        self.require_original_control_identity(identity)?;
        crate::control::original_a_producer_phase_v20("producer.identity_return");
        let OriginalTaskCustodyV1::Active { published, .. } = &self.task else {
            return Err(initial_error("live original Initial task required"));
        };
        crate::control::original_a_producer_phase_v20("producer.published_before");
        PublishedCircuitFeatureTaskV1::require_original_initial_run(
            published,
            &record.snapshot.run_id,
        )
        .inspect(|_| crate::control::original_a_producer_phase_v20("producer.published_return_ok"))
        .inspect_err(|_| {
            crate::control::original_a_producer_phase_v20("producer.published_return_error")
        })
    }

    pub(crate) fn read_original_initial_task_observation(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> Result<(Q24OriginalTaskObservationV1, CircuitTaskSourcePublicationV1), crate::AgentdError>
    {
        let original_a_trace = crate::control::OriginalAProgressTraceV20::begin(
            "initial_source_observation",
            None,
            None,
        );
        original_a_trace.phase("producer_before");
        OriginalCellQ24TaskLedgerProducerV1::require_original_initial_request(
            self, identity, record,
        )?;
        original_a_trace.phase("producer_return");
        original_a_trace.phase("task_observation_before");
        let before = OriginalCellQ24TaskLedgerProducerV1::read_original_task_observation(self)
            .map_err(initial_error)?;
        original_a_trace.phase("task_observation_return");
        original_a_trace.phase("source_publication_before");
        let publication = self
            .source
            .read_run_publication(identity, &record.snapshot.run_id)
            .map_err(initial_error)?;
        original_a_trace.phase("source_publication_return");
        if publication.original_record() != record
            || before.run_id != record.snapshot.run_id.as_str()
            || before.source_publication_digest != publication.publication_digest().to_string()
            || before.source_history_digest != publication.history_digest().as_str()
        {
            return Err(initial_error("original Initial Source/RunStart differs"));
        }
        original_a_trace.phase("producer_after_before");
        OriginalCellQ24TaskLedgerProducerV1::require_original_initial_request(
            self, identity, record,
        )?;
        original_a_trace.phase("producer_after_return");
        original_a_trace.phase("return_ok");
        Ok((before, publication))
    }

    pub(crate) fn read_original_task_observation(
        &self,
    ) -> Result<Q24OriginalTaskObservationV1, Error> {
        let original_a_trace =
            crate::control::OriginalAProgressTraceV20::begin("task_observation", None, None);
        let OriginalTaskCustodyV1::Active { cell, .. } = &self.task else {
            return Err(Error::Binding("live original task observation required"));
        };
        let cell: &PublishedCircuitCellOwnerV1<FileAnchorWitnessStore> = cell;
        original_a_trace.phase("producer_lock_before");
        let mut state = self
            .state
            .lock()
            .map_err(|_| Error::Binding("producer lock"))?;
        original_a_trace.phase("producer_lock_acquired");
        original_a_trace.phase("capture_before");
        let captured = self.capture(&mut state)?;
        original_a_trace.phase("capture_return");
        original_a_trace.phase("cell_before");
        let before = codex_hepta_learning_artifacts::with_artifact_record_decode_scope(|| {
            cell.committed(&captured.publication)
        })
        .map_err(|_| Error::Binding("original Cell/CURRENT/FinalUse is unavailable"))?;
        original_a_trace.phase("cell_return");
        original_a_trace.phase("source_before");
        self.require_source(&captured)?;
        original_a_trace.phase("source_return");
        original_a_trace.phase("ledger_lock_before");
        let ledger = self
            .ledger
            .lock()
            .map_err(|_| Error::Binding("ledger lock"))?;
        original_a_trace.phase("ledger_lock_acquired");
        original_a_trace.phase("observer_binding_before");
        ledger.verifier().require_signer_binding(
            LearningEvidenceRoleV1::Observer,
            &self.config.observer,
            now()?,
        )?;
        original_a_trace.phase("observer_binding_return");
        original_a_trace.phase("ledger_status_before");
        let status = self.status(&mut state, &ledger, &captured)?;
        original_a_trace.phase("ledger_status_return");
        let decision = match &status {
            OriginalCellQ24TaskLedgerStatusV1::AwaitingOutcome { decision }
            | OriginalCellQ24TaskLedgerStatusV1::Complete { decision, .. } => decision,
        };
        let payload = decision_signing_payload_v2(&captured.decision)?;
        if payload.is_empty() || payload.len() > MAX_Q24_DECISION_PREIMAGE_BYTES {
            return Err(Error::Binding(
                "bounded original Decision preimage required",
            ));
        }
        let observation = Q24OriginalTaskObservationV1 {
            run_id: captured.decision.record_id.to_string(),
            source_publication_digest: captured.publication.publication_digest().to_string(),
            source_history_digest: captured.publication.history_digest().as_str().to_owned(),
            decision_preimage_hex: control::hex(&payload),
            decision_sequence: decision.sequence.get(),
            decision_chain_digest: decision.chain_digest.to_string(),
            episode_id: self.config.episode_id.to_string(),
            selected_candidate_id: captured.decision.selected_candidate_id.to_string(),
            outcome_record_id: self.config.outcome_record_id.to_string(),
            outcome_id: self.config.outcome_id.to_string(),
            unit_profile_digest: self.config.unit_profile_digest.to_string(),
            expected_delay_profile_digest: self.config.expected_delay_profile_digest.to_string(),
            observer_principal_id: self.config.observer.principal.principal_id.to_string(),
            observer_controller_id: self.config.observer.controller_id.to_string(),
        };
        original_a_trace.phase("ledger_status_after_before");
        if self.status(&mut state, &ledger, &captured)? != status {
            return Err(LearningOriginalOwnerErrorV1::CommitUncertain.into());
        }
        original_a_trace.phase("ledger_status_after_return");
        original_a_trace.phase("observer_binding_after_before");
        ledger.verifier().require_signer_binding(
            LearningEvidenceRoleV1::Observer,
            &self.config.observer,
            now()?,
        )?;
        original_a_trace.phase("observer_binding_after_return");
        original_a_trace.phase("source_after_before");
        self.require_source(&captured)?;
        original_a_trace.phase("source_after_return");
        original_a_trace.phase("cell_after_before");
        if codex_hepta_learning_artifacts::with_artifact_record_decode_scope(|| {
            cell.committed(&captured.publication)
        })
        .map_err(|_| Error::Binding("original Cell/CURRENT/FinalUse changed during observation"))?
            != before
        {
            return Err(LearningOriginalOwnerErrorV1::CommitUncertain.into());
        }
        original_a_trace.phase("cell_after_return");
        original_a_trace.phase("return_ok");
        Ok(observation)
    }
}

fn initial_error(error: impl std::fmt::Display) -> crate::AgentdError {
    crate::AgentdError::Protocol(format!("original Initial task observation: {error}"))
}
