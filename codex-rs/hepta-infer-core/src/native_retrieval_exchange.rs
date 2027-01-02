//! Custody of the actual request and reply bytes in the original control file.
//! Replies remain untrusted local data. Only the original Agentd protocol can
//! establish a typed ACK; history never recreates a Context lease.
use std::sync::Arc;

use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;

use super::super::DurableInferenceControl;
use super::super::Error;
use super::NativeRetrievalFirstAttemptV1;
use super::NativeRetrievalIntentV1;
use super::NativeRetrievalJournal;

#[path = "native_retrieval_exchange_wire.rs"]
mod wire;
pub use wire::NativeRetrievalExchangeKindV1;

#[path = "native_retrieval_reply_receipt.rs"]
mod reply_receipt;
pub use reply_receipt::NativeRetrievalReplyReceiptV1;

pub(super) const JOURNAL_PREFIX: &str = "native-retrieval-exchange-v1|";
const MAX_REQUEST_BYTES: usize = 16 * 1024;
const MAX_REPLY_BYTES: usize = 64 * 1024;
const MAX_EXCHANGES: usize = 64;
pub(super) const REPLY_RESERVE_BYTES: u64 = (4 * MAX_REPLY_BYTES + 4096) as u64;

/// Original retained bytes, not an authenticated ACK or a delivery permission.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NativeRetrievalExchangeV1 {
    sequence: u16,
    kind: NativeRetrievalExchangeKindV1,
    request: Vec<u8>,
    request_digest: String,
    reply: Option<Vec<u8>>,
    reply_digest: Option<String>,
}

impl NativeRetrievalExchangeV1 {
    pub fn sequence(&self) -> u16 {
        self.sequence
    }
    pub fn kind(&self) -> NativeRetrievalExchangeKindV1 {
        self.kind
    }
    pub fn request_bytes(&self) -> &[u8] {
        &self.request
    }
    pub fn request_digest(&self) -> &str {
        &self.request_digest
    }
    pub fn reply_bytes(&self) -> Option<&[u8]> {
        self.reply.as_deref()
    }
    pub fn reply_digest(&self) -> Option<&str> {
        self.reply_digest.as_deref()
    }
    pub(super) fn pending(&self) -> bool {
        self.reply.is_none()
    }
}

/// One local response channel, bound to one original writer and persisted RPC.
/// Losing it leaves the exchange unresolved; it never authorizes retransmission.
pub struct NativeRetrievalExchangeTicketV1 {
    owner: Arc<()>,
    native_request_id: String,
    intent_digest: String,
    sequence: u16,
    request_digest: String,
}

impl std::fmt::Debug for NativeRetrievalExchangeTicketV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.write_str("NativeRetrievalExchangeTicketV1([LOCAL ONLY])")
    }
}

impl NativeRetrievalExchangeTicketV1 {
    pub fn sequence(&self) -> u16 {
        self.sequence
    }
}

#[derive(Deserialize, Serialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
enum Event {
    Begin {
        native_request_id: String,
        intent_digest: String,
        sequence: u16,
        exchange_kind: NativeRetrievalExchangeKindV1,
        request_digest: String,
        request: Vec<u8>,
    },
    Reply {
        native_request_id: String,
        intent_digest: String,
        sequence: u16,
        request_digest: String,
        reply_digest: String,
        reply: Vec<u8>,
    },
}

impl DurableInferenceControl {
    /// Consume Fresh and fsync the exact request before the host sends it.
    /// Any error consumes Fresh. No replacement initial ticket can be issued.
    pub fn begin_native_retrieval_exchange_v1(
        &mut self,
        first: NativeRetrievalFirstAttemptV1,
        request: Vec<u8>,
    ) -> Result<NativeRetrievalExchangeTicketV1, Error> {
        let expected = first.intent().clone();
        let intent = self.consume_native_retrieval_attempt_v1(
            first,
            expected.request(),
            expected.operation_id(),
        )?;
        self.begin_retrieval_exchange(intent, NativeRetrievalExchangeKindV1::Initial, request)
    }

