//! Versioned F32 raw-output retention in the real inference-control journal.
//! This module never dispatches a model, grants authority, settles a reservation,
//! installs weights, or retries a producer. Raw bytes are separate from Q24 DTOs.
//! A committed record is historical: inspect_original also verifies current bytes.

use std::collections::BTreeMap;

use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;

use super::DurableInferenceControl;
use super::Error;
use super::RequestRecord;
use super::RequestState;
use super::validate_digest;
use super::validate_identity;

#[path = "f32_raw_sidecar.rs"]
mod sidecar;

pub(super) const JOURNAL_PREFIX: &str = "f32-raw-logits-v1|";
pub const F32_VOCAB_WORDS_V1: usize = 50_304;
pub const F32_LOGITS_BYTES_V1: usize = F32_VOCAB_WORDS_V1 * 4;
pub const MAX_F32_RAW_BYTES_V1: usize = 256 * 1024;
pub const MAX_F32_RAW_RECORDS_V1: usize = 128;
const MAX_EVENT_BYTES: usize = 16 * 1024;

/// All values are pinned claims until the actual execution owner authenticates
/// their producer. This binding has its own domain and is not a Q24 request.
/// The ordinary assigned request's payload_digest must equal binding_digest().
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct F32RawBindingV1 {
    pub request_id: String,
    pub f32_request_digest: String,
    pub model_manifest_digest: String,
    pub input_digest: String,
    pub body_manifest_digest: String,
    pub parent_head_digest: String,
    pub candidate_head_digest: String,
    pub field_digest: String,
    pub field_generation: u64,
    pub router_digest: String,
    pub head_kernel_digest: String,
    pub software_digest: String,
    pub source_freeze_digest: String,
}

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum F32RawProducerClaimV1 {
    Returned,
    Failed,
    Indeterminate,
}

