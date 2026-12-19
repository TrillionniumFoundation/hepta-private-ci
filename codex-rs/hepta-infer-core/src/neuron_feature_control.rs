//! Bounded feature observations in the existing control owner's journal.
//! A fresh local permit is dispatch classification, not a lease or Final-use
//! grant. The host still validates its independent authority before contact.
//! Feature observations never invent token usage or settle a legacy reservation.

use std::collections::BTreeMap;
use std::sync::Arc;

use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;

use super::Assignment;
use super::DurableInferenceControl;
use super::Error;
use super::Event as ControlEvent;
use super::InferenceRequest;
use super::RequestRecord;
use super::RequestState;
use super::Reservation;
use crate::NeuronFeatureReceiptV1;
use crate::NeuronFeatureRequestV1;
use crate::NeuronFeatureRequestViewV1;
use crate::NeuronModelRuntimeTupleV1;
use crate::neuron_feature_request_digest_v1;
use crate::verify_neuron_feature_receipt_v1;

#[path = "neuron_feature_control_wire.rs"]
mod wire;

pub(super) const JOURNAL_PREFIX: &str = "neuron-feature-v1|";
const MAX_EVENT_BYTES: usize = 64 * 1024;
const RESPONSE_RESERVE_BYTES: u64 = (MAX_EVENT_BYTES + 32) as u64;

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NeuronFeatureBindingV1 {
    pub request: InferenceRequest,
    pub reservation: Reservation,
    pub assignment: Assignment,
    pub revision: u64,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NeuronFeatureRecordV1 {
    pub request: NeuronFeatureRequestV1,
    pub runtime_tuple: NeuronModelRuntimeTupleV1,
    pub binding: NeuronFeatureBindingV1,
    /// Permanent intent, independent of a later physical success observation.
    pub cancelled: bool,
    /// Original control observation, including actual usage on failure/cancel.
    pub receipt: Option<NeuronFeatureReceiptV1>,
}

/// Only the original successful Begin produces this non-cloneable local token.
/// Reopen and readback cannot reconstruct it. Consuming it does not grant use.
pub struct NeuronFeaturePermitV1 {
    request_id: String,
    admission_digest: Digest32,
    owner_session: Arc<()>,
}

impl std::fmt::Debug for NeuronFeaturePermitV1 {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        formatter.write_str("NeuronFeaturePermitV1([LOCAL ONLY])")
    }
}

#[derive(Debug)]
pub enum NeuronFeatureBeginV1 {
    Fresh(NeuronFeaturePermitV1),
    Existing(NeuronFeatureRecordV1),
}

#[derive(Clone, Debug, Default)]
pub(super) struct NeuronFeatureJournalV1 {
    records: BTreeMap<String, NeuronFeatureRecordV1>,
    session: Arc<()>,
}

#[derive(Deserialize, Serialize)]
#[serde(tag = "event", rename_all = "snake_case", deny_unknown_fields)]
enum Event {
    Begin { admission: wire::Admission },
    Observe { request_id: String, receipt: wire::Receipt },
}

impl DurableInferenceControl {
    /// Persist the complete request before any physical effect. Existing rows
    /// return observations/pending only, even after restart or deadline expiry.
    pub fn begin_neuron_feature(
        &mut self,
        now_ms: u64,
        request: NeuronFeatureRequestV1,
        runtime_tuple: NeuronModelRuntimeTupleV1,
    ) -> Result<NeuronFeatureBeginV1, Error> {
        self.require_feature_owner()?;
        let id = request.request_id.as_str().to_string();
        if let Some(existing) = self.neuron_feature_record(&id)? {
            return if existing.request == request && existing.runtime_tuple == runtime_tuple {
                Ok(NeuronFeatureBeginV1::Existing(existing.clone()))
            } else {
                Err(Error::Conflict)
            };
        }
        let current = self.records.get(&id).ok_or(Error::RequestNotFound)?;
        if current.state != RequestState::Assigned {
            return Err(Error::InvalidTransition);
        }
        let binding = NeuronFeatureBindingV1 {
            request: current.request.clone(),
            reservation: current.reservation.clone().ok_or(Error::ReservationMismatch)?,
            assignment: current.assignment.clone().ok_or(Error::AssignmentMismatch)?,
            revision: current.revision,
        };
        if now_ms == 0
            || now_ms >= binding.request.deadline_ms
            || now_ms >= binding.reservation.valid_until_ms
        {
            return Err(Error::InvalidTime);
        }
        let record = NeuronFeatureRecordV1 {
            request, runtime_tuple, binding, cancelled: false, receipt: None,
        };
        validate_admission(&record, current)?;
        if self.feature.len() >= self.capacity {
            return Err(Error::CapacityExceeded);
        }
        let admission = wire::Admission::from(&record);
        let admission_digest = admission_digest(&record)?;
        let encoded = encode(&Event::Begin { admission })?;
        let pending = self.feature.pending_response_bytes()
            .checked_add(RESPONSE_RESERVE_BYTES).ok_or(Error::ArithmeticOverflow)?;
        self.append_with_pending_budgets(
            &encoded, self.capture.pending_response_bytes(), pending,
        )?;
        self.feature.records.insert(id.clone(), record);
        Ok(NeuronFeatureBeginV1::Fresh(NeuronFeaturePermitV1 {
            request_id: id, admission_digest,
            owner_session: Arc::clone(&self.feature.session),
        }))
    }

