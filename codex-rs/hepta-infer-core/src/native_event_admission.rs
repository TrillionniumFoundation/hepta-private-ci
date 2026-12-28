//! Bounded pure admission for existing native journal event arms.
use super::Error;
use super::NativeDispatchRejection;
use super::NativeDispatchRejectionStatus;
use super::NativeReservationState;
use super::NativeRunRecord;

#[cfg(not(feature = "hia-native"))]
use super::validate_digest;
#[cfg(not(feature = "hia-native"))]
use super::validate_identity;

#[cfg(not(feature = "hia-native"))]
pub(super) fn started(record: &NativeRunRecord, turn_id: &str) -> Result<(), Error> {
    if record.state != NativeReservationState::Dispatching || record.dispatch_rejection.is_some() {
        return Err(Error::InvalidTransition);
    }
    validate_identity(turn_id, "native turn")?;
    Ok(())
}

#[cfg(not(feature = "hia-native"))]
pub(super) fn reject_before_start(
    record: &NativeRunRecord,
    rejection: &NativeDispatchRejection,
) -> Result<(), Error> {
    if record.state != NativeReservationState::Dispatching
        || record.turn_id.is_some()
        || record.observation.is_some()
        || rejection.reason.is_empty()
        || rejection.reason.len() > 4096
    {
        return Err(Error::InvalidTransition);
    }
    validate_digest(&rejection.response_digest, "native dispatch rejection")?;
    if rejection.retry_safe_before_admission
        && !matches!(
            rejection.status,
            NativeDispatchRejectionStatus::Overloaded | NativeDispatchRejectionStatus::Unavailable
        )
    {
        return Err(Error::InvalidTransition);
    }
    Ok(())
}

#[cfg(not(feature = "hia-native"))]
pub(super) fn cancel(record: &NativeRunRecord) -> Result<(), Error> {
    if record.state == NativeReservationState::Released
        || record.state == NativeReservationState::Reserved
    {
        return Err(Error::InvalidTransition);
    }
    Ok(())
}

#[cfg(not(feature = "hia-native"))]
pub(super) fn stop(record: &NativeRunRecord, reason: &str) -> Result<(), Error> {
    if record.state != NativeReservationState::Reserved
        || record.turn_id.is_some()
        || reason.is_empty()
        || reason.len() > 4096
    {
        return Err(Error::InvalidTransition);
    }
    Ok(())
}

#[cfg(not(feature = "hia-native"))]
pub(super) fn abort_before_effect(record: &NativeRunRecord, reason: &str) -> Result<(), Error> {
    if record.state != NativeReservationState::Dispatching
        || record.turn_id.is_some()
        || record.observation.is_some()
        || record.dispatch_rejection.is_some()
        || record.cancel_requested
        || reason.is_empty()
        || reason.len() > 4096
    {
        return Err(Error::InvalidTransition);
    }
    Ok(())
}

#[cfg(any(feature = "hia-native", test))]
const SOURCE_BYTES: usize = 296;
#[cfg(any(feature = "hia-native", test))]
const REPLY_BYTES: usize = 328;

#[cfg(any(feature = "hia-native", test))]
#[derive(Clone, Copy)]
enum AdmissionEvent {
    Started,
    RejectBeforeStart,
    Cancel,
    Stop,
    AbortBeforeEffect,
}

#[cfg(feature = "hia-native")]
pub(super) fn started(record: &NativeRunRecord, turn_id: &str) -> Result<(), Error> {
    evaluate(record, AdmissionEvent::Started, None, turn_id, "")
}

#[cfg(feature = "hia-native")]
pub(super) fn reject_before_start(
    record: &NativeRunRecord,
    rejection: &NativeDispatchRejection,
) -> Result<(), Error> {
    evaluate(
        record,
        AdmissionEvent::RejectBeforeStart,
        Some(rejection),
        "",
        &rejection.reason,
    )
}

#[cfg(feature = "hia-native")]
pub(super) fn cancel(record: &NativeRunRecord) -> Result<(), Error> {
    evaluate(record, AdmissionEvent::Cancel, None, "", "")
}

#[cfg(feature = "hia-native")]
pub(super) fn stop(record: &NativeRunRecord, reason: &str) -> Result<(), Error> {
    evaluate(record, AdmissionEvent::Stop, None, "", reason)
}

