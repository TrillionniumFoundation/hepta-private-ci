//! Durable typed observations share the control owner's file and writer lock.
//! An intent is not proof of physical contact. Missing output never permits a
//! second dispatch. This namespace neither issues grants nor settles quota.

use std::collections::BTreeMap;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

use super::DurableInferenceControl;
use super::Error;
use super::RequestRecord;
use super::RequestState;
use super::TerminalObservation;
use crate::NeuronFeatureReceiptV1;
use crate::NeuronFeatureRequestV1;
use crate::NeuronFeatureRequestViewV1;
use crate::NeuronFeatureTerminalStatusV1;
use crate::NeuronModelRuntimeTupleV1;
use crate::neuron_feature_request_digest_v1;
use crate::verify_neuron_feature_receipt_v1;

#[path = "neuron_feature_journal_codec.rs"]
mod codec;
#[path = "neuron_feature_request_journal.rs"]
pub(super) mod request;
use codec::ReceiptWire;
use codec::RequestWire;
use codec::RuntimeWire;

pub(super) const JOURNAL_PREFIX: &str = "neuron-feature-v1|";
// The entire encoded event, including prefix/newline, must fit this reserve.
const MAX_EVENT_BYTES: usize = 32 * 1024;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NeuronFeatureDispatchV1 {
    pub request: NeuronFeatureRequestV1,
    pub runtime_tuple: NeuronModelRuntimeTupleV1,
    pub worker_id: StableId,
    pub control_revision: u64,
    /// Binds the original host-supplied grant; it is not an issuer signature.
    pub resource_grant_digest: Digest32,
    pub authority_epoch: u64,
    pub admitted_at_ms: u64,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NeuronFeatureRecordV1 {
    pub dispatch: NeuronFeatureDispatchV1,
    pub receipt: Option<NeuronFeatureReceiptV1>,
}

#[derive(Debug, Default)]
pub(super) struct NeuronFeatureJournal {
    pub(super) records: BTreeMap<String, NeuronFeatureRecordV1>,
    pub(super) requests: request::NeuronFeatureRequestJournal,
}

#[derive(Deserialize, Serialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
enum Event {
    Begin {
        request: RequestWire,
        runtime: RuntimeWire,
        worker_id: String,
        control_revision: u64,
        grant_digest: String,
        authority_epoch: u64,
        admitted_at_ms: u64,
    },
    Receipt {
        request_id: String,
        control_revision: u64,
        receipt: ReceiptWire,
    },
}

impl DurableInferenceControl {
    /// Persist before the first physical attempt. A duplicate intent rejects;
    /// callers must query the original record instead of attempting it again.
    pub fn begin_neuron_feature(&mut self, dispatch: NeuronFeatureDispatchV1) -> Result<(), Error> {
        self.require_feature_writer()?;
        self.commit_feature(Event::Begin {
            request: RequestWire::from(&dispatch.request),
            runtime: RuntimeWire::from(&dispatch.runtime_tuple),
            worker_id: dispatch.worker_id.as_str().to_string(),
            control_revision: dispatch.control_revision,
            grant_digest: dispatch.resource_grant_digest.to_string(),
            authority_epoch: dispatch.authority_epoch,
            admitted_at_ms: dispatch.admitted_at_ms,
        })
    }

    /// Save the complete validated observation before returning it. This does
    /// not infer token/usage units or release the existing reservation.
    pub fn record_neuron_feature_receipt(
        &mut self,
        request: &NeuronFeatureRequestV1,
        expected_control_revision: u64,
        receipt: &NeuronFeatureReceiptV1,
    ) -> Result<(), Error> {
        self.require_feature_writer()?;
        let current = self
            .neuron_feature_record(request)?
            .ok_or(Error::RequestNotFound)?;
        if let Some(existing) = &current.receipt {
            return if existing == receipt {
                Ok(())
            } else {
                Err(Error::Conflict)
            };
        }
        self.commit_feature(Event::Receipt {
            request_id: request.request_id.as_str().to_string(),
            control_revision: expected_control_revision,
            receipt: ReceiptWire::from(receipt),
        })
    }

    /// Read only, including after the original grant or deadline expires.
    /// None is absence of evidence, not permission to repeat physical work.
    pub(super) fn legacy_neuron_feature_record(
        &self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<Option<&NeuronFeatureRecordV1>, Error> {
        self.require_feature_writer()?;
        neuron_feature_request_digest_v1(request).map_err(|_| Error::FeatureContract)?;
        if self
            .features
            .requests
            .records
            .contains_key(request.request_id.as_str())
        {
            return Err(Error::Conflict);
        }
        let Some(record) = self.features.records.get(request.request_id.as_str()) else {
            return Ok(None);
        };
        if record.dispatch.request != *request {
            return Err(Error::Conflict);
        }
        Ok(Some(record))
    }

    fn require_feature_writer(&self) -> Result<(), Error> {
        if self.poisoned {
            return Err(Error::WriterUnavailable);
        }
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            if self.file.metadata()?.permissions().mode() & 0o077 != 0 {
                return Err(Error::InvalidIdentity("feature journal must be owner-only"));
            }
        }
        Ok(())
    }

    fn commit_feature(&mut self, event: Event) -> Result<(), Error> {
        let (id, next) = self.features.next_record(&event, &self.records)?;
        let encoded = format!(
            "{JOURNAL_PREFIX}{}\n",
            serde_json::to_string(&event).map_err(|_| Error::CorruptJournal("feature encode"))?
        );
        if encoded.len() > MAX_EVENT_BYTES {
            return Err(Error::CapacityExceeded);
        }
        let pending = self.features.pending_response_bytes()
            + if next.receipt.is_none() {
                MAX_EVENT_BYTES as u64
            } else {
                0
            }
            - if self
                .features
                .records
                .get(&id)
                .is_some_and(|old| old.receipt.is_none())
            {
                MAX_EVENT_BYTES as u64
            } else {
                0
            };
        self.append_with_legacy_feature_budget(&encoded, pending)?;
        self.features.records.insert(id, next);
        Ok(())
    }
}

/// The three retained V1 encodings share a prefix. Probe only their discriminator;
/// the selected complete decoder still rejects duplicate and unknown fields.
pub(super) fn request_event_limit(json: &str) -> Result<Option<usize>, Error> {
    Ok(request::is_request_event(json)?.then_some(request::MAX_EVENT_BYTES))
}

pub(super) fn is_legacy_event(json: &str) -> Result<bool, Error> {
    #[derive(Deserialize)]
    struct Format {
        kind: Option<String>,
    }
    let format: Format =
        serde_json::from_str(json).map_err(|_| Error::CorruptJournal("feature format"))?;
    Ok(format.kind.is_some())
}

impl NeuronFeatureJournal {
    pub(super) fn is_empty(&self) -> bool {
        self.records.is_empty() && self.requests.records.is_empty()
    }

    pub(super) fn same_retained_state(&self, other: &Self) -> bool {
        self.records == other.records && self.requests.records == other.requests.records
    }

    pub(super) fn pending_response_bytes(&self) -> u64 {
        self.records
            .values()
            .filter(|record| record.receipt.is_none())
            .count() as u64
            * MAX_EVENT_BYTES as u64
            + self.requests.pending_receipt_bytes()
    }

    pub(super) fn replay(
        &mut self,
        json: &str,
        controls: &BTreeMap<String, RequestRecord>,
    ) -> Result<(), Error> {
        if request::is_request_event(json)? {
            return self.requests.replay(json, controls, &self.records);
        }
        if json.len() + JOURNAL_PREFIX.len() + 1 > MAX_EVENT_BYTES {
            return Err(Error::CapacityExceeded);
        }
        let event: Event =
            serde_json::from_str(json).map_err(|_| Error::CorruptJournal("feature decode"))?;
        let (id, next) = self.next_record(&event, controls)?;
        self.records.insert(id, next);
        Ok(())
    }

    fn next_record(
        &self,
        event: &Event,
        controls: &BTreeMap<String, RequestRecord>,
    ) -> Result<(String, NeuronFeatureRecordV1), Error> {
        match event {
            Event::Begin {
                request,
                runtime,
                worker_id,
                control_revision,
                grant_digest,
                authority_epoch,
                admitted_at_ms,
            } => {
                let dispatch = NeuronFeatureDispatchV1 {
                    request: request.clone().decode()?,
                    runtime_tuple: runtime.clone().decode()?,
                    worker_id: StableId::new(worker_id.clone())
                        .map_err(|_| Error::FeatureContract)?,
                    control_revision: *control_revision,
                    resource_grant_digest: grant_digest
                        .parse()
                        .map_err(|_| Error::FeatureContract)?,
                    authority_epoch: *authority_epoch,
                    admitted_at_ms: *admitted_at_ms,
                };
                let id = dispatch.request.request_id.as_str().to_string();
                if self.records.contains_key(&id) || self.requests.records.contains_key(&id) {
                    return Err(Error::Conflict);
                }
                let control = controls.get(&id).ok_or(Error::RequestNotFound)?;
                if control.revision != dispatch.control_revision {
                    return Err(Error::StaleRevision);
                }
                if control.state != RequestState::Assigned {
                    return Err(Error::InvalidTransition);
                }
                validate_dispatch(&dispatch, control)?;
                Ok((
                    id,
                    NeuronFeatureRecordV1 {
                        dispatch,
                        receipt: None,
                    },
                ))
            }
            Event::Receipt {
                request_id,
                control_revision,
                receipt,
            } => {
                let mut next = self
                    .records
                    .get(request_id)
                    .cloned()
                    .ok_or(Error::RequestNotFound)?;
                let control = controls.get(request_id).ok_or(Error::RequestNotFound)?;
                if control.revision != *control_revision {
                    return Err(Error::StaleRevision);
                }
                // A generic terminal record retains only an output digest claim,
                // not the complete observation needed to reconcile new vectors.
                if !matches!(
                    control.state,
                    RequestState::Assigned | RequestState::Cancelling
                ) {
                    return Err(Error::InvalidTransition);
                }
                if next.receipt.is_some() {
                    return Err(Error::Conflict);
                }
                let receipt = receipt.clone().decode()?;
                verify_neuron_feature_receipt_v1(&next.dispatch.request, &receipt)
                    .map_err(|_| Error::FeatureContract)?;
                if receipt.runtime_tuple != next.dispatch.runtime_tuple {
                    return Err(Error::FeatureContract);
                }
                next.receipt = Some(receipt);
                Ok((request_id.clone(), next))
            }
        }
    }

    pub(super) fn validate_settlement(
        &self,
        request_id: &str,
        observation: &TerminalObservation,
    ) -> Result<(), Error> {
        if observation.request_id != request_id {
            return Err(Error::Conflict);
        }
        for receipt in [
            self.records
                .get(request_id)
                .and_then(|record| record.receipt.as_ref()),
            self.requests
                .records
                .get(request_id)
                .and_then(|record| record.receipt.as_ref()),
        ]
        .into_iter()
        .flatten()
        {
            validate_receipt_settlement(receipt, observation)?;
        }
        Ok(())
    }
}

fn validate_receipt_settlement(
    receipt: &NeuronFeatureReceiptV1,
    observation: &TerminalObservation,
) -> Result<(), Error> {
    let status = match receipt.status {
        NeuronFeatureTerminalStatusV1::Succeeded => Some(RequestState::Completed),
        NeuronFeatureTerminalStatusV1::Failed => Some(RequestState::Failed),
        NeuronFeatureTerminalStatusV1::Cancelled => Some(RequestState::Cancelled),
        NeuronFeatureTerminalStatusV1::Indeterminate => None,
    };
    let output = (receipt.status == NeuronFeatureTerminalStatusV1::Succeeded)
        .then(|| receipt.output_digest.to_string());
    if observation.terminal_observed != status.is_some()
        || observation.terminal_status != status
        || observation.output_digest != output
    {
        return Err(Error::Conflict);
    }
    Ok(())
}

fn validate_dispatch(
    dispatch: &NeuronFeatureDispatchV1,
    control: &RequestRecord,
) -> Result<(), Error> {
    let request = &dispatch.request;
    neuron_feature_request_digest_v1(request).map_err(|_| Error::FeatureContract)?;
    crate::neuron_feature::validate_runtime_tuple(
        &NeuronFeatureRequestViewV1::from(request),
        &dispatch.runtime_tuple,
    )
    .map_err(|_| Error::FeatureContract)?;
    let reservation = control
        .reservation
        .as_ref()
        .ok_or(Error::ReservationMismatch)?;
    let assignment = control
        .assignment
        .as_ref()
        .ok_or(Error::AssignmentMismatch)?;
    if dispatch.resource_grant_digest.is_zero()
        || dispatch.authority_epoch != reservation.authority_epoch
        || dispatch.worker_id.as_str() != assignment.worker_id
        || request.generation.get() != assignment.worker_generation
        || dispatch.runtime_tuple.model_manifest_digest.to_string() != control.request.model_digest
    {
        return Err(Error::AssignmentMismatch);
    }
    if dispatch.admitted_at_ms >= control.request.deadline_ms
        || dispatch.admitted_at_ms >= reservation.valid_until_ms
    {
        return Err(Error::InvalidTime);
    }
    // Exact existing worker V1 payload framing, including the full Q24 input.
    let mut bytes = b"hepta.infer-worker.neuron-feature-request.v1".to_vec();
    bytes.extend_from_slice(control.request.model_digest.as_bytes());
    for digest in [
        request.encoder_digest,
        request.head_digest,
        request.weights_digest,
        request.input_digest,
    ] {
        bytes.extend_from_slice(digest.to_string().as_bytes());
    }
    bytes.extend_from_slice(&(request.feature_vector_q24.len() as u64).to_be_bytes());
    for value in &request.feature_vector_q24 {
        bytes.extend_from_slice(&value.to_be_bytes());
    }
    bytes.extend_from_slice(&(request.expected_output_width as u64).to_be_bytes());
    if Digest32::of_bytes(&bytes).to_string() != control.request.payload_digest {
        return Err(Error::Conflict);
    }
    Ok(())
}

#[cfg(test)]
#[path = "neuron_feature_journal_tests.rs"]
mod tests;

#[cfg(test)]
impl NeuronFeatureJournal {
    pub(super) fn request_records_for_test(
        &self,
    ) -> &BTreeMap<String, request::NeuronFeatureJournalRecordV1> {
        &self.requests.records
    }

    pub(super) fn pending_request_receipt_bytes_for_test(&self) -> u64 {
        self.requests.pending_receipt_bytes()
    }
}
