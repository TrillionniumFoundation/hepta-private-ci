//! A local receipt minted only after the original Reply append/fsync.
//! It proves custody in this live writer, never an authenticated Agentd ACK,
//! a Context lease, a provider outcome, or permission for a physical send.
use std::sync::Arc;

use codex_hepta_types::Digest32;

use super::super::super::DurableInferenceControl;
use super::super::super::Error;
use super::NativeRetrievalExchangeKindV1;
use super::NativeRetrievalExchangeTicketV1;
use super::NativeRetrievalIntentV1;

/// Deliberately non-Clone and non-serializable. Cold history can expose bytes,
/// but cannot recreate this live writer's receipt.
pub struct NativeRetrievalReplyReceiptV1 {
    owner: Arc<()>,
    native_request_id: String,
    intent_digest: String,
    sequence: u16,
    kind: NativeRetrievalExchangeKindV1,
    request_digest: String,
    reply_digest: String,
}

impl std::fmt::Debug for NativeRetrievalReplyReceiptV1 {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        formatter.write_str("NativeRetrievalReplyReceiptV1([LOCAL CUSTODY ONLY])")
    }
}

impl NativeRetrievalReplyReceiptV1 {
    pub fn native_request_id(&self) -> &str {
        &self.native_request_id
    }

    pub fn sequence(&self) -> u16 {
        self.sequence
    }

    pub fn kind(&self) -> NativeRetrievalExchangeKindV1 {
        self.kind
    }

    pub fn request_digest(&self) -> &str {
        &self.request_digest
    }

    pub fn reply_digest(&self) -> &str {
        &self.reply_digest
    }

    pub(super) fn after_commit(
        ticket: NativeRetrievalExchangeTicketV1,
        kind: NativeRetrievalExchangeKindV1,
        reply_digest: String,
    ) -> Self {
        Self {
            owner: ticket.owner,
            native_request_id: ticket.native_request_id,
            intent_digest: ticket.intent_digest,
            sequence: ticket.sequence,
            kind,
            request_digest: ticket.request_digest,
            reply_digest,
        }
    }
}

impl DurableInferenceControl {
    /// Compare full bounded caller data with the original retained exchange.
    /// This is a read-only live-custody check. It does not revalidate Agentd
    /// permission or Memory, reopen a writer, mint a lease, or authorize a send.
    pub fn validate_native_retrieval_reply_receipt_v1(
        &self,
        receipt: &NativeRetrievalReplyReceiptV1,
        intent: &NativeRetrievalIntentV1,
        request: &[u8],
        reply: &[u8],
    ) -> Result<(), Error> {
        if request.is_empty()
            || request.len() > super::MAX_REQUEST_BYTES
            || reply.is_empty()
            || reply.len() > super::MAX_REPLY_BYTES
        {
            return Err(Error::CapacityExceeded);
        }
        self.require_retrieval_writer()?;
        if !Arc::ptr_eq(&receipt.owner, &self.native_retrieval.identity)
            || receipt.native_request_id != intent.request().request_id
            || receipt.intent_digest != intent.intent_digest()
        {
            return Err(Error::Conflict);
        }
        let original = self
            .native_retrieval_intent_v1(&receipt.native_request_id)?
            .ok_or(Error::RequestNotFound)?;
        if original != intent {
            return Err(Error::Conflict);
        }
        let record = self
            .native_retrieval_exchange_v1(&receipt.native_request_id, receipt.sequence)?
            .ok_or(Error::RequestNotFound)?;
        if record.kind() != receipt.kind
            || record.request_bytes() != request
            || record.reply_bytes() != Some(reply)
            || record.request_digest() != receipt.request_digest
            || record.reply_digest() != Some(receipt.reply_digest.as_str())
            || Digest32::of_bytes(request).to_string() != receipt.request_digest
            || Digest32::of_bytes(reply).to_string() != receipt.reply_digest
        {
            return Err(Error::Conflict);
        }
        Ok(())
    }
}
