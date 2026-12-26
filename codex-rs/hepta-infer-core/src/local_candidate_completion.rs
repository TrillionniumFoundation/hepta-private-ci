//! Opt-in internal completion of bytes from a durably settled model request.
//! This is not external publication, a permission, or a model dispatch. The
//! trusted host binds its task/profile decision; the existing owner checks the
//! prior principal, model, assignment and exact observed output. Prepared bytes
//! and their commit share the owner's file, lock and fail-closed replay.

use std::collections::BTreeMap;

use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;

use super::DurableInferenceControl;
use super::Error;
use super::RequestRecord;
use super::RequestState;
use super::TerminalObservation;
use super::validate_digest;
use super::validate_identity;

pub(super) const JOURNAL_PREFIX: &str = "local-candidate-completion-v1|";
pub const MAX_LOCAL_CANDIDATE_BYTES_V1: usize = 16 * 1024;
const COMMIT_RESERVE_BYTES: u64 = 1024;

#[path = "local_candidate_checkpoint.rs"]
mod checkpoint;
pub(super) use checkpoint::SOURCE_CHECKPOINT_PREFIX;

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct LocalCandidateBindingV1 {
    pub run_id: String,
    pub principal_id: String,
    pub session_id: u64,
    pub decision_version: u64,
    pub decision_digest: String,
    pub task_digest: String,
    pub profile_digest: String,
    pub model_digest: String,
    pub model_manifest_digest: String,
    pub worker_id: String,
    pub worker_generation: u64,
    pub source_request_id: String,
    pub source_reservation_id: String,
    pub source_payload_digest: String,
    pub source_revision: u64,
    pub source_observation_digest: String,
    /// Previously observed model usage, not additional completion IO usage.
    pub source_consumed_tokens: u32,
    pub source_usage_units: u64,
    pub output_digest: String,
}

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum LocalCandidatePhaseV1 {
    Prepared,
    Committed,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct LocalCandidateRecordV1 {
    pub binding: LocalCandidateBindingV1,
    pub preparation_digest: String,
    pub output_bytes: Vec<u8>,
    pub phase: LocalCandidatePhaseV1,
}

#[derive(Clone, Debug, Default, Eq, PartialEq)]
pub(super) struct LocalCandidateJournalV1 {
    pub(super) records: BTreeMap<String, LocalCandidateRecordV1>,
    observations: BTreeMap<String, TerminalObservation>,
}

#[derive(Deserialize, Serialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
enum Event {
    Prepare {
        record: Box<LocalCandidateRecordV1>,
    },
    Commit {
        run_id: String,
        preparation_digest: String,
    },
}

impl DurableInferenceControl {
    /// The host must already own this run and validate candidate completeness.
    /// For this opt-in port the source request's semantic_digest is the task
    /// digest. No caller-provided authorization flag can replace its settlement.
    pub fn prepare_local_candidate(
        &mut self,
        binding: LocalCandidateBindingV1,
        output_bytes: Vec<u8>,
    ) -> Result<LocalCandidateRecordV1, Error> {
        if self.poisoned {
            return Err(Error::WriterUnavailable);
        }
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            if self.file.metadata()?.permissions().mode() & 0o077 != 0 {
                return Err(Error::InvalidIdentity(
                    "local candidate journal must be owner-only",
                ));
            }
        }
        if output_bytes.len() > MAX_LOCAL_CANDIDATE_BYTES_V1 {
            return Err(Error::CapacityExceeded);
        }
        let encoded_binding = serde_json::to_vec(&binding)
            .map_err(|_| Error::CorruptJournal("local candidate binding encode"))?;
        let preparation_digest = Digest32::of_parts(&[
            b"hepta.local-candidate.prepare.v1\0",
            &encoded_binding,
            &output_bytes,
        ])
        .to_string();
        let record = LocalCandidateRecordV1 {
            binding,
            preparation_digest,
            output_bytes,
            phase: LocalCandidatePhaseV1::Prepared,
        };
        self.local_candidate.validate(&record, &self.records)?;
        let run_id = record.binding.run_id.clone();
        if let Some(current) = self.local_candidate.records.get(&run_id) {
            return if current.binding == record.binding
                && current.output_bytes == record.output_bytes
                && current.preparation_digest == record.preparation_digest
            {
                Ok(current.clone())
            } else {
                Err(Error::Conflict)
            };
        }
        if self.local_candidate.records.len() >= self.capacity {
            return Err(Error::CapacityExceeded);
        }
        self.commit_local_event(
            &run_id,
            Event::Prepare {
                record: Box::new(record),
            },
        )
    }

    /// Recovery may finish this exact prepared decision or return an already
    /// committed receipt. This never loads a model or synthesizes an output.
    pub fn commit_local_candidate(
        &mut self,
        run_id: &str,
        preparation_digest: &str,
    ) -> Result<LocalCandidateRecordV1, Error> {
        if self.poisoned {
            return Err(Error::WriterUnavailable);
        }
        let current = self
            .local_candidate
            .records
            .get(run_id)
            .ok_or(Error::RequestNotFound)?;
        if current.preparation_digest != preparation_digest {
            return Err(Error::Conflict);
        }
        if current.phase == LocalCandidatePhaseV1::Committed {
            return Ok(current.clone());
        }
        self.commit_local_event(
            run_id,
            Event::Commit {
                run_id: run_id.to_string(),
                preparation_digest: preparation_digest.to_string(),
            },
        )
    }

    /// A cold owner can inspect prepared versus committed state and exact bytes.
    pub fn local_candidate(&self, run_id: &str) -> Option<&LocalCandidateRecordV1> {
        self.local_candidate.records.get(run_id)
    }

    fn commit_local_event(
        &mut self,
        run_id: &str,
        event: Event,
    ) -> Result<LocalCandidateRecordV1, Error> {
        let json = serde_json::to_string(&event)
            .map_err(|_| Error::CorruptJournal("local candidate event encode"))?;
        let mut next = self.local_candidate.clone();
        next.replay(&json, &self.records)?;
        if matches!(event, Event::Prepare { .. }) {
            let retained_reserve = self
                .required_append_bytes(/*next_bytes*/ 0, self.generation.reserved_bytes()?)?
                .checked_sub(self.local_candidate.pending_commit_bytes())
                .and_then(|bytes| bytes.checked_add(next.pending_commit_bytes()))
                .ok_or(Error::ArithmeticOverflow)?;
            // Preserve the existing native dispatch/output headroom as capture
            // preparation does; also reserve every outstanding completion.
            let required = self
                .journal_bytes
                .checked_add((JOURNAL_PREFIX.len() + json.len() + 1) as u64)
                .and_then(|bytes| bytes.checked_add(retained_reserve))
                .and_then(|bytes| bytes.checked_add(2 * super::MAX_JOURNAL_LINE_BYTES as u64))
                .ok_or(Error::ArithmeticOverflow)?;
            if required > super::MAX_JOURNAL_BYTES {
                return Err(Error::CapacityExceeded);
            }
        }
        self.append_with_complete_liabilities(
            &format!("{JOURNAL_PREFIX}{json}\n"),
            self.capture.pending_response_bytes(),
            self.material.pending_completion_bytes(),
            self.generation.reserved_bytes()?,
            self.native.required_headroom_bytes()?,
            self.ordinary_reserved_bytes,
            self.neuron.pending_receipt_bytes(),
            self.neuron_dispatch.pending_completion_bytes(),
            self.features.pending_response_bytes(),
            next.pending_commit_bytes(),
            self.native_candidate.pending_commit_bytes(),
        )?;
        self.local_candidate = next;
        self.local_candidate
            .records
            .get(run_id)
            .cloned()
            .ok_or(Error::RequestNotFound)
    }
}

