//! Preserve only observations actually carried by the legacy journal.
//! One observed-source checkpoint still represents exactly one legacy identity.
//! A historical record-only checkpoint cannot invent an output observation.

use std::collections::BTreeMap;

use serde::Deserialize;
use serde::Serialize;

use super::super::Error;
use super::super::generation_maintenance as maintenance;
use super::super::validate_observation;
use super::LocalCandidateJournalV1;
use super::RequestRecord;
use super::RequestState;
use super::TerminalObservation;

pub(in crate::durable_control) const SOURCE_CHECKPOINT_PREFIX: &str =
    "legacy-observed-source-checkpoint-v1|";

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct SourceCheckpoint {
    record: RequestRecord,
    observation: TerminalObservation,
}

impl LocalCandidateJournalV1 {
    pub(in crate::durable_control) fn append_source_checkpoint(
        &self,
        image: &mut Vec<u8>,
        record: &RequestRecord,
    ) -> Result<bool, Error> {
        let Some(observation) = self.observations.get(&record.request.request_id) else {
            return Ok(false);
        };
        validate_source_observation(record, observation)?;
        let source = SourceCheckpoint {
            record: record.clone(),
            observation: observation.clone(),
        };
        let json = serde_json::to_string(&source)
            .map_err(|_| Error::CorruptJournal("observed source checkpoint encode"))?;
        maintenance::push_image_line(image, SOURCE_CHECKPOINT_PREFIX, &json)?;
        Ok(true)
    }

    pub(in crate::durable_control) fn replay_source_checkpoint(
        &mut self,
        records: &mut BTreeMap<String, RequestRecord>,
        json: &str,
    ) -> Result<String, Error> {
        let source: SourceCheckpoint = serde_json::from_str(json)
            .map_err(|_| Error::CorruptJournal("observed source checkpoint decode"))?;
        validate_source_observation(&source.record, &source.observation)?;
        // The existing bounded legacy-state validator still owns revision,
        // transition, reservation and terminal-record validation. Its synthetic
        // validation events are never passed to observe_source.
        let record = serde_json::to_string(&source.record)
            .map_err(|_| Error::CorruptJournal("observed source record encode"))?;
        let request_id = maintenance::replay_legacy_checkpoint(records, &record)?;
        if self
            .observations
            .insert(request_id.clone(), source.observation)
            .is_some()
        {
            return Err(Error::CorruptJournal(
                "duplicate observed source checkpoint",
            ));
        }
        Ok(request_id)
    }
}

fn validate_source_observation(
    source: &RequestRecord,
    observation: &TerminalObservation,
) -> Result<(), Error> {
    validate_observation(observation)?;
    let reservation = source
        .reservation
        .as_ref()
        .ok_or(Error::ReservationMismatch)?;
    let assignment = source
        .assignment
        .as_ref()
        .ok_or(Error::AssignmentMismatch)?;
    let terminal_observed = source.state != RequestState::Indeterminate;
    if !matches!(
        source.state,
        RequestState::Completed
            | RequestState::Failed
            | RequestState::Cancelled
            | RequestState::Indeterminate
    ) || source.terminal_observation_digest.is_none()
        || observation.request_id != source.request.request_id
        || observation.reservation_id != reservation.reservation_id
        || observation.worker_id != assignment.worker_id
        || observation.worker_generation != assignment.worker_generation
        || observation.model_digest != source.request.model_digest
        || observation.payload_digest != source.request.payload_digest
        || observation.consumed_tokens != source.consumed_tokens
        || observation.usage_units != source.usage_units
        || observation.consumed_tokens > reservation.maximum_tokens
        || observation.terminal_observed != terminal_observed
        || observation.terminal_status != terminal_observed.then_some(source.state)
        || (source.state == RequestState::Completed && observation.output_digest.is_none())
        || (!terminal_observed && observation.output_digest.is_some())
    {
        return Err(Error::AssignmentMismatch);
    }
    Ok(())
}

impl LocalCandidateJournalV1 {
    /// Retain exact dependent events only after replay reproduces live state.
    /// The source checkpoints above preserve actual observations separately.
    pub(in crate::durable_control) fn checkpoint_history(
        &self,
        sources: &BTreeMap<String, RequestRecord>,
        journal: &[u8],
    ) -> Result<Vec<u8>, Error> {
        let mut replayed = Self {
            records: BTreeMap::new(),
            observations: self.observations.clone(),
        };
        let mut retained = Vec::new();
        for line in journal.split_inclusive(|byte| *byte == b'\n') {
            let content = line
                .strip_suffix(b"\n")
                .ok_or(Error::CorruptJournal("incomplete candidate history line"))?;
            let content = content.strip_suffix(b"\r").unwrap_or(content);
            let text = std::str::from_utf8(content)
                .map_err(|_| Error::CorruptJournal("candidate history utf8"))?;
            if let Some(json) = text.strip_prefix(super::JOURNAL_PREFIX) {
                replayed.replay(json, sources)?;
                retained.extend_from_slice(line);
            }
        }
        if replayed != *self {
            return Err(Error::CorruptJournal("candidate history state mismatch"));
        }
        Ok(retained)
    }
}