    /// Persist a fresh *read-only status* RPC, retaining the original body and
    /// operation from this owner. The current access generation is independent.
    pub fn begin_native_retrieval_history_v1(
        &mut self,
        native_request_id: &str,
        request: Vec<u8>,
    ) -> Result<NativeRetrievalExchangeTicketV1, Error> {
        self.require_retrieval_writer()?;
        let intent = self
            .native_retrieval_intent_v1(native_request_id)?
            .ok_or(Error::RequestNotFound)?
            .clone();
        self.begin_retrieval_exchange(intent, NativeRetrievalExchangeKindV1::History, request)
    }

    fn begin_retrieval_exchange(
        &mut self,
        intent: NativeRetrievalIntentV1,
        kind: NativeRetrievalExchangeKindV1,
        request: Vec<u8>,
    ) -> Result<NativeRetrievalExchangeTicketV1, Error> {
        wire::validate_request(kind, &intent, &request)?;
        let previous = self
            .native_retrieval
            .exchanges
            .get(&intent.request().request_id);
        let count = previous.map_or(0, Vec::len);
        if count >= MAX_EXCHANGES {
            return Err(Error::CapacityExceeded);
        }
        if kind == NativeRetrievalExchangeKindV1::Initial && count != 0 {
            return Err(Error::Conflict);
        }
        let ticket = NativeRetrievalExchangeTicketV1 {
            owner: Arc::clone(&self.native_retrieval.identity),
            native_request_id: intent.request().request_id.clone(),
            intent_digest: intent.intent_digest().to_string(),
            sequence: (count + 1) as u16,
            request_digest: Digest32::of_bytes(&request).to_string(),
        };
        self.commit_retrieval_exchange(Event::Begin {
            native_request_id: ticket.native_request_id.clone(),
            intent_digest: ticket.intent_digest.clone(),
            sequence: ticket.sequence,
            exchange_kind: kind,
            request_digest: ticket.request_digest.clone(),
            request,
        })?;
        Ok(ticket)
    }

    /// Persist before handing any Context to the next host boundary. A failure
    /// must still return the already-received typed ACK in the host's carrier.
    pub fn record_native_retrieval_reply_v1(
        &mut self,
        ticket: NativeRetrievalExchangeTicketV1,
        reply: Vec<u8>,
    ) -> Result<(), Error> {
        self.record_native_retrieval_reply_with_receipt_v1(ticket, reply)
            .map(|_| ())
    }

    /// Retain a non-reconstructible receipt at the successful fsync boundary.
    /// The unchanged Reply event contains local custody bytes, not authority.
    /// No receipt is returned when persistence fails or its outcome is unknown.
    pub fn record_native_retrieval_reply_with_receipt_v1(
        &mut self,
        ticket: NativeRetrievalExchangeTicketV1,
        reply: Vec<u8>,
    ) -> Result<NativeRetrievalReplyReceiptV1, Error> {
        self.require_retrieval_writer()?;
        if !Arc::ptr_eq(&ticket.owner, &self.native_retrieval.identity) {
            return Err(Error::Conflict);
        }
        validate_reply(&reply)?;
        let kind = self
            .native_retrieval_exchange_v1(&ticket.native_request_id, ticket.sequence)?
            .ok_or(Error::RequestNotFound)?
            .kind();
        let reply_digest = Digest32::of_bytes(&reply).to_string();
        self.commit_retrieval_exchange(Event::Reply {
            native_request_id: ticket.native_request_id.clone(),
            intent_digest: ticket.intent_digest.clone(),
            sequence: ticket.sequence,
            request_digest: ticket.request_digest.clone(),
            reply_digest: reply_digest.clone(),
            reply,
        })?;
        Ok(NativeRetrievalReplyReceiptV1::after_commit(
            ticket,
            kind,
            reply_digest,
        ))
    }

    /// Original custody only; neither these bytes nor None permit another read.
    pub fn native_retrieval_exchange_v1(
        &self,
        native_request_id: &str,
        sequence: u16,
    ) -> Result<Option<&NativeRetrievalExchangeV1>, Error> {
        self.native_retrieval_intent_v1(native_request_id)?
            .ok_or(Error::RequestNotFound)?;
        Ok(sequence.checked_sub(1).and_then(|index| {
            self.native_retrieval
                .exchanges
                .get(native_request_id)?
                .get(usize::from(index))
        }))
    }

