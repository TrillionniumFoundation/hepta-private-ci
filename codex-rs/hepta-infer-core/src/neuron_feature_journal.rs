//! Complete feature facts in the existing inference.control journal.
//! Intents are non-authorizing. The host still owns model/source selection,
//! live leases and independent FinalUse admission before any computation.
//! No method dispatches a model or releases the ordinary request reservation.

use super::DurableInferenceControl;
use super::Error;
use super::RequestRecord;
use super::RequestState;
use crate::NeuronFeatureObservationV1;
use crate::NeuronFeatureReceiptV1;
use crate::NeuronFeatureRequestV1;
use crate::NeuronFeatureTerminalStatusV1;
use crate::NeuronModelRuntimeTupleV1;
use crate::build_neuron_feature_receipt_v1;
use crate::neuron_feature_request_digest_v1;
use std::collections::BTreeMap;

#[path = "neuron_feature_journal_codec.rs"]
mod codec;
use codec::Event;
pub(super) const JOURNAL_PREFIX: &str = "neuron-feature-v1|";
const MAX_EVENT_BYTES: usize = 64 * 1024;

/// Full frozen model request and selected runtime, with an optional terminal
/// receipt. None means unresolved, never proof that native work did not run.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NeuronFeatureJournalRecordV1 {
    pub request: NeuronFeatureRequestV1,
    pub runtime: NeuronModelRuntimeTupleV1,
    pub receipt: Option<NeuronFeatureReceiptV1>,
}

#[derive(Clone, Debug, Default)]
pub(super) struct NeuronFeatureJournal {
    pub(super) records: BTreeMap<String, NeuronFeatureJournalRecordV1>,
    // Exact global count of pending records multiplied by MAX_EVENT_BYTES.
    // Only install a validated record and its budget together.
    pending_receipt_bytes: u64,
}

struct NeuronFeatureUpdate {
    request_id: String,
    record: NeuronFeatureJournalRecordV1,
    pending_receipt_bytes: u64,
}

impl DurableInferenceControl {
    /// Persist before dispatch under the existing assigned request. This profile
    /// requires its payload digest to equal the canonical feature request digest,
    /// and its model digest to equal the selected runtime's manifest digest.
    /// Repeated begin always conflicts: read the original record instead.
    pub fn begin_neuron_feature(
        &mut self,
        now_ms: u64,
        request: NeuronFeatureRequestV1,
        runtime: NeuronModelRuntimeTupleV1,
    ) -> Result<(), Error> {
        self.require_neuron_writer()?;
        let owner = self
            .records
            .get(request.request_id.as_str())
            .ok_or(Error::RequestNotFound)?;
        if owner.state != RequestState::Assigned
            || now_ms >= owner.request.deadline_ms
            || owner
                .reservation
                .as_ref()
                .is_none_or(|r| now_ms >= r.valid_until_ms)
        {
            return Err(Error::InvalidTransition);
        }
        let record = NeuronFeatureJournalRecordV1 {
            request,
            runtime,
            receipt: None,
        };
        validate_binding(&record, owner)?;
        self.commit_neuron(Event::begin(&record))
    }

    /// Build all receipt digests from the actual observed arrays/metrics with the
    /// existing V1 builder and verifier. Caller-provided digest claims are absent.
    /// An indeterminate observation stays pending; it cannot become a terminal
    /// receipt or release its reserved recovery space.
    pub fn record_neuron_feature_observation(
        &mut self,
        request: &NeuronFeatureRequestV1,
        runtime: NeuronModelRuntimeTupleV1,
        observation: NeuronFeatureObservationV1,
    ) -> Result<NeuronFeatureReceiptV1, Error> {
        self.require_neuron_writer()?;
        let record = self
            .neuron_feature_record(request)?
            .ok_or(Error::RequestNotFound)?;
        if record.runtime != runtime {
            return Err(Error::Conflict);
        }
        if observation.status == NeuronFeatureTerminalStatusV1::Indeterminate {
            return Err(Error::TerminalObservationMissing);
        }
        let receipt = build_neuron_feature_receipt_v1(request, runtime, observation)
            .map_err(|_| Error::InvalidDigest("neuron observation"))?;
        if let Some(previous) = &record.receipt {
            return if *previous == receipt {
                Ok(previous.clone())
            } else {
                Err(Error::Conflict)
            };
        }
        self.commit_neuron(Event::observation(request.request_id.as_str(), &receipt))?;
        Ok(receipt)
    }

