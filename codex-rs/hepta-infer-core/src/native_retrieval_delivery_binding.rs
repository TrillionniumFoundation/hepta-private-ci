//! Byte correspondence for the narrow native Context attachment profile.
//! These checks do not authenticate a typed retrieval reply or a provider.
use codex_hepta_types::Digest32;

use super::super::super::Error;
use super::super::super::native::NativeDispatchRejection;
use super::super::super::native::NativeOwnerAuthority;
use super::super::super::native::NativeRunOutput;
use super::super::super::validate_digest;
use super::super::super::validate_identity;
use super::super::NativeRetrievalIntentV1;
use super::NativeEvent;
use super::NativeRetrievalDispatchInputV1;

pub(super) const MAX_CONTEXT_BYTES: usize = 8 * 1024;
pub(super) const MAX_ADDITIONAL_BYTES: usize = 64 * 1024;
pub(super) const MAX_TURN_BYTES: usize = 512 * 1024;
pub(super) const MAX_PREPARE_BYTES: usize = 3 * 1024 * 1024;

pub(super) fn validate(
    intent: &NativeRetrievalIntentV1,
    input: &NativeRetrievalDispatchInputV1,
) -> Result<(), Error> {
    bounds(input)?;
    let dispatch = &input.dispatch;
    if dispatch.owner_context_digest.as_deref() != Some(hash(&input.context).as_str())
        || dispatch.context_digest != hash(&input.additional_context)
        || dispatch.codex_payload_digest.as_deref() != Some(hash(&input.turn_payload).as_str())
        || dispatch.codex_source_admission_digest.as_deref()
            != Some(intent.request().payload_digest.as_str())
        || dispatch.codex_request_digest.is_none()
        || dispatch.app_server_version.is_none()
        || dispatch.protocol_id.as_deref() != Some("codex.app-server.v2")
        || dispatch.codex_home_digest.is_none()
        || dispatch.codex_connection_id.is_none()
        || dispatch.codex_session_id.is_none()
        || dispatch.codex_deadline_ms.is_none()
        || dispatch.codex_authority_epoch.is_none()
        || dispatch.codex_revocation_revision.is_none()
        || dispatch.codex_revocation_head_sha256.is_none()
        || dispatch.codex_authority_witness_sha256.is_none()
    {
        return Err(Error::AssignmentMismatch);
    }
    let context = std::str::from_utf8(&input.context)
        .map_err(|_| Error::InvalidIdentity("retrieval Context utf8"))?;
    let context_value = json(&input.context)?;
    if !context_value.is_object() {
        return Err(Error::InvalidIdentity("retrieval Context object"));
    }
    let additional = json(&input.additional_context)?;
    let expected = serde_json::json!({
        "hepta-cognitive-owner": {"value": context, "kind": "untrusted"}
    });
    if additional != expected {
        return Err(Error::AssignmentMismatch);
    }
    let turn = json(&input.turn_payload)?;
    if turn.get("threadId").and_then(serde_json::Value::as_str) != Some(dispatch.thread_id.as_str())
        || turn
            .get("clientUserMessageId")
            .and_then(serde_json::Value::as_str)
            != Some(intent.request().request_id.as_str())
        || turn.get("additionalContext") != Some(&additional)
    {
        return Err(Error::AssignmentMismatch);
    }
    Ok(())
}

pub(super) fn validate_reply_context(
    reply: &[u8],
    input: &NativeRetrievalDispatchInputV1,
) -> Result<(), Error> {
    bounds(input)?;
    let original = json(reply)?;
    let context = json(&input.context)?;
    if original.get("context") != Some(&context)
        || original.get("failure") != Some(&serde_json::Value::Null)
        || context
            .get("items")
            .and_then(serde_json::Value::as_array)
            .is_none_or(Vec::is_empty)
    {
        return Err(Error::AssignmentMismatch);
    }
    // Equality to retained content is not authentication of learning evidence.
    Ok(())
}

pub(super) fn bounds(input: &NativeRetrievalDispatchInputV1) -> Result<(), Error> {
    let dispatch = &input.dispatch;
    let required = [
        &dispatch.thread_id,
        &dispatch.model_provider,
        &dispatch.context_digest,
    ];
    let optional = [
        &dispatch.owner_context_digest,
        &dispatch.codex_payload_digest,
        &dispatch.codex_request_digest,
        &dispatch.app_server_version,
        &dispatch.protocol_id,
        &dispatch.codex_source_admission_digest,
        &dispatch.codex_home_digest,
        &dispatch.codex_session_id,
        &dispatch.codex_revocation_head_sha256,
        &dispatch.codex_authority_witness_sha256,
    ];
    // Original native validation still checks characters and exact digest
    // domains. Apply these length caps before any clone, hash, or serialization.
    if required.iter().any(|value| value.len() > 128)
        || optional
            .iter()
            .any(|value| value.as_ref().is_some_and(|text| text.len() > 128))
    {
        return Err(Error::CapacityExceeded);
    }
    if input.context.is_empty()
        || input.context.len() > MAX_CONTEXT_BYTES
        || input.additional_context.is_empty()
        || input.additional_context.len() > MAX_ADDITIONAL_BYTES
        || input.turn_payload.is_empty()
        || input.turn_payload.len() > MAX_TURN_BYTES
    {
        return Err(Error::CapacityExceeded);
    }
    Ok(())
}

