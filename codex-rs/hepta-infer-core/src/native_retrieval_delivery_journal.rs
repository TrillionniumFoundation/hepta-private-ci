//! Replay and current-cut verification for the dedicated retrieval successor.
use serde::Deserialize;
use serde::Serialize;

use super::super::super::Error;
use super::super::super::MAX_JOURNAL_LINE_BYTES;
use super::super::super::native::Event as NativeEvent;
use super::super::super::native::NativeJournal;
use super::super::super::native::NativeReservationState;
use super::NativeRetrievalDispatchInputV1;
use super::NativeRetrievalExchangeKindV1;
use super::NativeRetrievalJournal;
use super::NativeRetrievalPreparedDispatchV1;
use super::binding;

#[derive(Deserialize, Serialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
pub(super) enum Event {
    Prepare {
        native_request_id: String,
        intent_digest: String,
        sequence: u16,
        request_digest: String,
        reply_digest: String,
        preparation_digest: String,
        input: NativeRetrievalDispatchInputV1,
    },
    Transition {
        native_request_id: String,
        preparation_digest: String,
        transition: NativeEvent,
    },
}

impl NativeRetrievalJournal {
    pub(in crate::durable_control) fn replay_delivery(
        &mut self,
        json: &str,
        native: &mut NativeJournal,
    ) -> Result<(), Error> {
        if json.len() + super::JOURNAL_PREFIX.len() + 1 > MAX_JOURNAL_LINE_BYTES {
            return Err(Error::CapacityExceeded);
        }
        let event = serde_json::from_str(json)
            .map_err(|_| Error::CorruptJournal("retrieval delivery decode"))?;
        if matches!(&event, Event::Prepare { .. })
            && json.len() + super::JOURNAL_PREFIX.len() + 1 > binding::MAX_PREPARE_BYTES
        {
            return Err(Error::CapacityExceeded);
        }
        self.apply_delivery(event, native)
    }

    pub(super) fn apply_delivery(
        &mut self,
        event: Event,
        native: &mut NativeJournal,
    ) -> Result<(), Error> {
        self.validate_native_cut(&native.records)?;
        match event {
            Event::Prepare {
                native_request_id,
                intent_digest,
                sequence,
                request_digest,
                reply_digest,
                preparation_digest,
                input,
            } => {
                if self.deliveries.contains_key(&native_request_id) {
                    return Err(Error::Conflict);
                }
                let intent = self
                    .records
                    .get(&native_request_id)
                    .ok_or(Error::RequestNotFound)?;
                let exchange = sequence
                    .checked_sub(1)
                    .and_then(|index| {
                        self.exchanges
                            .get(&native_request_id)?
                            .get(usize::from(index))
                    })
                    .ok_or(Error::RequestNotFound)?;
                if intent.intent_digest() != intent_digest
                    || exchange.kind() != NativeRetrievalExchangeKindV1::Initial
                    || exchange.request_digest() != request_digest
                    || exchange.reply_digest() != Some(reply_digest.as_str())
                {
                    return Err(Error::Conflict);
                }
                binding::validate(intent, &input)?;
                binding::validate_reply_context(
                    exchange.reply_bytes().ok_or(Error::InvalidTransition)?,
                    &input,
                )?;
                if binding::preparation_digest(
                    &native_request_id,
                    &intent_digest,
                    sequence,
                    &request_digest,
                    &reply_digest,
                    &input,
                )? != preparation_digest
                {
                    return Err(Error::CorruptJournal("retrieval preparation identity"));
                }
                native.apply_retrieval_transition(NativeEvent::Dispatch {
                    request_id: native_request_id.clone(),
                    dispatch: input.dispatch.clone(),
                })?;
                let current = native
                    .records
                    .get(&native_request_id)
                    .cloned()
                    .ok_or(Error::RequestNotFound)?;
                self.deliveries.insert(
                    native_request_id.clone(),
                    NativeRetrievalPreparedDispatchV1 {
                        native_request_id,
                        intent_digest,
                        sequence,
                        request_digest,
                        reply_digest,
                        preparation_digest,
                        input,
                        current,
                    },
                );
            }
            Event::Transition {
                native_request_id,
                preparation_digest,
                transition,
            } => {
                binding::lifecycle(&transition)?;
                if transition.request_id() != Some(native_request_id.as_str())
                    || !matches!(
                        &transition,
                        NativeEvent::Started { .. }
                            | NativeEvent::RejectBeforeStart { .. }
                            | NativeEvent::Cancel { .. }
                            | NativeEvent::AbortBeforeEffect { .. }
                            | NativeEvent::Observe { .. }
                    )
                {
                    return Err(Error::InvalidTransition);
                }
                let prepared = self
                    .deliveries
                    .get_mut(&native_request_id)
                    .ok_or(Error::RequestNotFound)?;
                if prepared.preparation_digest != preparation_digest {
                    return Err(Error::Conflict);
                }
                native.apply_retrieval_transition(transition)?;
                prepared.current = native
                    .records
                    .get(&native_request_id)
                    .cloned()
                    .ok_or(Error::RequestNotFound)?;
            }
        }
        self.validate_native_cut(&native.records)
    }

    pub(in crate::durable_control) fn pending_delivery_bytes(&self) -> u64 {
        // Reserve one complete bounded terminal row for every unresolved native
        // execution. An unknown observation or interrupt never releases it.
        self.deliveries
            .values()
            .filter(|entry| entry.current.state != NativeReservationState::Released)
            .count() as u64
            * MAX_JOURNAL_LINE_BYTES as u64
    }
}