impl LocalCandidateJournalV1 {
    pub(super) fn observe_source(&mut self, event: &super::Event) {
        if let super::Event::Settle {
            request_id,
            observation,
            ..
        } = event
        {
            self.observations
                .insert(request_id.clone(), observation.clone());
        }
    }

    pub(super) fn pending_commit_bytes(&self) -> u64 {
        self.records
            .values()
            .filter(|record| record.phase == LocalCandidatePhaseV1::Prepared)
            .count() as u64
            * COMMIT_RESERVE_BYTES
    }

    pub(super) fn replay(
        &mut self,
        json: &str,
        sources: &BTreeMap<String, RequestRecord>,
    ) -> Result<(), Error> {
        let event = serde_json::from_str(json)
            .map_err(|_| Error::CorruptJournal("local candidate event decode"))?;
        match event {
            Event::Prepare { record } => {
                self.validate(&record, sources)?;
                if self.records.contains_key(&record.binding.run_id) {
                    return Err(Error::Conflict);
                }
                self.records.insert(record.binding.run_id.clone(), *record);
            }
            Event::Commit {
                run_id,
                preparation_digest,
            } => {
                let current = self
                    .records
                    .get_mut(&run_id)
                    .ok_or(Error::RequestNotFound)?;
                if current.phase != LocalCandidatePhaseV1::Prepared
                    || current.preparation_digest != preparation_digest
                {
                    return Err(Error::Conflict);
                }
                current.phase = LocalCandidatePhaseV1::Committed;
            }
        }
        Ok(())
    }