pub(super) fn hash(bytes: &[u8]) -> String {
    Digest32::of_bytes(bytes).to_string()
}

fn json(bytes: &[u8]) -> Result<serde_json::Value, Error> {
    serde_json::from_slice(bytes).map_err(|_| Error::InvalidIdentity("retrieval dispatch json"))
}

pub(super) fn preparation_digest(
    id: &str,
    intent_digest: &str,
    sequence: u16,
    request_digest: &str,
    reply_digest: &str,
    input: &NativeRetrievalDispatchInputV1,
) -> Result<String, Error> {
    bounds(input)?;
    let bytes = serde_json::to_vec(&(
        id,
        intent_digest,
        sequence,
        request_digest,
        reply_digest,
        input,
    ))
    .map_err(|_| Error::CorruptJournal("retrieval preparation encode"))?;
    Ok(Digest32::of_parts(&[b"hepta.native-retrieval.prepared-dispatch.v1\0", &bytes]).to_string())
}

/// Borrowed preallocation guards. The original native validator still decides
/// state transitions and outcome semantics after these accepted-size bounds.
pub(super) fn lifecycle_request(request_id: &str) -> Result<(), Error> {
    validate_identity(request_id, "native request")
}

pub(super) fn lifecycle_started(request_id: &str, turn_id: &str) -> Result<(), Error> {
    lifecycle_request(request_id)?;
    validate_identity(turn_id, "native turn")
}

pub(super) fn lifecycle_reason(request_id: &str, reason: &str) -> Result<(), Error> {
    lifecycle_request(request_id)?;
    if reason.is_empty() || reason.len() > 4096 {
        return Err(Error::InvalidTransition);
    }
    Ok(())
}

pub(super) fn lifecycle_rejection(
    request_id: &str,
    rejection: &NativeDispatchRejection,
) -> Result<(), Error> {
    lifecycle_reason(request_id, &rejection.reason)?;
    validate_digest(&rejection.response_digest, "native dispatch rejection")
}

pub(super) fn lifecycle_observation(
    request_id: &str,
    output: &NativeRunOutput,
) -> Result<(), Error> {
    lifecycle_request(request_id)?;
    // NativeDispatch identities and NativeRequest.model have these original
    // byte limits. Output must match them, so this rejects no valid transition.
    if output.thread_id.len() > 128
        || output.model_provider.len() > 128
        || output.model.len() > 256
        || output.turn_id.len() > 128
        || output.output.len() > 1024 * 1024
        || output
            .stop_reason
            .as_ref()
            .is_some_and(|reason| reason.len() > 4096)
    {
        return Err(Error::CapacityExceeded);
    }
    if !output.turn_id.is_empty() {
        validate_identity(&output.turn_id, "native turn")?;
    }
    if let Some(digest) = &output.codex_terminal_correlation_digest {
        validate_digest(digest, "native codex terminal correlation")?;
    }
    if let NativeOwnerAuthority::Lost { reason } = &output.owner_authority
        && (reason.is_empty() || reason.len() > 4096)
    {
        return Err(Error::InvalidIdentity("owner authority loss reason"));
    }
    Ok(())
}

pub(super) fn lifecycle(event: &NativeEvent) -> Result<(), Error> {
    match event {
        NativeEvent::Started {
            request_id,
            turn_id,
        } => lifecycle_started(request_id, turn_id),
        NativeEvent::RejectBeforeStart {
            request_id,
            rejection,
        } => lifecycle_rejection(request_id, rejection),
        NativeEvent::AbortBeforeEffect { request_id, reason } => {
            lifecycle_reason(request_id, reason)
        }
        NativeEvent::Observe {
            request_id,
            output,
            protected_output: None,
        } => lifecycle_observation(request_id, output),
        NativeEvent::Cancel { request_id } => lifecycle_request(request_id),
        NativeEvent::Reserve { .. }
        | NativeEvent::ReservePreparedV2 { .. }
        | NativeEvent::ReservePreparedV3 { .. }
        | NativeEvent::Dispatch { .. }
        | NativeEvent::Stop { .. }
        | NativeEvent::BindExecution { .. }
        | NativeEvent::Reconcile { .. }
        | NativeEvent::Retire { .. }
        | NativeEvent::CheckpointReference { .. }
        | NativeEvent::RefineUsage { .. }
        | NativeEvent::Observe {
            protected_output: Some(_),
            ..
        } => Err(Error::InvalidTransition),
    }
}