    /// Read only, including after process restart. An exact request is required;
    /// no latest model selection, inference, grant, or journal append occurs.
    pub fn neuron_feature_record(
        &self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<Option<&NeuronFeatureJournalRecordV1>, Error> {
        if self.poisoned {
            return Err(Error::WriterUnavailable);
        }
        let Some(record) = self.neuron.records.get(request.request_id.as_str()) else {
            return Ok(None);
        };
        if record.request != *request {
            return Err(Error::Conflict);
        }
        Ok(Some(record))
    }

    fn require_neuron_writer(&self) -> Result<(), Error> {
        if self.poisoned {
            return Err(Error::WriterUnavailable);
        }
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            if self.file.metadata()?.permissions().mode() & 0o077 != 0 {
                return Err(Error::InvalidIdentity("neuron journal must be owner-only"));
            }
        }
        Ok(())
    }

    fn commit_neuron(&mut self, event: Event) -> Result<(), Error> {
        let encoded = format!(
            "{JOURNAL_PREFIX}{}\n",
            serde_json::to_string(&event).map_err(|_| Error::CorruptJournal("neuron encode"))?
        );
        if encoded.len() > MAX_EVENT_BYTES {
            return Err(Error::CapacityExceeded);
        }
        let next = self.neuron.prepare(event, &self.records)?;
        self.append_with_reservations(
            &encoded,
            self.capture.pending_response_bytes(),
            self.local_candidate.pending_commit_bytes(),
            next.pending_receipt_bytes,
            self.native_candidate.pending_commit_bytes(),
        )?;
        self.neuron.install(next);
        Ok(())
    }
}

impl NeuronFeatureJournal {
    pub(super) fn pending_receipt_bytes(&self) -> u64 {
        self.pending_receipt_bytes
    }

    pub(super) fn replay(
        &mut self,
        json: &str,
        owners: &BTreeMap<String, RequestRecord>,
    ) -> Result<(), Error> {
        if json.len() > MAX_EVENT_BYTES - JOURNAL_PREFIX.len() - 1 {
            return Err(Error::CapacityExceeded);
        }
        let event =
            serde_json::from_str(json).map_err(|_| Error::CorruptJournal("neuron decode"))?;
        let next = self.prepare(event, owners)?;
        self.install(next);
        Ok(())
    }

    fn prepare(
        &self,
        event: Event,
        owners: &BTreeMap<String, RequestRecord>,
    ) -> Result<NeuronFeatureUpdate, Error> {
        match event {
            Event::Begin { frozen } => {
                let record = frozen.decode()?;
                let id = record.request.request_id.as_str();
                let owner = owners.get(id).ok_or(Error::RequestNotFound)?;
                validate_binding(&record, owner)?;
                if owner.state != RequestState::Assigned || self.records.contains_key(id) {
                    return Err(Error::Conflict);
                }
                let pending_receipt_bytes = self
                    .pending_receipt_bytes
                    .checked_add(MAX_EVENT_BYTES as u64)
                    .ok_or(Error::ArithmeticOverflow)?;
                Ok(NeuronFeatureUpdate {
                    request_id: id.to_string(),
                    record,
                    pending_receipt_bytes,
                })
            }
            Event::Observation {
                request_id,
                observed,
            } => {
                let record = self
                    .records
                    .get(&request_id)
                    .ok_or(Error::RequestNotFound)?;
                let receipt = observed.decode(record)?;
                if record.receipt.is_some() {
                    return Err(Error::Conflict);
                }
                let pending_receipt_bytes = self
                    .pending_receipt_bytes
                    .checked_sub(MAX_EVENT_BYTES as u64)
                    .ok_or(Error::ArithmeticOverflow)?;
                let mut next = record.clone();
                next.receipt = Some(receipt);
                Ok(NeuronFeatureUpdate {
                    request_id,
                    record: next,
                    pending_receipt_bytes,
                })
            }
        }
    }

    fn install(&mut self, next: NeuronFeatureUpdate) {
        self.records.insert(next.request_id, next.record);
        self.pending_receipt_bytes = next.pending_receipt_bytes;
    }
}

fn validate_binding(
    record: &NeuronFeatureJournalRecordV1,
    owner: &RequestRecord,
) -> Result<(), Error> {
    let digest = neuron_feature_request_digest_v1(&record.request)
        .map_err(|_| Error::InvalidDigest("neuron request"))?;
    crate::neuron_feature::validate_runtime_tuple(&(&record.request).into(), &record.runtime)
        .map_err(|_| Error::InvalidDigest("neuron runtime"))?;
    if owner.request.request_id != record.request.request_id.as_str()
        || owner.request.payload_digest != digest.to_string()
        || owner.request.model_digest != record.runtime.model_manifest_digest.to_string()
        || owner.assignment.is_none()
        || owner.reservation.is_none()
    {
        return Err(Error::Conflict);
    }
    Ok(())
}

#[cfg(test)]
#[path = "neuron_feature_journal_tests.rs"]
mod tests;
