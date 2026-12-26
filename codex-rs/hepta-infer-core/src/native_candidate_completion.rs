//! Opt-in internal completion of one durably observed native candidate.
//! The owner copies the actual native source, including unknown token usage.
//! This port neither dispatches a model nor creates an ordinary request, an
//! immutable model manifest, a billing assertion, or an external permission.

use std::collections::BTreeMap;

use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;

use super::DurableInferenceControl;
use super::Error;
use super::native::NativeReservationState;
use super::native::NativeRunRecord;
use super::validate_digest;
use super::validate_identity;

pub(super) const JOURNAL_PREFIX: &str = "native-candidate-completion-v1|";
pub const MAX_NATIVE_CANDIDATE_BYTES_V1: usize = 16 * 1024;
const COMMIT_RESERVE_BYTES: u64 = 1024;

/// The trusted host owns the task/profile decision and validates completeness.
/// Native sources have no ordinary semantic_digest or immutable model manifest.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NativeCandidateBindingV1 {
    pub run_id: String,
    pub principal_id: String,
    pub session_id: u64,
    pub decision_version: u64,
    pub decision_digest: String,
    pub task_digest: String,
    pub profile_digest: String,
    pub source_request_id: String,
    pub source_revision: u64,
    pub output_digest: String,
}

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum NativeCandidatePhaseV1 {
    Prepared,
    Committed,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NativeCandidateRecordV1 {
    pub binding: NativeCandidateBindingV1,
    /// Exact historical owner record; None usage and service model identity
    /// retain their original meaning, including after a later source update.
    pub source: NativeRunRecord,
    pub preparation_digest: String,
    pub output_bytes: Vec<u8>,
    pub phase: NativeCandidatePhaseV1,
}

#[derive(Clone, Debug, Default)]
pub(super) struct NativeCandidateJournalV1 {
    pub(super) records: BTreeMap<String, NativeCandidateRecordV1>,
}

#[derive(Deserialize, Serialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
enum Event {
    Prepare {
        record: Box<NativeCandidateRecordV1>,
    },
    Commit {
        run_id: String,
        preparation_digest: String,
    },
}

impl DurableInferenceControl {
    /// Prepare exact bytes from this owner's successful native source. The
    /// host validates its current session/decision; no new effect is authorized.
    pub fn prepare_native_candidate(
        &mut self,
        binding: NativeCandidateBindingV1,
        output_bytes: Vec<u8>,
    ) -> Result<NativeCandidateRecordV1, Error> {
        self.require_native_candidate_writer()?;
        if output_bytes.len() > MAX_NATIVE_CANDIDATE_BYTES_V1 {
            return Err(Error::CapacityExceeded);
        }
        let source = self
            .native
            .records
            .get(&binding.source_request_id)
            .cloned()
            .ok_or(Error::RequestNotFound)?;
        let preparation_digest = preparation_digest(&binding, &source, &output_bytes)?;
        let record = NativeCandidateRecordV1 {
            binding,
            source,
            preparation_digest,
            output_bytes,
            phase: NativeCandidatePhaseV1::Prepared,
        };
        NativeCandidateJournalV1::validate(&record, &self.native.records)?;
        let run_id = record.binding.run_id.clone();
        if let Some(current) = self.native_candidate.records.get(&run_id) {
            return if current.binding == record.binding
                && current.source == record.source
                && current.output_bytes == record.output_bytes
                && current.preparation_digest == record.preparation_digest
            {
                Ok(current.clone())
            } else {
                Err(Error::Conflict)
            };
        }
        if self.native_candidate.records.len() >= self.capacity {
            return Err(Error::CapacityExceeded);
        }
        self.commit_native_candidate_event(
            &run_id,
            Event::Prepare {
                record: Box::new(record),
            },
        )
    }

    /// An uncommitted preparation requires the exact current source snapshot.
    /// Already committed identity is historical readback, never a new grant.
    pub fn commit_native_candidate(
        &mut self,
        run_id: &str,
        preparation_digest: &str,
    ) -> Result<NativeCandidateRecordV1, Error> {
        self.require_native_candidate_writer()?;
        let current = self
            .native_candidate
            .records
            .get(run_id)
            .ok_or(Error::RequestNotFound)?;
        if current.preparation_digest != preparation_digest {
            return Err(Error::Conflict);
        }
        if current.phase == NativeCandidatePhaseV1::Committed {
            return Ok(current.clone());
        }
        self.commit_native_candidate_event(
            run_id,
            Event::Commit {
                run_id: run_id.to_string(),
                preparation_digest: preparation_digest.to_string(),
            },
        )
    }

    /// Inspect the original source and exact prepared or committed bytes.
    pub fn native_candidate(&self, run_id: &str) -> Option<&NativeCandidateRecordV1> {
        self.native_candidate.records.get(run_id)
    }

    fn require_native_candidate_writer(&self) -> Result<(), Error> {
        if self.poisoned {
            return Err(Error::WriterUnavailable);
        }
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            if self.file.metadata()?.permissions().mode() & 0o077 != 0 {
                return Err(Error::InvalidIdentity(
                    "native candidate journal must be owner-only",
                ));
            }
        }
        Ok(())
    }

    fn commit_native_candidate_event(
        &mut self,
        run_id: &str,
        event: Event,
    ) -> Result<NativeCandidateRecordV1, Error> {
        let json = serde_json::to_string(&event)
            .map_err(|_| Error::CorruptJournal("native candidate event encode"))?;
        let encoded = format!("{JOURNAL_PREFIX}{json}\n");
        let mut next = self.native_candidate.clone();
        next.replay(&json, &self.native.records)?;
        if matches!(event, Event::Prepare { .. }) {
            let retained_reserve = self
                .required_append_bytes(/*next_bytes*/ 0, self.generation.reserved_bytes()?)?
                .checked_sub(self.native_candidate.pending_commit_bytes())
                .and_then(|bytes| bytes.checked_add(next.pending_commit_bytes()))
                .ok_or(Error::ArithmeticOverflow)?;
            let required = self
                .journal_bytes
                .checked_add(encoded.len() as u64)
                .and_then(|bytes| bytes.checked_add(retained_reserve))
                .and_then(|bytes| bytes.checked_add(2 * super::MAX_JOURNAL_LINE_BYTES as u64))
                .ok_or(Error::ArithmeticOverflow)?;
            if required > super::MAX_JOURNAL_BYTES {
                return Err(Error::CapacityExceeded);
            }
        }
        self.append_with_complete_liabilities(
            &encoded,
            self.capture.pending_response_bytes(),
            self.material.pending_completion_bytes(),
            self.generation.reserved_bytes()?,
            self.native.required_headroom_bytes()?,
            self.ordinary_reserved_bytes,
            self.neuron.pending_receipt_bytes(),
            self.neuron_dispatch.pending_completion_bytes(),
            self.features.pending_response_bytes(),
            self.local_candidate.pending_commit_bytes(),
            next.pending_commit_bytes(),
        )?;
        self.native_candidate = next;
        self.native_candidate
            .records
            .get(run_id)
            .cloned()
            .ok_or(Error::RequestNotFound)
    }
}