    /// Save observed bytes before returning success. Cancellation remains set;
    /// callers must not authorize success using a cancelled record. Token usage
    /// is absent from this contract: the generic reservation stays under its
    /// original owner and can only settle from a separate real usage observation.
    pub fn record_neuron_feature(
        &mut self,
        permit: NeuronFeaturePermitV1,
        receipt: NeuronFeatureReceiptV1,
    ) -> Result<NeuronFeatureRecordV1, Error> {
        self.require_feature_owner()?;
        if !Arc::ptr_eq(&permit.owner_session, &self.feature.session) {
            return Err(Error::Conflict);
        }
        let current = self.neuron_feature_record(&permit.request_id)?
            .ok_or(Error::RequestNotFound)?;
        if admission_digest(current)? != permit.admission_digest || current.receipt.is_some() {
            return Err(Error::Conflict);
        }
        validate_receipt(current, &receipt)?;
        let mut next = current.clone();
        next.receipt = Some(receipt.clone());
        let encoded = encode(&Event::Observe {
            request_id: permit.request_id.clone(), receipt: wire::Receipt::from(&receipt),
        })?;
        let pending = self.feature.pending_response_bytes()
            .checked_sub(RESPONSE_RESERVE_BYTES).ok_or(Error::ArithmeticOverflow)?;
        self.append_with_pending_budgets(
            &encoded, self.capture.pending_response_bytes(), pending,
        )?;
        self.feature.records.insert(permit.request_id, next.clone());
        Ok(next)
    }

    /// Read only: no reserve, dispatch, settlement, repair, or new measurement.
    /// An uncertain writer is unavailable until explicit owner reopen.
    pub fn neuron_feature_record(
        &self,
        request_id: &str,
    ) -> Result<Option<&NeuronFeatureRecordV1>, Error> {
        self.require_feature_owner()?;
        super::validate_identity(request_id, "feature request")?;
        let Some(record) = self.feature.records.get(request_id) else { return Ok(None) };
        let current = self.records.get(request_id).ok_or(Error::RequestNotFound)?;
        validate_binding(&record.binding, current)?;
        Ok(Some(record))
    }

    fn require_feature_owner(&self) -> Result<(), Error> {
        if self.poisoned { return Err(Error::WriterUnavailable); }
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            if self.file.metadata()?.permissions().mode() & 0o077 != 0 {
                return Err(Error::InvalidIdentity("feature journal must be owner-only"));
            }
        }
        Ok(())
    }
}

impl NeuronFeatureJournalV1 {
    pub(super) fn len(&self) -> usize { self.records.len() }

    pub(super) fn pending_response_bytes(&self) -> u64 {
        self.records.values().filter(|record| record.receipt.is_none()).count() as u64
            * RESPONSE_RESERVE_BYTES
    }

    pub(super) fn observe_control_event(&mut self, event: &ControlEvent) {
        let cancelled_id = match event {
            ControlEvent::Cancel { request_id, .. } => Some(request_id),
            ControlEvent::Settle { request_id, observation, .. }
                if observation.terminal_observed
                    && observation.terminal_status == Some(RequestState::Cancelled) => Some(request_id),
            ControlEvent::Submit(_)
            | ControlEvent::Reserve { .. }
            | ControlEvent::Assign { .. }
            | ControlEvent::Settle { .. } => None,
        };
        if let Some(request_id) = cancelled_id
            && let Some(record) = self.records.get_mut(request_id)
        {
            record.cancelled = true;
        }
    }

