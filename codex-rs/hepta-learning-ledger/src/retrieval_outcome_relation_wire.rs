//! Bounded decoder for existing Agentd capture v2. Shared selector identity
//! comes from contracts; no Agentd runtime dependency or transport grant exists.

use codex_hepta_cognitive_types::native_retrieval_selector_binding_digest_v1;
use codex_hepta_contracts::CognitiveRetrievalAssignmentSelectorV1;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;

use super::ProductionLedgerError as Error;

#[path = "retrieval_outcome_relation_terminal.rs"]
mod terminal;

const CAPTURE_DOMAIN: &[u8] = b"hepta.agentd.native-retrieval-terminal-capture.v2\0";
const RELATION_DOMAIN: &[u8] = b"hepta.agentd.native-retrieval-terminal-outcome-relation.v2\0";

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct CaptureWire {
    schema_version: u32,
    terminal_v1_bytes: Vec<u8>,
    pub(super) retrieval: CurrentWire,
    native_use: NativeUseWire,
    pub(super) learning_ledger_binding_digest: String,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub(super) struct CurrentWire {
    schema_version: u32,
    pub(super) selector: CognitiveRetrievalAssignmentSelectorV1,
    pub(super) witness_sequence: u64,
    pub(super) witness_chain_digest: String,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct NativeUseWire {
    native_request_id: String,
    physical_record_digest: String,
    selector_binding_digest: String,
    native_request_digest: String,
    native_dispatch_digest: String,
    owner_context_digest: String,
    additional_context_digest: String,
    dispatch_revision: u64,
    started_revision: u64,
    terminal_revision: u64,
}

pub(super) struct Capture {
    pub(super) wire: CaptureWire,
    pub(super) terminal: terminal::TerminalCapture,
}

pub(super) fn decode(bytes: &[u8]) -> Result<Capture, Error> {
    if bytes.len() > 32 * 1024 {
        return Err(Error::Binding("retrieval relation capture bounds"));
    }
    let body = bytes
        .strip_prefix(CAPTURE_DOMAIN)
        .ok_or(Error::Binding("retrieval relation capture domain"))?;
    let wire: CaptureWire = serde_json::from_slice(body)
        .map_err(|_| Error::Binding("retrieval relation capture wire"))?;
    if wire.schema_version != 2
        || serde_json::to_vec(&wire).map_err(|_| Error::Binding("retrieval relation encoding"))?
            != body
    {
        return Err(Error::Binding("retrieval relation canonical capture"));
    }
    let current = &wire.retrieval;
    let selector = &current.selector;
    selector
        .validate()
        .map_err(|_| Error::Binding("retrieval relation selector"))?;
    digest(&wire.learning_ledger_binding_digest)?;
    digest(&current.witness_chain_digest)?;
    if current.schema_version != 1
        || current.witness_sequence < selector.sequence
        || (current.witness_sequence == selector.sequence
            && current.witness_chain_digest != selector.chain_digest)
    {
        return Err(Error::Binding("retrieval relation observed witness"));
    }
    let native = &wire.native_use;
    for text in [
        &native.physical_record_digest,
        &native.selector_binding_digest,
        &native.native_request_digest,
        &native.native_dispatch_digest,
        &native.owner_context_digest,
        &native.additional_context_digest,
    ] {
        digest(text)?;
    }
    let expected = native_retrieval_selector_binding_digest_v1(
        &native.native_request_id,
        native.dispatch_revision,
        &native.native_request_digest,
        &native.native_dispatch_digest,
        &native.owner_context_digest,
        selector,
    )
    .map_err(|_| Error::Binding("retrieval relation native selector binding"))?;
    if native.selector_binding_digest != expected.to_string()
        || native.started_revision <= native.dispatch_revision
        || native.terminal_revision <= native.started_revision
        || selector
            .published_context_digest
            .as_ref()
            .is_some_and(|published| published != &native.owner_context_digest)
    {
        return Err(Error::Binding("retrieval relation native Started binding"));
    }
    let terminal = terminal::decode(&wire.terminal_v1_bytes)?;
    if selector.owner_agent_id != terminal.agent_id
        || selector.owner_generation != terminal.spawn_generation
        || native.native_request_id != terminal.operation_id.as_str()
    {
        return Err(Error::Binding("retrieval relation native owner"));
    }
    // Native owner/additional context and Agentd context are different roles.
    // Native Started/Terminal revisions and Agentd run revisions are distinct.
    Ok(Capture { wire, terminal })
}

pub(super) fn digest(text: &str) -> Result<Digest32, Error> {
    let value = text
        .parse::<Digest32>()
        .map_err(|_| Error::Binding("retrieval relation digest"))?;
    if value.is_zero() || value.to_string() != text {
        return Err(Error::Binding("retrieval relation canonical digest"));
    }
    Ok(value)
}

pub(super) fn relation_payload(capture: Digest32, outcome: Digest32) -> Vec<u8> {
    let mut bytes = RELATION_DOMAIN.to_vec();
    bytes.extend_from_slice(capture.as_array());
    bytes.extend_from_slice(outcome.as_array());
    bytes
}
