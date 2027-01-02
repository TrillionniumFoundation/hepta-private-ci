//! A dedicated retrieval successor in the same original control journal.
//! One Prepare fsync commits byte custody and the original native Dispatch.
//! Only that fresh success issues a local one-shot send proof. The physical
//! host still owns Agentd/Memory/FinalUse checks and the original deadline.
use std::sync::Arc;

use super::super::DurableInferenceControl;
use super::super::Error;
use super::super::native::Event as NativeEvent;
use super::super::native::NativeReservationState;
use super::super::native::NativeRunRecord;
use super::NativeRetrievalExchangeKindV1;
use super::NativeRetrievalIntentV1;
use super::NativeRetrievalJournal;
use super::NativeRetrievalReplyReceiptV1;

#[path = "native_retrieval_delivery_types.rs"]
mod types;
pub use types::NativeRetrievalDispatchInputV1;
pub use types::NativeRetrievalPreparedDispatchV1;
pub use types::NativeRetrievalPreparedV1;
pub use types::NativeRetrievalSendProofV1;
#[path = "native_retrieval_delivery_binding.rs"]
mod binding;
#[path = "native_retrieval_delivery_journal.rs"]
mod journal;
#[path = "native_retrieval_delivery_lifecycle.rs"]
mod lifecycle;
use journal::Event;

pub(super) const JOURNAL_PREFIX: &str = "native-retrieval-delivery-v1|";

impl DurableInferenceControl {
    /// Borrow the original receipt so the caller retains the typed ACK even if
    /// preparation, write, or fsync fails. Existing never yields another proof.
    /// This local byte relation does not turn an arbitrary stored reply into an
    /// authenticated Context: only the actual host's typed ingress can do that.
    pub fn prepare_native_retrieval_dispatch_v1(
        &mut self,
        receipt: &NativeRetrievalReplyReceiptV1,
        intent: &NativeRetrievalIntentV1,
        request: &[u8],
        reply: &[u8],
        input: &NativeRetrievalDispatchInputV1,
    ) -> Result<NativeRetrievalPreparedV1, Error> {
        binding::bounds(input)?;
        self.validate_native_retrieval_reply_receipt_v1(receipt, intent, request, reply)?;
        if receipt.kind() != NativeRetrievalExchangeKindV1::Initial {
            return Err(Error::InvalidTransition);
        }
        binding::validate(intent, input)?;
        binding::validate_reply_context(reply, input)?;
        let id = &intent.request().request_id;
        let digest = binding::preparation_digest(
            id,
            intent.intent_digest(),
            receipt.sequence(),
            receipt.request_digest(),
            receipt.reply_digest(),
            input,
        )?;
        if let Some(previous) = self.native_retrieval.deliveries.get(id) {
            return if previous.preparation_digest == digest && previous.input == *input {
                Ok(NativeRetrievalPreparedV1::Existing(previous.clone()))
            } else {
                Err(Error::Conflict)
            };
        }
        self.ensure_native_dispatch_space()?;
        self.commit_retrieval_delivery(Event::Prepare {
            native_request_id: id.clone(),
            intent_digest: intent.intent_digest().to_string(),
            sequence: receipt.sequence(),
            request_digest: receipt.request_digest().to_string(),
            reply_digest: receipt.reply_digest().to_string(),
            preparation_digest: digest.clone(),
            input: input.clone(),
        })?;
        let record = self
            .native_retrieval
            .deliveries
            .get(id)
            .cloned()
            .ok_or(Error::RequestNotFound)?;
        let proof = NativeRetrievalSendProofV1 {
            owner: Arc::clone(&self.native_retrieval.identity),
            native_request_id: id.clone(),
            preparation_digest: digest,
            native_revision: record.current.revision,
        };
        Ok(NativeRetrievalPreparedV1::Fresh { record, proof })
    }