/// Retained producer claims, not a verified physical terminal or native result.
/// Unknown costs remain None. Full-process costs are not inferred from these.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct F32RawObservationV1 {
    pub claim: F32RawProducerClaimV1,
    pub source_observation_digest: String,
    pub selected_head_digest: Option<String>,
    pub hidden_digest: Option<String>,
    pub terminal_reference_digest: Option<String>,
    pub cpu_us: Option<u64>,
    pub wall_us: Option<u64>,
    pub peak_rss_bytes: Option<u64>,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct F32RawWriteV1 {
    pub observation: F32RawObservationV1,
    pub returned_bytes: u32,
    pub returned_digest: String,
    pub observed_at_ms: u64,
    pub late_or_owner_no_longer_assigned: bool,
}

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum F32RawPhaseV1 {
    Admitted,
    Writing,
    Retained,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct F32RawRecordV1 {
    pub binding: F32RawBindingV1,
    pub binding_digest: String,
    pub ordinary_owner_digest: String,
    pub ordinary_revision_at_admission: u64,
    pub admitted_at_ms: u64,
    pub phase: F32RawPhaseV1,
    pub write: Option<F32RawWriteV1>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum F32RawFileStatusV1 {
    Missing,
    NoWritePlan,
    Exact,
    Partial,
    LengthMismatch,
    DigestMismatch,
}

/// Readback does not grant permission. Exact bytes with phase Writing still
/// leave finalization UNKNOWN; they are not silently committed by this reader.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct F32RawReadbackV1 {
    pub record: F32RawRecordV1,
    pub file_status: F32RawFileStatusV1,
    pub bytes: Option<Vec<u8>>,
    pub observed_digest: Option<String>,
}

impl F32RawReadbackV1 {
    pub fn complete_retention_verified(&self) -> bool {
        self.record.phase == F32RawPhaseV1::Retained
            && self.file_status == F32RawFileStatusV1::Exact
    }

    pub fn profile_shape_matches(&self) -> bool {
        self.complete_retention_verified()
            && self.bytes.as_ref().is_some_and(|bytes| bytes.len() == F32_LOGITS_BYTES_V1)
    }

    pub const fn execution_authorized(&self) -> bool {
        false
    }

    pub const fn native_validated(&self) -> bool {
        false
    }

    pub const fn redispatch_allowed(&self) -> bool {
        false
    }
}

#[derive(Clone, Debug, Default)]
pub(super) struct F32RawJournal {
    pub(super) records: BTreeMap<String, F32RawRecordV1>,
}

#[derive(Clone, Deserialize, Serialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
enum Event {
    Begin { record: F32RawRecordV1 },
    WriteStarted {
        request_id: String,
        binding_digest: String,
        write: F32RawWriteV1,
    },
    Retained { request_id: String, binding_digest: String },
}

pub fn f32_raw_binding_digest_v1(binding: &F32RawBindingV1) -> Result<String, Error> {
    validate_binding_fields(binding)?;
    let bytes = serde_json::to_vec(binding)
        .map_err(|_| Error::CorruptJournal("f32 raw binding encode"))?;
    if bytes.len() > 4096 {
        return Err(Error::CapacityExceeded);
    }
    Ok(Digest32::of_parts(&[b"hepta.inference.f32-raw.binding.v1\0", &bytes]).to_string())
}

impl DurableInferenceControl {
    /// Persist a unique retention intent under the actual ordinary Assigned
    /// request before any caller-side producer effect. This is not Final-use
    /// authorization. Every existing ID conflicts, including pending/unknown.
    pub fn begin_f32_raw_v1(
        &mut self,
        now_ms: u64,
        binding: F32RawBindingV1,
    ) -> Result<F32RawRecordV1, Error> {
        self.require_f32_raw_writer()?;
        sidecar::require_platform()?;
        let digest = f32_raw_binding_digest_v1(&binding)?;
        let owner = self.records.get(&binding.request_id).ok_or(Error::RequestNotFound)?;
        validate_owner_binding(&binding, &digest, owner)?;
        require_admission_time(now_ms, owner)?;
        if self.f32_raw.records.len() >= self.capacity
            || self.f32_raw.records.len() >= MAX_F32_RAW_RECORDS_V1
        {
            return Err(Error::CapacityExceeded);
        }
        if self.f32_raw.records.contains_key(&binding.request_id)
            || self.neuron.records.contains_key(&binding.request_id)
        {
            return Err(Error::Conflict);
        }
        let record = F32RawRecordV1 {
            binding,
            binding_digest: digest,
            ordinary_owner_digest: ordinary_owner_digest(owner)?,
            ordinary_revision_at_admission: owner.revision,
            admitted_at_ms: now_ms,
            phase: F32RawPhaseV1::Admitted,
            write: None,
        };
        self.commit_f32_raw(Event::Begin { record: record.clone() })?;
        #[cfg(all(test, unix))]
        tests::pause_at("after_intent");
        Ok(record)
    }

    /// Keep every byte supplied within the fixed 256-KiB cap, including wrong
    /// shape, nonfinite raw words, failed and indeterminate producer claims.
    /// The write plan is durable before create_new. Any later failure fences
    /// this owner; partial files remain untouched. Re-entry never rewrites them.
    pub fn retain_f32_raw_v1(
        &mut self,
        now_ms: u64,
        binding: &F32RawBindingV1,
        observation: F32RawObservationV1,
        bytes: &[u8],
    ) -> Result<F32RawReadbackV1, Error> {
        self.require_f32_raw_writer()?;
        if bytes.len() > MAX_F32_RAW_BYTES_V1 {
            return Err(Error::CapacityExceeded);
        }
        validate_observation(&observation, binding)?;
        let record = self.f32_raw_record_v1(binding)?.ok_or(Error::RequestNotFound)?.clone();
        if record.phase != F32RawPhaseV1::Admitted {
            return Err(Error::Conflict);
        }
        if now_ms < record.admitted_at_ms {
            return Err(Error::InvalidTime);
        }
        let owner = self.records.get(&binding.request_id).ok_or(Error::RequestNotFound)?;
        let reservation = owner.reservation.as_ref().ok_or(Error::ReservationMismatch)?;
        let write = F32RawWriteV1 {
            observation,
            returned_bytes: u32::try_from(bytes.len()).map_err(|_| Error::CapacityExceeded)?,
            returned_digest: Digest32::of_bytes(bytes).to_string(),
            observed_at_ms: now_ms,
            late_or_owner_no_longer_assigned: owner.state != RequestState::Assigned
                || now_ms >= owner.request.deadline_ms
                || now_ms >= reservation.valid_until_ms,
        };
        self.commit_f32_raw(Event::WriteStarted {
            request_id: binding.request_id.clone(),
            binding_digest: record.binding_digest.clone(),
            write: write.clone(),
        })?;
        let result = sidecar::write_once(
            &self.path, &self.file, &record.binding_digest, bytes,
        );
        if let Err(error) = result {
            self.poisoned = true;
            return Err(error);
        }
        #[cfg(all(test, unix))]
        tests::pause_at("after_raw_sync");
        self.commit_f32_raw(Event::Retained {
            request_id: binding.request_id.clone(),
            binding_digest: record.binding_digest,
        })?;
        #[cfg(all(test, unix))]
        tests::pause_at("after_commit");
        self.inspect_f32_raw_original_v1(binding)
    }

    /// Original durable metadata only. A historical Retained marker alone does
    /// not revalidate the file; use inspect_f32_raw_original_v1 for raw bytes.
    pub fn f32_raw_record_v1(
        &self,
        binding: &F32RawBindingV1,
    ) -> Result<Option<&F32RawRecordV1>, Error> {
        self.require_f32_raw_writer()?;
        let digest = f32_raw_binding_digest_v1(binding)?;
        let Some(record) = self.f32_raw.records.get(&binding.request_id) else {
            return Ok(None);
        };
        if record.binding != *binding || record.binding_digest != digest {
            return Err(Error::Conflict);
        }
        let owner = self.records.get(&binding.request_id).ok_or(Error::RequestNotFound)?;
        validate_owner_binding(binding, &digest, owner)?;
        if record.ordinary_owner_digest != ordinary_owner_digest(owner)? {
            return Err(Error::Conflict);
        }
        Ok(Some(record))
    }

    /// Bounded read-only recovery of the original file. No rewrite, fsync,
    /// completion append, producer callback, new admission, or deletion occurs.
    pub fn inspect_f32_raw_original_v1(
        &self,
        binding: &F32RawBindingV1,
    ) -> Result<F32RawReadbackV1, Error> {
        let record = self.f32_raw_record_v1(binding)?.ok_or(Error::RequestNotFound)?.clone();
        let bytes = sidecar::read_original(&self.path, &self.file, &record.binding_digest)?;
        let observed_digest = bytes.as_ref().map(|raw| Digest32::of_bytes(raw).to_string());
        let file_status = match (&record.write, &bytes) {
            (_, None) => F32RawFileStatusV1::Missing,
            (None, Some(_)) => F32RawFileStatusV1::NoWritePlan,
            (Some(plan), Some(raw)) if raw.len() < plan.returned_bytes as usize => {
                F32RawFileStatusV1::Partial
            }
            (Some(plan), Some(raw)) if raw.len() != plan.returned_bytes as usize => {
                F32RawFileStatusV1::LengthMismatch
            }
            (Some(plan), Some(_)) if observed_digest.as_ref() != Some(&plan.returned_digest) => {
                F32RawFileStatusV1::DigestMismatch
            }
            (Some(_), Some(_)) => F32RawFileStatusV1::Exact,
        };
        Ok(F32RawReadbackV1 { record, file_status, bytes, observed_digest })
    }

    fn require_f32_raw_writer(&self) -> Result<(), Error> {
        if self.poisoned {
            return Err(Error::WriterUnavailable);
        }
        #[cfg(unix)]
        {
            use std::os::unix::fs::MetadataExt;
            let descriptor = self.file.metadata()?;
            let path = std::fs::symlink_metadata(&self.path)?;
            if !descriptor.file_type().is_file() || !path.file_type().is_file()
                || descriptor.mode() & 0o077 != 0 || path.mode() & 0o077 != 0
                || descriptor.nlink() != 1 || path.nlink() != 1
                || descriptor.dev() != path.dev() || descriptor.ino() != path.ino()
            {
                return Err(Error::InvalidIdentity("f32 raw journal path/owner-only/type/link"));
            }
        }
        Ok(())
    }

    fn commit_f32_raw(&mut self, event: Event) -> Result<(), Error> {
        let encoded = format!(
            "{JOURNAL_PREFIX}{}\n",
            serde_json::to_string(&event).map_err(|_| Error::CorruptJournal("f32 raw encode"))?
        );
        if encoded.len() > MAX_EVENT_BYTES {
            return Err(Error::CapacityExceeded);
        }
        let mut next = self.f32_raw.clone();
        next.apply(event, &self.records)?;
        let other_reserved = self.capture.pending_response_bytes()
            .checked_add(self.neuron.pending_receipt_bytes())
            .ok_or(Error::ArithmeticOverflow)?;
        self.append_with_reserved_bytes_and_f32(
            &encoded, other_reserved, next.pending_record_bytes(),
        )?;
        self.f32_raw = next;
        Ok(())
    }
}

impl F32RawJournal {
    pub(super) fn pending_record_bytes(&self) -> u64 {
        self.records.values().map(|record| match record.phase {
            F32RawPhaseV1::Admitted => 2 * MAX_EVENT_BYTES as u64,
            F32RawPhaseV1::Writing => MAX_EVENT_BYTES as u64,
            F32RawPhaseV1::Retained => 0,
        }).sum()
    }

    pub(super) fn replay(
        &mut self, json: &str, owners: &BTreeMap<String, RequestRecord>,
    ) -> Result<(), Error> {
        if json.len() > MAX_EVENT_BYTES - JOURNAL_PREFIX.len() - 1 {
            return Err(Error::CapacityExceeded);
        }
        let event = serde_json::from_str(json)
            .map_err(|_| Error::CorruptJournal("f32 raw decode"))?;
        self.apply(event, owners)
    }

    fn apply(&mut self, event: Event, owners: &BTreeMap<String, RequestRecord>) -> Result<(), Error> {
        match event {
            Event::Begin { record } => {
                let id = &record.binding.request_id;
                let owner = owners.get(id).ok_or(Error::RequestNotFound)?;
                let digest = f32_raw_binding_digest_v1(&record.binding)?;
                validate_owner_binding(&record.binding, &digest, owner)?;
                require_admission_time(record.admitted_at_ms, owner)?;
                if record.binding_digest != digest || record.phase != F32RawPhaseV1::Admitted
                    || record.write.is_some() || record.ordinary_revision_at_admission != owner.revision
                    || record.ordinary_owner_digest != ordinary_owner_digest(owner)?
                    || self.records.contains_key(id)
                {
                    return Err(Error::Conflict);
                }
                if self.records.len() >= MAX_F32_RAW_RECORDS_V1 {
                    return Err(Error::CapacityExceeded);
                }
                self.records.insert(id.clone(), record);
            }
            Event::WriteStarted { request_id, binding_digest, write } => {
                let record = self.records.get_mut(&request_id).ok_or(Error::RequestNotFound)?;
                let owner = owners.get(&request_id).ok_or(Error::RequestNotFound)?;
                validate_owner_binding(&record.binding, &binding_digest, owner)?;
                validate_observation(&write.observation, &record.binding)?;
                validate_digest(&write.returned_digest, "f32 raw payload")?;
                let reservation = owner.reservation.as_ref().ok_or(Error::ReservationMismatch)?;
                let late = owner.state != RequestState::Assigned
                    || write.observed_at_ms >= owner.request.deadline_ms
                    || write.observed_at_ms >= reservation.valid_until_ms;
                if record.phase != F32RawPhaseV1::Admitted || record.write.is_some()
                    || record.binding_digest != binding_digest
                    || record.ordinary_owner_digest != ordinary_owner_digest(owner)?
                    || write.returned_bytes as usize > MAX_F32_RAW_BYTES_V1
                    || write.observed_at_ms < record.admitted_at_ms
                    || write.late_or_owner_no_longer_assigned != late
                {
                    return Err(Error::Conflict);
                }
                record.write = Some(write);
                record.phase = F32RawPhaseV1::Writing;
            }
            Event::Retained { request_id, binding_digest } => {
                let record = self.records.get_mut(&request_id).ok_or(Error::RequestNotFound)?;
                let owner = owners.get(&request_id).ok_or(Error::RequestNotFound)?;
                validate_owner_binding(&record.binding, &binding_digest, owner)?;
                if record.phase != F32RawPhaseV1::Writing || record.write.is_none()
                    || record.binding_digest != binding_digest
                    || record.ordinary_owner_digest != ordinary_owner_digest(owner)?
                {
                    return Err(Error::Conflict);
                }
                record.phase = F32RawPhaseV1::Retained;
            }
        }
        Ok(())
    }
}

fn validate_binding_fields(binding: &F32RawBindingV1) -> Result<(), Error> {
    validate_identity(&binding.request_id, "f32 raw request")?;
    if binding.field_generation == 0 {
        return Err(Error::InvalidIdentity("f32 raw generation"));
    }
    for digest in [
        &binding.f32_request_digest, &binding.model_manifest_digest, &binding.input_digest,
        &binding.body_manifest_digest, &binding.parent_head_digest, &binding.candidate_head_digest,
        &binding.field_digest, &binding.router_digest, &binding.head_kernel_digest,
        &binding.software_digest, &binding.source_freeze_digest,
    ] {
        validate_digest(digest, "f32 raw binding")?;
    }
    Ok(())
}

fn validate_owner_binding(
    binding: &F32RawBindingV1, digest: &str, owner: &RequestRecord,
) -> Result<(), Error> {
    if owner.request.request_id != binding.request_id || owner.request.payload_digest != digest
        || owner.request.model_digest != binding.model_manifest_digest
        || owner.reservation.is_none() || owner.assignment.is_none()
    {
        return Err(Error::Conflict);
    }
    Ok(())
}

fn require_admission_time(now_ms: u64, owner: &RequestRecord) -> Result<(), Error> {
    if owner.state != RequestState::Assigned || now_ms >= owner.request.deadline_ms
        || owner.reservation.as_ref().is_none_or(|r| now_ms >= r.valid_until_ms)
    {
        return Err(Error::InvalidTransition);
    }
    Ok(())
}

fn ordinary_owner_digest(owner: &RequestRecord) -> Result<String, Error> {
    let r = owner.reservation.as_ref().ok_or(Error::ReservationMismatch)?;
    let a = owner.assignment.as_ref().ok_or(Error::AssignmentMismatch)?;
    let bytes = serde_json::to_vec(&(
        &owner.request.request_id, &owner.request.principal_id, &owner.request.model_digest,
        &owner.request.payload_digest, owner.request.maximum_tokens, owner.request.deadline_ms,
        &owner.request.semantic_digest,
        (&r.reservation_id, r.quota_units, r.maximum_tokens, r.authority_epoch, r.valid_until_ms),
        (&a.worker_id, a.worker_generation, &a.assignment_digest),
    )).map_err(|_| Error::CorruptJournal("f32 raw ordinary binding"))?;
    Ok(Digest32::of_parts(&[b"hepta.inference.f32-raw.ordinary.v1\0", &bytes]).to_string())
}

fn validate_observation(
    observation: &F32RawObservationV1, binding: &F32RawBindingV1,
) -> Result<(), Error> {
    validate_digest(&observation.source_observation_digest, "f32 raw observation")?;
    if let Some(selected) = &observation.selected_head_digest {
        validate_digest(selected, "f32 raw selected head")?;
        if selected != &binding.parent_head_digest && selected != &binding.candidate_head_digest {
            return Err(Error::Conflict);
        }
    }
    for digest in [&observation.hidden_digest, &observation.terminal_reference_digest].into_iter().flatten() {
        validate_digest(digest, "f32 raw observation reference")?;
    }
    Ok(())
}

#[cfg(all(test, unix))]
#[path = "f32_raw_journal_tests.rs"]
mod tests;