    pub(super) fn replay(&mut self, json: &str, owners: &BTreeMap<String, RequestRecord>) -> Result<(), Error> {
        if json.len() > MAX_EVENT_BYTES { return Err(Error::CapacityExceeded); }
        let event: Event = serde_json::from_str(json)
            .map_err(|_| Error::CorruptJournal("feature event"))?;
        match event {
            Event::Begin { admission } => {
                let record = admission.decode()?;
                let id = record.request.request_id.as_str();
                let current = owners.get(id).ok_or(Error::RequestNotFound)?;
                if current.state != RequestState::Assigned
                    || current.revision != record.binding.revision
                    || self.records.contains_key(id)
                {
                    return Err(Error::CorruptJournal("feature admission transition"));
                }
                validate_admission(&record, current)?;
                self.records.insert(id.to_string(), record);
            }
            Event::Observe { request_id, receipt } => {
                let record = self.records.get_mut(&request_id).ok_or(Error::RequestNotFound)?;
                validate_binding(&record.binding, owners.get(&request_id).ok_or(Error::RequestNotFound)?)?;
                if record.receipt.is_some() { return Err(Error::CorruptJournal("duplicate feature receipt")); }
                let receipt = receipt.decode()?;
                validate_receipt(record, &receipt)?;
                record.receipt = Some(receipt);
            }
        }
        Ok(())
    }
}

fn validate_binding(binding: &NeuronFeatureBindingV1, current: &RequestRecord) -> Result<(), Error> {
    if current.request != binding.request || current.reservation.as_ref() != Some(&binding.reservation)
        || current.assignment.as_ref() != Some(&binding.assignment) || current.revision < binding.revision
    {
        return Err(Error::Conflict);
    }
    Ok(())
}

fn validate_admission(record: &NeuronFeatureRecordV1, current: &RequestRecord) -> Result<(), Error> {
    validate_binding(&record.binding, current)?;
    let digest = neuron_feature_request_digest_v1(&record.request)
        .map_err(|_| Error::InvalidIdentity("feature request contract"))?;
    crate::neuron_feature::validate_runtime_tuple(
        &NeuronFeatureRequestViewV1::from(&record.request), &record.runtime_tuple,
    ).map_err(|_| Error::AssignmentMismatch)?;
    if record.request.request_id.as_str() != record.binding.request.request_id
        || record.request.generation.get() != record.binding.assignment.worker_generation
        || record.runtime_tuple.model_manifest_digest.to_string() != record.binding.request.model_digest
        || digest.to_string() != record.binding.request.semantic_digest
    {
        return Err(Error::AssignmentMismatch);
    }
    Ok(())
}

fn validate_receipt(record: &NeuronFeatureRecordV1, receipt: &NeuronFeatureReceiptV1) -> Result<(), Error> {
    verify_neuron_feature_receipt_v1(&record.request, receipt)
        .map_err(|_| Error::InvalidIdentity("feature receipt contract"))?;
    if receipt.runtime_tuple != record.runtime_tuple
        || receipt.encoder_digest != record.request.encoder_digest
        || receipt.head_digest != record.request.head_digest
    {
        return Err(Error::AssignmentMismatch);
    }
    Ok(())
}

fn admission_digest(record: &NeuronFeatureRecordV1) -> Result<Digest32, Error> {
    let bytes = serde_json::to_vec(&wire::Admission::from(record))
        .map_err(|_| Error::CorruptJournal("feature admission encode"))?;
    Ok(Digest32::of_parts(&[b"hepta.inference.feature-admission.v1\0", &bytes]))
}

fn encode(event: &Event) -> Result<String, Error> {
    let json = serde_json::to_string(event).map_err(|_| Error::CorruptJournal("feature encode"))?;
    if json.len() > MAX_EVENT_BYTES { return Err(Error::CapacityExceeded); }
    Ok(format!("{JOURNAL_PREFIX}{json}\n"))
}

#[cfg(test)]
#[path = "neuron_feature_control_tests.rs"]
mod tests;