#[cfg(feature = "hia-native")]
pub(super) fn abort_before_effect(record: &NativeRunRecord, reason: &str) -> Result<(), Error> {
    evaluate(record, AdmissionEvent::AbortBeforeEffect, None, "", reason)
}

#[cfg(feature = "hia-native")]
fn evaluate(
    record: &NativeRunRecord,
    event: AdmissionEvent,
    rejection: Option<&NativeDispatchRejection>,
    turn_id: &str,
    reason: &str,
) -> Result<(), Error> {
    let source = encode(record, event, rejection, turn_id, reason);
    let mut reply = [0xa5; REPLY_BYTES];
    let written = codex_utils_hia_native::native_event_admission(&source, &mut reply, &mut [])
        .unwrap_or_else(|error| panic!("HIA native event admission ABI failed: {error}"));
    #[cfg(test)]
    let written = tests::corrupt_reply(written, &mut reply);
    decode(&source, written, &reply)
}

#[cfg(any(feature = "hia-native", test))]
fn encode(
    record: &NativeRunRecord,
    event: AdmissionEvent,
    rejection: Option<&NativeDispatchRejection>,
    turn_id: &str,
    reason: &str,
) -> [u8; SOURCE_BYTES] {
    let event_tag = match event {
        AdmissionEvent::Started => 0,
        AdmissionEvent::RejectBeforeStart => 1,
        AdmissionEvent::Cancel => 2,
        AdmissionEvent::Stop => 3,
        AdmissionEvent::AbortBeforeEffect => 4,
    };
    let state = match record.state {
        NativeReservationState::Reserved => 0,
        NativeReservationState::Dispatching => 1,
        NativeReservationState::Running => 2,
        NativeReservationState::Cancelling => 3,
        NativeReservationState::Indeterminate => 4,
        NativeReservationState::Released => 5,
    };
    let retry_safe = rejection.is_some_and(|value| value.retry_safe_before_admission);
    let rejection_status = rejection.map_or(/* default */ 0, |value| match value.status {
        NativeDispatchRejectionStatus::Rejected => 0,
        NativeDispatchRejectionStatus::Overloaded => 1,
        NativeDispatchRejectionStatus::Unavailable => 2,
    });
    let digest = rejection.map_or("", |value| value.response_digest.as_str());
    let metadata: [u64; 12] = [
        1,
        0,
        event_tag,
        state,
        u64::from(record.dispatch_rejection.is_some()),
        u64::from(record.turn_id.is_some()),
        u64::from(record.observation.is_some()),
        u64::from(record.cancel_requested),
        u64::from(retry_safe),
        rejection_status,
        reason.len() as u64,
        turn_id.len() as u64,
    ];
    let mut source = [0; SOURCE_BYTES];
    for (slot, word) in source[..96]
        .chunks_exact_mut(/* word_bytes */ 8)
        .zip(metadata)
    {
        slot.copy_from_slice(&word.to_le_bytes());
    }
    let copied_turn = turn_id.len().min(/* capacity */ 128);
    source[96..96 + copied_turn].copy_from_slice(&turn_id.as_bytes()[..copied_turn]);
    source[224..232].copy_from_slice(&(digest.len() as u64).to_le_bytes());
    let copied_digest = digest.len().min(/* capacity */ 64);
    source[232..232 + copied_digest].copy_from_slice(&digest.as_bytes()[..copied_digest]);
    source
}

#[cfg(any(feature = "hia-native", test))]
fn decode(
    source: &[u8; SOURCE_BYTES],
    written: u32,
    reply: &[u8; REPLY_BYTES],
) -> Result<(), Error> {
    assert!(
        written == REPLY_BYTES as u32
            && reply[..8] == 1_u64.to_le_bytes()
            && reply[16..312] == source[..]
            && reply[312..] == [0; 16],
        "HIA native event admission reply framing differs"
    );
    let mut bytes = [0; 8];
    bytes.copy_from_slice(&reply[8..16]);
    match u64::from_le_bytes(bytes) {
        0 => Ok(()),
        1 => Err(Error::InvalidTransition),
        2 => Err(Error::InvalidIdentity("native turn")),
        3 => Err(Error::InvalidDigest("native dispatch rejection")),
        status => panic!("HIA native event admission returned an unknown status: {status}"),
    }
}

#[cfg(test)]
#[path = "native_event_admission_tests.rs"]
mod tests;
