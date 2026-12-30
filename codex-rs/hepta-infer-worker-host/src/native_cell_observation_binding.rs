//! Exact joins against the existing durable owner; no DTO creates observation.
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_codex_adapter::request_digest;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::capture::native_capture_record_digest_v1;
use codex_hepta_infer_core::durable_control::native::NativeReservationState;
use codex_hepta_infer_core::durable_control::native::NativeRunRecord;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::E;
use super::super::NativeObservedTurnV1;

const MAX_REQUEST_BYTES: usize = 4096;

pub(super) fn stable_id(value: &str) -> Result<StableId, E> {
    StableId::new(value).map_err(|_| E::Binding("bounded Native identity"))
}

pub(super) fn unix_seconds() -> Result<i64, E> {
    let seconds = SystemTime::now().duration_since(UNIX_EPOCH)
        .map_err(|_| E::Clock)?.as_secs();
    i64::try_from(seconds).map_err(|_| E::Clock)
}

pub(super) fn complete_request_input(observed: &NativeObservedTurnV1) -> Result<Vec<i64>, E> {
    let bytes = observed.request_payload();
    if bytes.is_empty() || bytes.len() > MAX_REQUEST_BYTES
        || Digest32::of_bytes(bytes) != observed.binding().payload_digest
    {
        return Err(E::Binding("complete request bytes or 4096-byte input bound"));
    }
    // Exact byte/256 in raw Q24. This has no terminal-result feature leakage,
    // text-token meaning, clipping, hashing-to-features or hidden truncation.
    Ok(bytes.iter().map(|byte| i64::from(*byte) << 16).collect())
}

pub(super) fn original_record<'a>(
    observed: &NativeObservedTurnV1,
    control: &'a DurableInferenceControl,
) -> Result<(&'a NativeRunRecord, Digest32), E> {
    let intent = observed.binding();
    let binding = intent.app_server_binding.as_ref()
        .ok_or(E::Binding("original App Server binding"))?;
    let record = control.native_record(binding.client_user_message_id.as_str())
        .ok_or(E::Binding("original durable Native record"))?;
    let dispatch = record.dispatch.as_ref().ok_or(E::Binding("original dispatch"))?;
    let output = record.observation.as_ref().ok_or(E::Binding("original terminal output"))?;
    if record.state != NativeReservationState::Released
        || record.cancel_requested
        || record.pre_dispatch_stop.is_some()
        || record.dispatch_rejection.is_some()
        || !output.succeeded()
        || record.request.principal_id != observed.owner().as_str()
        || record.request.worker_generation != observed.generation()
        || binding.agent_generation.get() != observed.generation()
        || record.request.request_id != binding.client_user_message_id.as_str()
        || intent.thread_id.as_str() != dispatch.thread_id
        || dispatch.codex_payload_digest.as_deref() != Some(intent.payload_digest.to_string().as_str())
        || dispatch.codex_request_digest.as_deref() != Some(request_digest(intent).to_string().as_str())
        || dispatch.codex_source_admission_digest.as_deref()
            != Some(binding.source_admission_digest.to_string().as_str())
        || dispatch.codex_home_digest.as_deref() != Some(binding.codex_home_digest.to_string().as_str())
        || dispatch.codex_connection_id != Some(binding.connection_id)
        || dispatch.codex_session_id.as_deref() != Some(binding.session_id.as_str())
        || dispatch.codex_deadline_ms != Some(intent.deadline_ms)
        || dispatch.protocol_id.as_deref() != Some(binding.protocol_id.as_str())
        || dispatch.app_server_version.as_deref() != Some(binding.app_server_version.as_str())
        || record.request.payload_digest != binding.source_admission_digest.to_string()
        || dispatch.model_provider != output.model_provider
        || record.request.model != output.model
        || output.thread_id != intent.thread_id.as_str()
        || record.turn_id.as_deref() != Some(output.turn_id.as_str())
        || serde_json::to_vec(output)? != observed.output_payload()
    {
        return Err(E::Binding("opaque capture differs from actual durable record"));
    }
    let digest = native_capture_record_digest_v1(record)
        .map_err(|_| E::Binding("durable Native record encoding"))?;
    Ok((record, digest))
}
