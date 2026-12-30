//! The explicit checkpointed domain retains its proof and floor cutoff.
//! It cannot satisfy the default RunStart provenance check.

use super::Digest32;
use super::Error;
use super::RunStartProvenance;
use crate::AgentRunError;
use codex_hepta_learning_ledger::checkpointed_run_start::DurableRunStartJournal;
use codex_hepta_learning_ledger::checkpointed_run_start::RunStartRecordV1;

const CHECKPOINTED_BINDING_DOMAIN: &[u8] = b"hepta.agentd.intelligence-checkpointed-run-start.v1\0";

impl RunStartProvenance {
    pub(crate) fn from_checkpointed_record(record: &RunStartRecordV1) -> Result<Self, Error> {
        crate::objective_publication_validation::ObjectivePublicationValidationV1::from_checkpointed_run_start(record)
            .map_err(|_| Error::Run(AgentRunError::InvalidRunStart("checkpointed publication")))?;
        let record_digest = DurableRunStartJournal::run_record_digest(record)
            .map_err(|_| Error::Run(AgentRunError::InvalidRunStart("checkpointed record")))?;
        let mut bytes = CHECKPOINTED_BINDING_DOMAIN.to_vec();
        bytes.extend_from_slice(record_digest.as_array());
        let snapshot = &record.snapshot;
        Ok(Self {
            binding_digest: Digest32::of_bytes(&bytes),
            projection: crate::RunSnapshot {
                run_id: snapshot.run_id.to_string(),
                request_digest: record.admission.admitted_source_digest.to_string(),
                objective_digest: snapshot.objective_digest.to_string(),
                body_digest: record.runtime_body_digest.to_string(),
                artifact_set_digest: snapshot.artifact_set_digest.to_string(),
                authority_epoch: snapshot.authority_epoch,
                generation: snapshot.generation,
                fence_digest: snapshot.fence_digest.to_string(),
                deadline_ms: record.admission.deadline_unix_micros / 1_000,
            },
            observed_at_unix_micros: record.admission.observed_at_unix_micros,
            deadline_unix_micros: record.admission.deadline_unix_micros,
            checkpointed_binding: Some(record_digest),
        })
    }

    pub(crate) fn is_checkpointed(&self) -> bool {
        self.checkpointed_binding.is_some()
    }
}
