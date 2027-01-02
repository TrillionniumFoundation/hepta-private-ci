//! Strict scope checks for retained schema-2 retrieval requests.
//! This projection grants no Agentd permission and authenticates no reply.
use serde::Deserialize;
use serde::Serialize;

use super::super::super::Error;
use super::super::NativeRetrievalIntentV1;

#[derive(Clone, Copy, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum NativeRetrievalExchangeKindV1 {
    Initial,
    History,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Frame {
    schema_version: u32,
    request_id: u64,
    spawn_generation: u64,
    method: Method,
}

#[derive(Deserialize)]
#[serde(tag = "type", rename_all = "snake_case", deny_unknown_fields)]
enum Method {
    CognitiveContextWithLearningV2 {
        operation_id: String,
        query: String,
        limit: u16,
        expected_ledger_binding_digest: String,
    },
    CognitiveRetrievalCommitStatusV2 {
        query: Query,
    },
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Query {
    ledger_binding_digest: String,
    original_body_generation: u64,
    operation_id: String,
    request_digest: String,
}

pub(super) fn validate_request(
    kind: NativeRetrievalExchangeKindV1,
    intent: &NativeRetrievalIntentV1,
    bytes: &[u8],
) -> Result<(), Error> {
    if bytes.is_empty() || bytes.len() > super::MAX_REQUEST_BYTES {
        return Err(Error::CapacityExceeded);
    }
    let frame: Frame = serde_json::from_slice(bytes)
        .map_err(|_| Error::CorruptJournal("retrieval request frame"))?;
    if frame.schema_version != 2 || frame.request_id == 0 || frame.spawn_generation == 0 {
        return Err(Error::InvalidIdentity("retrieval RPC header"));
    }
    let matched = match (kind, frame.method) {
        (
            NativeRetrievalExchangeKindV1::Initial,
            Method::CognitiveContextWithLearningV2 {
                operation_id,
                query,
                limit,
                expected_ledger_binding_digest,
            },
        ) => {
            frame.spawn_generation == intent.request().worker_generation
                && operation_id == intent.operation_id()
                && query == intent.input().query
                && limit == intent.input().limit
                && expected_ledger_binding_digest == intent.input().ledger_binding_digest
        }
        (
            NativeRetrievalExchangeKindV1::History,
            Method::CognitiveRetrievalCommitStatusV2 { query },
        ) => {
            query.original_body_generation == intent.request().worker_generation
                && query.operation_id == intent.operation_id()
                && query.request_digest == intent.retrieval_request_digest()
                && query.ledger_binding_digest == intent.input().ledger_binding_digest
        }
        (
            NativeRetrievalExchangeKindV1::Initial,
            Method::CognitiveRetrievalCommitStatusV2 { .. },
        )
        | (NativeRetrievalExchangeKindV1::History, Method::CognitiveContextWithLearningV2 { .. }) => {
            false
        }
    };
    if !matched {
        return Err(Error::Conflict);
    }
    Ok(())
}
