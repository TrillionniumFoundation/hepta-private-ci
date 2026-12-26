//! Neuron-only durable reservations on the existing inference-control owner.
//!
//! No method here invokes a Worker or issues authority. Dispatch evidence is
//! audit data, not a capability. Recovered Dispatching/Indeterminate records
//! remain reconciliation-only; no method reconstructs a live execution token.
//! This first adapter requires the existing Unix owner-only journal contract.

#[path = "neuron_dispatch_binding.rs"]
mod binding;
#[path = "neuron_dispatch_journal.rs"]
mod journal;
#[path = "neuron_feature_wire.rs"]
mod wire;

pub use binding::NeuronFeatureBindingV1;
pub use binding::NeuronFeatureOwnerContextV1;
pub(super) use journal::JOURNAL_PREFIX;
pub(super) use journal::MAX_FRAME_BYTES;
pub use journal::NeuronFeatureDispatchEvidenceV1;
pub use journal::NeuronFeatureNoEffectReasonV1;
pub use journal::NeuronFeatureRecordV1;
pub use journal::NeuronFeatureStateV1;
pub(super) use journal::NeuronJournal;

use super::DurableInferenceControl;
use super::Error;
use super::validate_identity;
use crate::NeuronFeatureReceiptV1;
use crate::NeuronFeatureRequestV1;
use journal::Event;
use wire::TerminalWire;

/// A one-use local pre-effect stop token, minted only by the successful live
/// Dispatch append. It cannot be cloned, serialized or recreated by replay.
/// It is not model-execution authority and must be discarded before Driver entry.
pub struct NeuronFeaturePreEffectAbortTokenV1 {
    instance: std::sync::Arc<()>,
    request_id: String,
    revision: u64,
}

impl std::fmt::Debug for NeuronFeaturePreEffectAbortTokenV1 {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        formatter.write_str("NeuronFeaturePreEffectAbortTokenV1([LOCAL ONLY])")
    }
}

impl DurableInferenceControl {
    /// Persist exact owner-selected inputs. An exact retry returns retained
    /// history, even after expiry/settlement; it does not renew the reservation.
    pub fn reserve_neuron_feature(
        &mut self,
        now_ms: u64,
        binding: NeuronFeatureBindingV1,
    ) -> Result<NeuronFeatureRecordV1, Error> {
        self.require_neuron_writer()?;
        binding.validate()?;
        let request_id = binding.request_id()?;
        if let Some(previous) = self.neuron_dispatch.records.get(&request_id) {
            return if previous.binding == binding {
                Ok(previous.clone())
            } else {
                Err(Error::Conflict)
            };
        }
        binding.validate_time(now_ms)?;
        if self.records.contains_key(&request_id)
            || self.native.records.contains_key(&request_id)
            || self.generation.records.contains_key(&request_id)
        {
            return Err(Error::Conflict);
        }
        if self.records.values().any(|record| {
            record.reservation.as_ref().is_some_and(|reservation| {
                reservation.reservation_id == binding.context().reservation_id
            })
        }) {
            return Err(Error::Conflict);
        }
        if self.records.len()
            + self.native.records.len()
            + self.neuron_dispatch.records.len()
            + self.generation.records.len()
            >= self.capacity
        {
            return Err(Error::CapacityExceeded);
        }
        self.commit_neuron_event(Event::Admit {
            binding: Box::new(binding),
        })
    }

    /// Commit once before any external effect. The evidence is retained audit
    /// data supplied by the host's actual FinalUse boundary, not authorization.
    /// Even an identical second Dispatch is rejected, including after reopen.
    pub fn record_neuron_feature_dispatch(
        &mut self,
        request_id: &str,
        expected_revision: u64,
        evidence: NeuronFeatureDispatchEvidenceV1,
    ) -> Result<NeuronFeatureRecordV1, Error> {
        self.require_neuron_writer()?;
        self.commit_neuron_event(Event::Dispatch {
            request_id: request_id.to_string(),
            expected_revision,
            evidence,
        })
    }

    /// A fresh live append may additionally mint one local pre-effect stop
    /// token. An existing/recovered Dispatching record cannot mint this token.
    pub fn record_neuron_feature_dispatch_with_abort(
        &mut self,
        request_id: &str,
        expected_revision: u64,
        evidence: NeuronFeatureDispatchEvidenceV1,
    ) -> Result<(NeuronFeatureRecordV1, NeuronFeaturePreEffectAbortTokenV1), Error> {
        let record =
            self.record_neuron_feature_dispatch(request_id, expected_revision, evidence)?;
        let token = NeuronFeaturePreEffectAbortTokenV1 {
            instance: std::sync::Arc::clone(&self.neuron_dispatch.instance),
            request_id: request_id.to_string(),
            revision: record.revision(),
        };
        Ok((record, token))
    }

