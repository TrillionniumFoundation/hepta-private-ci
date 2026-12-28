//! Source-era Notes replace observations had no terminal-journal envelope.
//! Reading these bytes never reconstructs a final-use grant or retirement permit.

use super::*;

/// Call only for an event already paired with its verified immutable outbox
/// and operation ledger. Reconstructing the canonical Notes intent binds the
/// original operation, destination, payload, scope, predecessor and policy.
/// Raw observations carry no historical operation_digest and cannot be used
/// where the current terminal-journal authorization binding is required.
pub(crate) fn legacy_terminal_receipt(
    topic: &str,
    semantic_sha256: &Sha256Digest,
    subject_id: &str,
    policy_generation: u64,
    payload: &str,
    evidence: &str,
) -> Result<NotesTerminalReceipt, String> {
    if topic != NOTES_REPLACE_TOPIC_V1 {
        return Err("legacy Notes observation targets another topic".into());
    }
    if payload.is_empty() || payload.len() > NOTES_REQUEST_MAX_BYTES {
        return Err("legacy Notes original payload bound".into());
    }
    let parsed: NotesReplace =
        serde_json::from_str(payload).map_err(|_| "invalid legacy Notes original payload")?;
    let intent = notes_operation_intent(
        &parsed.target,
        payload,
        StableId::new(subject_id).map_err(|error| error.to_string())?,
        Generation::new(policy_generation).map_err(|error| error.to_string())?,
    )?;
    if intent.semantic_digest().to_string() != semantic_sha256.as_str() {
        return Err("legacy Notes observation differs from the original durable operation".into());
    }
    NotesTerminalReceipt::from_json(payload, evidence)
}