impl NativeCandidateJournalV1 {
    pub(super) fn pending_commit_bytes(&self) -> u64 {
        self.records
            .values()
            .filter(|record| record.phase == NativeCandidatePhaseV1::Prepared)
            .count() as u64
            * COMMIT_RESERVE_BYTES
    }

    pub(super) fn replay(
        &mut self,
        json: &str,
        sources: &BTreeMap<String, NativeRunRecord>,
    ) -> Result<(), Error> {
        let event = serde_json::from_str(json)
            .map_err(|_| Error::CorruptJournal("native candidate event decode"))?;
        match event {
            Event::Prepare { record } => {
                Self::validate(&record, sources)?;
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
                Self::validate(current, sources)?;
                if current.preparation_digest != preparation_digest {
                    return Err(Error::Conflict);
                }
                current.phase = NativeCandidatePhaseV1::Committed;
            }
        }
        Ok(())
    }

    fn validate(
        record: &NativeCandidateRecordV1,
        sources: &BTreeMap<String, NativeRunRecord>,
    ) -> Result<(), Error> {
        let b = &record.binding;
        for (value, label) in [
            (&b.run_id, "run"),
            (&b.principal_id, "principal"),
            (&b.source_request_id, "source request"),
        ] {
            validate_identity(value, label)?;
        }
        for (value, label) in [
            (&b.decision_digest, "decision"),
            (&b.task_digest, "task"),
            (&b.profile_digest, "profile"),
            (&b.output_digest, "output"),
            (&record.preparation_digest, "preparation"),
        ] {
            validate_digest(value, label)?;
        }
        if b.session_id == 0
            || b.decision_version == 0
            || b.source_revision == 0
            || record.phase != NativeCandidatePhaseV1::Prepared
            || record.output_bytes.len() > MAX_NATIVE_CANDIDATE_BYTES_V1
        {
            return Err(Error::InvalidTransition);
        }
        let source = sources
            .get(&b.source_request_id)
            .ok_or(Error::RequestNotFound)?;
        if source.revision != b.source_revision {
            return Err(Error::StaleRevision);
        }
        let observation = source
            .observation
            .as_ref()
            .ok_or(Error::TerminalObservationMissing)?;
        if source != &record.source
            || source.request.principal_id != b.principal_id
            || source.state != NativeReservationState::Released
            || source.dispatch.is_none()
            || source.turn_id.as_deref() != Some(observation.turn_id.as_str())
            || source.cancel_requested
            || source.pre_dispatch_stop.is_some()
            || source.dispatch_rejection.is_some()
            // The original completion port is for the direct plaintext native
            // path. Signed/protected/reconciled records retain their distinct
            // output policy and authority interfaces; a journal marker is not
            // an observed plaintext candidate.
            || source.execution_binding.is_some()
            || source.protected_output.is_some()
            || source.reconciliation.is_some()
            || source.retirement.is_some()
            || !observation.succeeded()
            || observation.output.as_bytes() != record.output_bytes.as_slice()
            || Digest32::of_bytes(&record.output_bytes).to_string() != b.output_digest
        {
            return Err(Error::AssignmentMismatch);
        }
        if preparation_digest(b, source, &record.output_bytes)? != record.preparation_digest {
            return Err(Error::Conflict);
        }
        Ok(())
    }
}

fn preparation_digest(
    binding: &NativeCandidateBindingV1,
    source: &NativeRunRecord,
    output_bytes: &[u8],
) -> Result<String, Error> {
    let binding = serde_json::to_vec(binding)
        .map_err(|_| Error::CorruptJournal("native candidate binding encode"))?;
    let source = serde_json::to_vec(source)
        .map_err(|_| Error::CorruptJournal("native candidate source encode"))?;
    Ok(Digest32::of_parts(&[
        b"hepta.native-candidate.prepare.v1\0",
        &binding,
        &source,
        output_bytes,
    ])
    .to_string())
}

#[cfg(test)]
#[path = "native_candidate_completion_tests.rs"]
mod tests;
