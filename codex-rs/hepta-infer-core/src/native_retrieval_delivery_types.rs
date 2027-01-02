//! Bounded preparation bytes and one local physical-send handoff.
//! Custody is not Agentd permission, a Context lease, FinalUse, or an outcome.
use std::sync::Arc;

use serde::Deserialize;
use serde::Serialize;

use super::super::super::native::NativeDispatch;
use super::super::super::native::NativeRunRecord;

/// Bytes constructed by the actual host from the retained typed Context and
/// its exact turn/start params. The owner checks bounded byte correspondence;
/// the host must still check the original ACK, lease, deadline and FinalUse.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NativeRetrievalDispatchInputV1 {
    pub dispatch: NativeDispatch,
    pub context: Vec<u8>,
    pub additional_context: Vec<u8>,
    pub turn_payload: Vec<u8>,
}

/// Original prepared facts and current native lifecycle state. Cloning these
/// facts never recreates a physical-send handoff.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NativeRetrievalPreparedDispatchV1 {
    pub(super) native_request_id: String,
    pub(super) intent_digest: String,
    pub(super) sequence: u16,
    pub(super) request_digest: String,
    pub(super) reply_digest: String,
    pub(super) preparation_digest: String,
    pub(super) input: NativeRetrievalDispatchInputV1,
    pub(super) dispatch_revision: u64,
    pub(super) current: NativeRunRecord,
}

impl NativeRetrievalPreparedDispatchV1 {
    pub fn native_request_id(&self) -> &str {
        &self.native_request_id
    }
    pub fn intent_digest(&self) -> &str {
        &self.intent_digest
    }
    pub fn sequence(&self) -> u16 {
        self.sequence
    }
    pub fn request_digest(&self) -> &str {
        &self.request_digest
    }
    pub fn reply_digest(&self) -> &str {
        &self.reply_digest
    }
    pub fn preparation_digest(&self) -> &str {
        &self.preparation_digest
    }
    pub fn input(&self) -> &NativeRetrievalDispatchInputV1 {
        &self.input
    }
    /// Original Dispatch revision recovered from the existing Prepare event.
    pub fn dispatch_revision(&self) -> u64 {
        self.dispatch_revision
    }
    pub fn current(&self) -> &NativeRunRecord {
        &self.current
    }
}

/// Minted only after the dedicated Prepare append/fsync. Non-Clone and without
/// a public constructor or deserializer. Drop, scope errors and cold recovery
/// cannot reissue it. The actual host must consume it immediately before send
/// after revalidating the *original* monotonic window and current authorities.
pub struct NativeRetrievalSendProofV1 {
    pub(super) owner: Arc<()>,
    pub(super) native_request_id: String,
    pub(super) preparation_digest: String,
    pub(super) native_revision: u64,
}

impl std::fmt::Debug for NativeRetrievalSendProofV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.write_str("NativeRetrievalSendProofV1([LOCAL ONE-SHOT ONLY])")
    }
}

#[derive(Debug)]
pub enum NativeRetrievalPreparedV1 {
    Fresh {
        record: NativeRetrievalPreparedDispatchV1,
        proof: NativeRetrievalSendProofV1,
    },
    /// Observation only, including an exact retry in the original live owner.
    Existing(NativeRetrievalPreparedDispatchV1),
}