    fn validate(
        &self,
        record: &LocalCandidateRecordV1,
        sources: &BTreeMap<String, RequestRecord>,
    ) -> Result<(), Error> {
        let b = &record.binding;
        for (value, label) in [
            (&b.run_id, "run"),
            (&b.principal_id, "principal"),
            (&b.worker_id, "worker"),
            (&b.source_request_id, "source request"),
            (&b.source_reservation_id, "source reservation"),
        ] {
            validate_identity(value, label)?;
        }
        for (value, label) in [
            (&b.decision_digest, "decision"),
            (&b.task_digest, "task"),
            (&b.profile_digest, "profile"),
            (&b.model_digest, "model"),
            (&b.model_manifest_digest, "model manifest"),
            (&b.source_observation_digest, "source observation"),
            (&b.source_payload_digest, "source payload"),
            (&b.output_digest, "output"),
            (&record.preparation_digest, "preparation"),
        ] {
            validate_digest(value, label)?;
        }
        if b.session_id == 0
            || b.decision_version == 0
            || b.worker_generation == 0
            || record.phase != LocalCandidatePhaseV1::Prepared
            || record.output_bytes.len() > MAX_LOCAL_CANDIDATE_BYTES_V1
        {
            return Err(Error::InvalidTransition);
        }
        let source = sources
            .get(&b.source_request_id)
            .ok_or(Error::RequestNotFound)?;
        let observation = self
            .observations
            .get(&b.source_request_id)
            .ok_or(Error::TerminalObservationMissing)?;
        let assignment = source
            .assignment
            .as_ref()
            .ok_or(Error::AssignmentMismatch)?;
        let reservation = source
            .reservation
            .as_ref()
            .ok_or(Error::ReservationMismatch)?;
        if source.state != RequestState::Completed
            || source.revision != b.source_revision
            || source.request.principal_id != b.principal_id
            || source.request.semantic_digest != b.task_digest
            || source.request.model_digest != b.model_digest
            || source.terminal_observation_digest.as_deref()
                != Some(b.source_observation_digest.as_str())
            || observation.request_id != b.source_request_id
            || observation.reservation_id != reservation.reservation_id
            || observation.reservation_id != b.source_reservation_id
            || observation.worker_id != assignment.worker_id
            || observation.worker_id != b.worker_id
            || observation.worker_generation != assignment.worker_generation
            || observation.worker_generation != b.worker_generation
            || observation.model_digest != b.model_digest
            || observation.payload_digest != source.request.payload_digest
            || observation.payload_digest != b.source_payload_digest
            || observation.consumed_tokens != b.source_consumed_tokens
            || observation.usage_units != b.source_usage_units
            || source.consumed_tokens != b.source_consumed_tokens
            || source.usage_units != b.source_usage_units
            || observation.consumed_tokens > reservation.maximum_tokens
            || !observation.terminal_observed
            || observation.terminal_status != Some(RequestState::Completed)
            || observation.output_digest.as_deref() != Some(b.output_digest.as_str())
            || Digest32::of_bytes(&record.output_bytes).to_string() != b.output_digest
        {
            return Err(Error::AssignmentMismatch);
        }
        let binding = serde_json::to_vec(b)
            .map_err(|_| Error::CorruptJournal("local candidate binding encode"))?;
        if Digest32::of_parts(&[
            b"hepta.local-candidate.prepare.v1\0",
            &binding,
            &record.output_bytes,
        ])
        .to_string()
            != record.preparation_digest
        {
            return Err(Error::Conflict);
        }
        Ok(())
    }
}

#[cfg(test)]
#[path = "local_candidate_completion_tests.rs"]
mod tests;
