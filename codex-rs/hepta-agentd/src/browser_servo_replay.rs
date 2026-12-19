//! Observation of an exact retained Browser operation without another FinalUse.

use serde_json::Map;
use serde_json::Value;

use super::BrowserFinalUseInvocation;
use super::BrowserServoError;
use super::DecodedFrame;
use super::browser_witness_digest;
use super::parse_hex_32;
use super::positive_u64;
use super::require_plain_object;
use super::stable_id;

pub(super) fn result(
    frame: DecodedFrame,
    request_id: &str,
    input: &Value,
    invocation: &BrowserFinalUseInvocation,
) -> Result<Value, BrowserServoError> {
    if frame.kind != "operation_replay" || frame.request_id != request_id {
        return Err(BrowserServoError::Protocol(
            "Browser did not return the matching stored-operation observation".into(),
        ));
    }
    let payload = require_plain_object(&frame.payload, "Browser replay payload")?;
    exact_keys(payload, &["record", "result"])?;
    let record = require_plain_object(
        payload
            .get("record")
            .ok_or_else(|| invalid("missing retained record"))?,
        "Browser retained record",
    )?;
    exact_keys(
        record,
        &[
            "kind",
            "profileId",
            "principalId",
            "profileGeneration",
            "operationId",
            "requestDigest",
            "finalPayloadDigest",
            "semanticDigest",
            "authorityEpoch",
            "verifiedUseTokenWitnessDigest",
        ],
    )?;
    if text(record, "kind")? != "BrowserStoredOperationV1" {
        return Err(invalid("unsupported retained record kind"));
    }
    let input = require_plain_object(input, "Browser replay input")?;
    for field in ["profileId", "principalId", "operationId"] {
        let expected = text(input, field)?;
        stable_id(expected, field)?;
        if text(record, field)? != expected {
            return Err(invalid(
                "retained record identity drifted from the requested operation",
            ));
        }
    }
    if positive_u64(
        record.get("profileGeneration"),
        "retained profile generation",
    )? != positive_u64(input.get("generation"), "requested profile generation")?
    {
        return Err(invalid("retained profile generation drifted"));
    }
    let binding = &invocation.binding;
    let grant = &invocation.signed_grant.grant;
    if text(record, "principalId")? != binding.subject_id
        || grant.binding.subject_id != binding.subject_id
        || grant.binding.destination_id != binding.destination_id
        || grant.binding.request_sha256 != binding.request_sha256
        || grant.binding.scope_sha256 != binding.scope_sha256
        || grant.binding.payload_sha256 != binding.payload_sha256
    {
        return Err(invalid(
            "retained observation does not use the original FinalUse binding",
        ));
    }
    let request_digest = nonzero_digest(record, "requestDigest")?;
    let payload_digest = nonzero_digest(record, "finalPayloadDigest")?;
    if request_digest != binding.request_sha256
        || payload_digest != binding.payload_sha256
        || payload_digest != nonzero_digest(input, "finalPayloadDigest")?
    {
        return Err(invalid("retained request or payload digest drifted"));
    }
    let epoch = positive_u64(record.get("authorityEpoch"), "retained authority epoch")?;
    if epoch != grant.authority_epoch
        || epoch != positive_u64(input.get("authorityEpoch"), "requested authority epoch")?
    {
        return Err(invalid("retained authority epoch drifted"));
    }
    let expected_witness =
        browser_witness_digest(&request_digest, &grant.grant_id, &grant.nonce, epoch);
    if nonzero_digest(record, "verifiedUseTokenWitnessDigest")? != expected_witness {
        return Err(invalid(
            "retained witness does not bind the original grant identity",
        ));
    }
    let semantic_digest = nonzero_digest(record, "semanticDigest")?;
    let value = payload
        .get("result")
        .ok_or_else(|| invalid("missing retained receipt"))?;
    let receipt = require_plain_object(value, "Browser retained receipt")?;
    exact_keys(
        receipt,
        &[
            "kind",
            "profileId",
            "operationId",
            "semanticDigest",
            "status",
            "outcomeDigest",
            "terminalObserved",
            "observationReason",
            "networkAuthority",
            "filesystemAuthority",
            "credentialExportAuthority",
        ],
    )?;
    if text(receipt, "kind")? != "BrowserEffectObservationV1"
        || text(receipt, "profileId")? != text(record, "profileId")?
        || text(receipt, "operationId")? != text(record, "operationId")?
        || nonzero_digest(receipt, "semanticDigest")? != semantic_digest
    {
        return Err(invalid("receipt does not bind the retained operation"));
    }
    match receipt.get("terminalObserved") {
        Some(Value::Bool(true)) => {
            if !matches!(text(receipt, "status")?, "succeeded" | "failed") {
                return Err(invalid("retained terminal receipt has invalid status"));
            }
            nonzero_digest(receipt, "outcomeDigest")?;
        }
        Some(Value::Bool(false)) => {
            if text(receipt, "status")? != "indeterminate"
                || receipt.get("outcomeDigest") != Some(&Value::Null)
            {
                return Err(invalid(
                    "retained pending receipt was converted into a terminal result",
                ));
            }
        }
        _ => return Err(invalid("retained receipt lacks terminal observation state")),
    }
    let reason = text(receipt, "observationReason")?;
    if reason.is_empty() || reason.len() > 512 {
        return Err(invalid("retained observation reason exceeds its bound"));
    }
    for field in [
        "networkAuthority",
        "filesystemAuthority",
        "credentialExportAuthority",
    ] {
        if receipt.get(field) != Some(&Value::Bool(false)) {
            return Err(invalid("retained observation cannot grant authority"));
        }
    }
    // This verifies a saved observation of the original identity. It does not
    // claim/re-enter a grant, assert non-entry, or authorize another dispatch.
    Ok(value.clone())
}

fn exact_keys(value: &Map<String, Value>, keys: &[&str]) -> Result<(), BrowserServoError> {
    if value.len() != keys.len() || keys.iter().any(|key| !value.contains_key(*key)) {
        return Err(invalid(
            "retained observation has missing or unknown fields",
        ));
    }
    Ok(())
}

fn text<'a>(value: &'a Map<String, Value>, field: &str) -> Result<&'a str, BrowserServoError> {
    value.get(field).and_then(Value::as_str).ok_or_else(|| {
        BrowserServoError::Protocol(format!("retained Browser {field} must be a string"))
    })
}

fn nonzero_digest(value: &Map<String, Value>, field: &str) -> Result<[u8; 32], BrowserServoError> {
    let digest = parse_hex_32(text(value, field)?, field)?;
    if digest == [0; 32] {
        return Err(invalid("retained Browser digest must be nonzero"));
    }
    Ok(digest)
}

fn invalid(message: &str) -> BrowserServoError {
    BrowserServoError::BindingMismatch(message.into())
}