    /// Read original facts without recreating a send proof, Context lease, or
    /// permission to repeat retrieval. A different current head is irrelevant.
    pub fn native_retrieval_prepared_dispatch_v1(
        &self,
        request_id: &str,
    ) -> Result<Option<&NativeRetrievalPreparedDispatchV1>, Error> {
        self.require_retrieval_writer()?;
        self.native_retrieval_intent_v1(request_id)?
            .ok_or(Error::RequestNotFound)?;
        Ok(self.native_retrieval.deliveries.get(request_id))
    }

    /// Consumes the local proof even on a scope error. The returned record is
    /// observation only; the actual host must place this call at its one send
    /// boundary, after checking the original absolute deadline and authorities.
    pub fn consume_native_retrieval_send_v1(
        &self,
        proof: NativeRetrievalSendProofV1,
        expected: &NativeRetrievalDispatchInputV1,
    ) -> Result<NativeRunRecord, Error> {
        binding::bounds(expected)?;
        let prepared = self.require_retrieval_send_proof(&proof)?;
        if prepared.input != *expected {
            return Err(Error::Conflict);
        }
        Ok(prepared.current.clone())
    }

    /// A live pre-effect proof may release only the original local native slot.
    /// This does not cancel or refund the earlier Memory attempt or any fee.
    pub fn abort_native_retrieval_before_effect_v1(
        &mut self,
        proof: NativeRetrievalSendProofV1,
        reason: String,
    ) -> Result<NativeRunRecord, Error> {
        binding::lifecycle_reason(&proof.native_request_id, &reason)?;
        self.require_retrieval_send_proof(&proof)?;
        self.commit_retrieval_lifecycle(
            &proof.native_request_id,
            NativeEvent::AbortBeforeEffect {
                request_id: proof.native_request_id.clone(),
                reason,
            },
        )
    }

    fn require_retrieval_send_proof(
        &self,
        proof: &NativeRetrievalSendProofV1,
    ) -> Result<&NativeRetrievalPreparedDispatchV1, Error> {
        self.require_retrieval_writer()?;
        if !Arc::ptr_eq(&proof.owner, &self.native_retrieval.identity) {
            return Err(Error::Conflict);
        }
        let prepared = self
            .native_retrieval_prepared_dispatch_v1(&proof.native_request_id)?
            .ok_or(Error::RequestNotFound)?;
        let current = &prepared.current;
        if prepared.preparation_digest != proof.preparation_digest
            || current.revision != proof.native_revision
            || current.state != NativeReservationState::Dispatching
            || current.turn_id.is_some()
            || current.observation.is_some()
            || current.cancel_requested
            || current.dispatch_rejection.is_some()
            || current.pre_dispatch_stop.is_some()
        {
            return Err(Error::InvalidTransition);
        }
        Ok(prepared)
    }

    fn commit_retrieval_delivery(&mut self, event: Event) -> Result<(), Error> {
        if let Event::Transition { transition, .. } = &event {
            binding::lifecycle(transition)?;
        }
        self.require_retrieval_writer()?;
        let is_prepare = matches!(&event, Event::Prepare { .. });
        let encoded = format!(
            "{JOURNAL_PREFIX}{}\n",
            serde_json::to_string(&event)
                .map_err(|_| Error::CorruptJournal("retrieval delivery encode"))?
        );
        if is_prepare && encoded.len() > binding::MAX_PREPARE_BYTES {
            return Err(Error::CapacityExceeded);
        }
        let mut next_native = self.native.clone();
        let mut next = self.native_retrieval.clone();
        next.apply_delivery(event, &mut next_native)?;
        let reserved = self
            .capture
            .pending_response_bytes()
            .checked_add(self.neuron.pending_receipt_bytes())
            .and_then(|bytes| bytes.checked_add(next.pending_response_bytes()))
            .ok_or(Error::ArithmeticOverflow)?;
        self.append_with_reserved_bytes(&encoded, reserved)?;
        self.native = next_native;
        self.native_retrieval = next;
        Ok(())
    }
}

#[cfg(test)]
#[path = "native_retrieval_delivery_tests.rs"]
mod tests;