    fn commit_retrieval_exchange(&mut self, event: Event) -> Result<(), Error> {
        let encoded = format!(
            "{JOURNAL_PREFIX}{}\n",
            serde_json::to_string(&event)
                .map_err(|_| Error::CorruptJournal("retrieval exchange encode"))?
        );
        if encoded.len() > REPLY_RESERVE_BYTES as usize {
            return Err(Error::CapacityExceeded);
        }
        let mut next = self.native_retrieval.clone();
        next.apply_exchange(event)?;
        let reserved = self
            .capture
            .pending_response_bytes()
            .checked_add(self.neuron.pending_receipt_bytes())
            .and_then(|bytes| bytes.checked_add(next.pending_response_bytes()))
            .ok_or(Error::ArithmeticOverflow)?;
        self.append_with_reserved_bytes(&encoded, reserved)?;
        self.native_retrieval = next;
        Ok(())
    }
}

impl NativeRetrievalJournal {
    pub(in crate::durable_control) fn replay_exchange(&mut self, json: &str) -> Result<(), Error> {
        if json.len() + JOURNAL_PREFIX.len() + 1 > REPLY_RESERVE_BYTES as usize {
            return Err(Error::CapacityExceeded);
        }
        let event = serde_json::from_str(json)
            .map_err(|_| Error::CorruptJournal("retrieval exchange decode"))?;
        self.apply_exchange(event)
    }

    fn apply_exchange(&mut self, event: Event) -> Result<(), Error> {
        let (id, digest) = match &event {
            Event::Begin {
                native_request_id,
                intent_digest,
                ..
            }
            | Event::Reply {
                native_request_id,
                intent_digest,
                ..
            } => (native_request_id, intent_digest),
        };
        let intent = self.records.get(id).ok_or(Error::RequestNotFound)?;
        if intent.intent_digest() != digest {
            return Err(Error::Conflict);
        }
        let records = self.exchanges.entry(id.clone()).or_default();
        match event {
            Event::Begin {
                sequence,
                exchange_kind,
                request_digest,
                request,
                ..
            } => {
                wire::validate_request(exchange_kind, intent, &request)?;
                if records.len() >= MAX_EXCHANGES
                    || usize::from(sequence) != records.len() + 1
                    || (exchange_kind == NativeRetrievalExchangeKindV1::Initial
                        && !records.is_empty())
                    || request_digest != Digest32::of_bytes(&request).to_string()
                {
                    return Err(Error::Conflict);
                }
                records.push(NativeRetrievalExchangeV1 {
                    sequence,
                    kind: exchange_kind,
                    request,
                    request_digest,
                    reply: None,
                    reply_digest: None,
                });
            }
            Event::Reply {
                sequence,
                request_digest,
                reply_digest,
                reply,
                ..
            } => {
                validate_reply(&reply)?;
                let record = sequence
                    .checked_sub(1)
                    .and_then(|index| records.get_mut(usize::from(index)))
                    .ok_or(Error::RequestNotFound)?;
                if record.reply.is_some()
                    || record.request_digest != request_digest
                    || reply_digest != Digest32::of_bytes(&reply).to_string()
                {
                    return Err(Error::Conflict);
                }
                record.reply = Some(reply);
                record.reply_digest = Some(reply_digest);
            }
        }
        Ok(())
    }
}

fn validate_reply(bytes: &[u8]) -> Result<(), Error> {
    if bytes.is_empty() || bytes.len() > MAX_REPLY_BYTES {
        return Err(Error::CapacityExceeded);
    }
    let value: serde_json::Value = serde_json::from_slice(bytes)
        .map_err(|_| Error::CorruptJournal("retrieval reply bytes"))?;
    if !value.is_object() {
        return Err(Error::CorruptJournal("retrieval reply object"));
    }
    Ok(())
}

#[cfg(test)]
#[path = "native_retrieval_exchange_tests.rs"]
mod tests;