    /// Close only the same live pre-effect dispatch. This records no terminal
    /// backend observation and leaves token/quota usage unknown. It releases
    /// journal-byte reservation only; request/reservation tombstones remain.
    /// There is no quota owner/refund in this API.
    pub fn close_neuron_feature_before_effect(
        &mut self,
        token: NeuronFeaturePreEffectAbortTokenV1,
        reason: NeuronFeatureNoEffectReasonV1,
    ) -> Result<NeuronFeatureRecordV1, Error> {
        self.require_neuron_writer()?;
        if !std::sync::Arc::ptr_eq(&token.instance, &self.neuron_dispatch.instance) {
            return Err(Error::AssignmentMismatch);
        }
        self.neuron_record_at(&token.request_id, token.revision)?;
        self.commit_neuron_event(Event::CloseBeforeEffect {
            request_id: token.request_id,
            expected_revision: token.revision,
            reason,
        })
    }

    /// Record an unresolved effect without claiming terminality or zero usage.
    /// The request and reservation remain occupied and cannot be re-dispatched.
    pub fn mark_neuron_feature_indeterminate(
        &mut self,
        request_id: &str,
        expected_revision: u64,
    ) -> Result<NeuronFeatureRecordV1, Error> {
        self.require_neuron_writer()?;
        let record = self.neuron_record_at(request_id, expected_revision)?;
        if record.state == NeuronFeatureStateV1::Indeterminate {
            return Ok(record.clone());
        }
        self.commit_neuron_event(Event::Indeterminate {
            request_id: request_id.to_string(),
            expected_revision,
        })
    }

    /// This is only a local cancellation before this namespace's Dispatch.
    /// It is not an acknowledgement that an external Worker was stopped.
    pub fn cancel_neuron_feature_before_dispatch(
        &mut self,
        request_id: &str,
        expected_revision: u64,
    ) -> Result<NeuronFeatureRecordV1, Error> {
        self.require_neuron_writer()?;
        let record = self.neuron_record_at(request_id, expected_revision)?;
        if record.state == NeuronFeatureStateV1::CancelledBeforeDispatch {
            return Ok(record.clone());
        }
        self.commit_neuron_event(Event::CancelBeforeDispatch {
            request_id: request_id.to_string(),
            expected_revision,
        })
    }

    /// Retain an actual caller-supplied terminal observation after verifying
    /// the complete current receipt contract and both optional usage ceilings.
    /// This performs no physical authentication, billing refund or quota grant.
    pub fn finish_neuron_feature(
        &mut self,
        request_id: &str,
        expected_revision: u64,
        request: &NeuronFeatureRequestV1,
        receipt: &NeuronFeatureReceiptV1,
        observed_tokens: Option<u32>,
        observed_usage_units: Option<u64>,
    ) -> Result<NeuronFeatureRecordV1, Error> {
        self.require_neuron_writer()?;
        let record = self.neuron_record_at(request_id, expected_revision)?;
        if record.binding.request()? != *request
            || record.binding.runtime()? != receipt.runtime_tuple
        {
            return Err(Error::AssignmentMismatch);
        }
        if receipt.drive_q24.len() > 512 || receipt.prediction_q24.len() > 512 {
            return Err(Error::CapacityExceeded);
        }
        crate::verify_neuron_feature_receipt_v1(request, receipt)
            .map_err(|_| Error::AssignmentMismatch)?;
        let terminal = TerminalWire::from_receipt(receipt, observed_tokens, observed_usage_units)?;
        if record.terminal.as_ref() == Some(&terminal) {
            return Ok(record.clone());
        }
        self.commit_neuron_event(Event::Finish {
            request_id: request_id.to_string(),
            expected_revision,
            terminal,
        })
    }

    /// Missing and unavailable are distinct. No poison path returns None.
    pub(super) fn neuron_feature_record_by_id(
        &self,
        request_id: &str,
    ) -> Result<Option<&NeuronFeatureRecordV1>, Error> {
        self.require_neuron_writer()?;
        validate_identity(request_id, "neuron request")?;
        Ok(self.neuron_dispatch.records.get(request_id))
    }

    fn neuron_record_at(
        &self,
        request_id: &str,
        expected_revision: u64,
    ) -> Result<&NeuronFeatureRecordV1, Error> {
        validate_identity(request_id, "neuron request")?;
        let record = self
            .neuron_dispatch
            .records
            .get(request_id)
            .ok_or(Error::RequestNotFound)?;
        if record.revision != expected_revision {
            return Err(Error::StaleRevision);
        }
        Ok(record)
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
            Ok(())
        }
        #[cfg(not(unix))]
        {
            // No Windows private-directory/ACL composition is installed here.
            Err(Error::WriterUnavailable)
        }
    }

    fn commit_neuron_event(&mut self, event: Event) -> Result<NeuronFeatureRecordV1, Error> {
        self.require_neuron_writer()?;
        // Stage just the affected request, with a complete retained identity
        // index. All fallible validation precedes the real write/flush/fsync.
        let staged = self.neuron_dispatch.stage(&event)?;
        let encoded = event.encode()?;
        self.append_with_complete_liabilities(
            &encoded,
            self.capture.pending_response_bytes(),
            self.material.pending_completion_bytes(),
            self.generation.reserved_bytes()?,
            self.native.required_headroom_bytes()?,
            self.ordinary_reserved_bytes,
            self.neuron.pending_receipt_bytes(),
            staged.pending_bytes,
            self.features.pending_response_bytes(),
            self.local_candidate.pending_commit_bytes(),
            self.native_candidate.pending_commit_bytes(),
        )?;
        let result = staged.record.clone();
        self.neuron_dispatch.publish(staged);
        Ok(result)
    }
}
