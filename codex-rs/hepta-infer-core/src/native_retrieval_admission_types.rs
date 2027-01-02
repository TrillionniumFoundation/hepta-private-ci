//! Bounded original retrieval intent and a non-reconstructible local handoff.
use std::sync::Arc;

use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;

use super::super::Error;
use super::super::native::NativeRequest;
use super::super::validate_digest;
use super::super::validate_identity;

/// Original host inputs, not authenticated Agentd authority or a context lease.
/// Run fields describe the already-attached intelligence handoff; its context
/// digest is distinct from the retrieval Snapshot and Assignment episode.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NativeRetrievalInputV1 {
    pub query: String,
    pub limit: u16,
    pub ledger_binding_digest: String,
    pub run_id: String,
    pub run_revision: u64,
    pub run_context_digest: String,
    pub run_envelope_digest: String,
}

/// Facts read from the original journal. Clone is observation only: this type
/// has no constructor, Deserialize implementation, or first-attempt authority.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NativeRetrievalIntentV1 {
    pub(super) request: NativeRequest,
    pub(super) input: NativeRetrievalInputV1,
    pub(super) maximum_in_flight: usize,
    pub(super) operation_id: String,
    pub(super) retrieval_request_digest: String,
    pub(super) intent_digest: String,
}

impl NativeRetrievalIntentV1 {
    pub fn request(&self) -> &NativeRequest {
        &self.request
    }
    pub fn input(&self) -> &NativeRetrievalInputV1 {
        &self.input
    }
    pub fn operation_id(&self) -> &str {
        &self.operation_id
    }
    pub fn retrieval_request_digest(&self) -> &str {
        &self.retrieval_request_digest
    }
    pub fn intent_digest(&self) -> &str {
        &self.intent_digest
    }
}

/// Issued only after this owner's first admission fsync. Deliberately neither
/// Clone nor serializable; dropping it cannot authorize another Memory read.
pub struct NativeRetrievalFirstAttemptV1 {
    pub(super) owner: Arc<()>,
    pub(super) intent: NativeRetrievalIntentV1,
}

impl std::fmt::Debug for NativeRetrievalFirstAttemptV1 {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        formatter.write_str("NativeRetrievalFirstAttemptV1([LOCAL ONLY])")
    }
}

impl NativeRetrievalFirstAttemptV1 {
    pub fn intent(&self) -> &NativeRetrievalIntentV1 {
        &self.intent
    }
}

#[derive(Debug)]
pub enum NativeRetrievalAdmissionV1 {
    Fresh(NativeRetrievalFirstAttemptV1),
    /// An attempt may already have happened, including after a lost local ACK.
    /// This variant never grants an initial or repeated retrieval invocation.
    Existing(NativeRetrievalIntentV1),
}

pub(super) fn intent(
    request: &NativeRequest,
    input: &NativeRetrievalInputV1,
    maximum_in_flight: usize,
) -> Result<NativeRetrievalIntentV1, Error> {
    validate_identity(&request.request_id, "native request")?;
    validate_identity(&request.principal_id, "native principal")?;
    validate_digest(&request.payload_digest, "native payload")?;
    validate_identity(&input.run_id, "retrieval run")?;
    validate_digest(&input.ledger_binding_digest, "retrieval ledger")?;
    validate_digest(&input.run_context_digest, "retrieval run context")?;
    validate_digest(&input.run_envelope_digest, "retrieval run envelope")?;
    if request.worker_generation == 0
        || request.model.is_empty()
        || request.model.len() > 256
        || input.query.is_empty()
        || input.query.len() > 2048
        || !(1..=4).contains(&input.limit)
        || input.run_revision == 0
    {
        return Err(Error::InvalidIdentity("native retrieval input"));
    }
    if !(1..=256).contains(&maximum_in_flight) {
        return Err(Error::CapacityExceeded);
    }
    // Exact Agentd retrieval-input V2 framing, without an Agentd dependency.
    let request_digest = Digest32::of_parts(&[
        b"hepta.agentd.retrieval-input.v2\0",
        &(input.query.len() as u64).to_be_bytes(),
        input.query.as_bytes(),
        &input.limit.to_be_bytes(),
    ]);
    let encoded = serde_json::to_vec(&(request, input, maximum_in_flight))
        .map_err(|_| Error::CorruptJournal("retrieval intent encode"))?;
    let digest = Digest32::of_parts(&[b"hepta.native-retrieval.admission.v1\0", &encoded]);
    let operation =
        Digest32::of_parts(&[b"hepta.native-retrieval.operation.v1\0", digest.as_array()]);
    Ok(NativeRetrievalIntentV1 {
        request: request.clone(),
        input: input.clone(),
        maximum_in_flight,
        operation_id: format!("native.retrieval.v1:{operation}"),
        retrieval_request_digest: request_digest.to_string(),
        intent_digest: digest.to_string(),
    })
}
