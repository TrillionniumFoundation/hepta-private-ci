//! Capture attempts share the existing native control file and exclusive lock.
//! These records contain untrusted Observer bytes, never an authenticated
//! Outcome or a permission. A cold caller may query the exact attempt and
//! historical ledger receipt; this journal never dispatches or appends learning.

use std::collections::BTreeMap;

use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;

use super::DurableInferenceControl;
use super::Error;
use super::native::NativeOwnerAuthority;
use super::native::NativeReservationState;
use super::native::NativeRunRecord;
use super::validate_digest;
use super::validate_identity;

pub(super) const JOURNAL_PREFIX: &str = "native-capture-v1|";
pub const MAX_CAPTURE_REQUEST_BYTES_V1: usize = 64 * 1024;
pub const MAX_CAPTURE_RESPONSE_BYTES_V1: usize = 256 * 1024;
const RESPONSE_RESERVE_BYTES: u64 = (MAX_CAPTURE_RESPONSE_BYTES_V1 * 6 + 4096) as u64;

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NativeCaptureRequestV1 {
    pub attempt_id: String,
    pub native_request_id: String,
    pub native_record_digest: String,
    pub ledger_binding_digest: String,
    pub observer_endpoint_digest: String,
    pub expected_predecessor: String,
    pub request_digest: String,
    /// Exact bounded JSON submitted to the configured Observer.
    pub request_json: String,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NativeCaptureResponseV1 {
    pub response_digest: String,
    /// An untrusted response claim. The existing learning owner authenticates it.
    pub response_json: String,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NativeCaptureRecordV1 {
    pub request: NativeCaptureRequestV1,
    pub response: Option<NativeCaptureResponseV1>,
    #[serde(default)]
    pub commit_intent: Option<NativeCaptureCommitIntentV1>,
}

/// One explicitly refreshed append intent, persisted before the first Commit.
/// The original Observer request and response remain byte-for-byte unchanged.
/// This is an untrusted local claim, not a permission or proof of ledger append.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NativeCaptureCommitIntentV1 {
    pub attempt_id: String,
    pub request_digest: String,
    pub response_digest: String,
    pub expected_predecessor: String,
}

/// This digest binds the exact local physical journal snapshot, including its
/// revision, dispatch, terminal correlation, output and authority observation.
pub fn native_capture_record_digest_v1(record: &NativeRunRecord) -> Result<Digest32, Error> {
    let bytes = serde_json::to_vec(record)
        .map_err(|_| Error::CorruptJournal("native capture snapshot encode"))?;
    Ok(Digest32::of_parts(&[
        b"hepta.native-capture.physical-record.v1\0",
        &bytes,
    ]))
}

pub fn native_capture_request_v1(
    native: &NativeRunRecord,
    ledger_binding_digest: Digest32,
    observer_endpoint_digest: Digest32,
    expected_predecessor: Digest32,
    request_json: String,
) -> Result<NativeCaptureRequestV1, Error> {
    validate_native(native)?;
    let mut request = NativeCaptureRequestV1 {
        attempt_id: String::new(),
        native_request_id: native.request.request_id.clone(),
        native_record_digest: native_capture_record_digest_v1(native)?.to_string(),
        ledger_binding_digest: ledger_binding_digest.to_string(),
        observer_endpoint_digest: observer_endpoint_digest.to_string(),
        expected_predecessor: expected_predecessor.to_string(),
        request_digest: Digest32::of_bytes(request_json.as_bytes()).to_string(),
        request_json,
    };
    request.attempt_id = attempt_digest(&request)?.to_string();
    validate_request(&request, native)?;
    Ok(request)
}

#[derive(Clone, Debug, Default)]
pub(super) struct NativeCaptureJournal {
    pub(super) records: BTreeMap<String, NativeCaptureRecordV1>,
}

#[derive(Clone, Deserialize, Serialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
enum Event {
    Begin {
        request: NativeCaptureRequestV1,
    },
    Response {
        native_request_id: String,
        attempt_id: String,
        request_digest: String,
        response: NativeCaptureResponseV1,
    },
    CommitIntent {
        native_request_id: String,
        intent: NativeCaptureCommitIntentV1,
    },
}

impl DurableInferenceControl {
    /// Commit and sync before the first remote Observer submission. There is
    /// at most one attempt per physical request; retries cannot create another
    /// attestation under a new predecessor, endpoint, or source binding.
    pub fn begin_native_capture(
        &mut self,
        request: NativeCaptureRequestV1,
    ) -> Result<NativeCaptureRecordV1, Error> {
        self.require_capture_writer()?;
        let native = self
            .native
            .records
            .get(&request.native_request_id)
            .ok_or(Error::RequestNotFound)?;
        validate_request(&request, native)?;
        if let Some(current) = self.capture.records.get(&request.native_request_id) {
            return if current.request == request {
                Ok(current.clone())
            } else {
                Err(Error::Conflict)
            };
        }
        if self.capture.records.len() >= self.capacity {
            return Err(Error::CapacityExceeded);
        }
        let id = request.native_request_id.clone();
        let event = Event::Begin { request };
        let encoded = encode(&event)?;
        // Keep the original native dispatch/output headroom, and leave space
        // for the bounded response before asking the external Observer.
        let reserved = self
            .journal_bytes
            .checked_add(encoded.len() as u64)
            .and_then(|bytes| bytes.checked_add(self.capture.pending_response_bytes()))
            .and_then(|bytes| bytes.checked_add(RESPONSE_RESERVE_BYTES))
            .and_then(|bytes| bytes.checked_add(2 * super::MAX_JOURNAL_LINE_BYTES as u64))
            .ok_or(Error::ArithmeticOverflow)?;
        if reserved > super::MAX_JOURNAL_BYTES {
            return Err(Error::CapacityExceeded);
        }
        self.commit_capture(&id, event, encoded)
    }

    /// Persist the complete response before enqueuing a learning append.
    /// Exact replay returns the existing record without another file write.
    pub fn record_native_capture_response(
        &mut self,
        native_request_id: &str,
        attempt_id: &str,
        request_digest: &str,
        response_json: String,
    ) -> Result<NativeCaptureRecordV1, Error> {
        self.require_capture_writer()?;
        validate_json(&response_json, MAX_CAPTURE_RESPONSE_BYTES_V1)?;
        let current = self
            .native_capture_record(native_request_id)?
            .ok_or(Error::RequestNotFound)?;
        if current.request.attempt_id != attempt_id
            || current.request.request_digest != request_digest
        {
            return Err(Error::Conflict);
        }
        let response = NativeCaptureResponseV1 {
            response_digest: Digest32::of_bytes(response_json.as_bytes()).to_string(),
            response_json,
        };
        if let Some(existing) = &current.response {
            return if *existing == response {
                Ok(current.clone())
            } else {
                Err(Error::Conflict)
            };
        }
        let event = Event::Response {
            native_request_id: native_request_id.to_string(),
            attempt_id: attempt_id.to_string(),
            request_digest: request_digest.to_string(),
            response,
        };
        let encoded = encode(&event)?;
        self.commit_capture(native_request_id, event, encoded)
    }

    /// Sync one intent for the existing exact signed response. Exact replay is
    /// read-only; a second predecessor is a conflict, even if the first CAS failed.
    pub fn record_native_capture_commit_intent(
        &mut self,
        native_request_id: &str,
        intent: NativeCaptureCommitIntentV1,
    ) -> Result<NativeCaptureRecordV1, Error> {
        self.require_capture_writer()?;
        let current = self
            .native_capture_record(native_request_id)?
            .ok_or(Error::RequestNotFound)?;
        validate_commit_intent(current, &intent)?;
        if let Some(existing) = &current.commit_intent {
            return if *existing == intent {
                Ok(current.clone())
            } else {
                Err(Error::Conflict)
            };
        }
        let event = Event::CommitIntent {
            native_request_id: native_request_id.to_string(),
            intent,
        };
        let encoded = encode(&event)?;
        self.commit_capture(native_request_id, event, encoded)
    }

    /// Read only. Poisoned writers remain unavailable until explicit reopen.
    /// A record or response proves no remote submission, ledger ACK, or use.
    pub fn native_capture_record(
        &self,
        native_request_id: &str,
    ) -> Result<Option<&NativeCaptureRecordV1>, Error> {
        if self.poisoned {
            return Err(Error::WriterUnavailable);
        }
        let Some(record) = self.capture.records.get(native_request_id) else {
            return Ok(None);
        };
        let native = self
            .native
            .records
            .get(native_request_id)
            .ok_or(Error::RequestNotFound)?;
        validate_request(&record.request, native)?;
        Ok(Some(record))
    }

    fn require_capture_writer(&self) -> Result<(), Error> {
        if self.poisoned {
            return Err(Error::WriterUnavailable);
        }
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            if self.file.metadata()?.permissions().mode() & 0o077 != 0 {
                return Err(Error::InvalidIdentity(
                    "native capture journal must be owner-only",
                ));
            }
        }
        Ok(())
    }

    fn commit_capture(
        &mut self,
        id: &str,
        event: Event,
        encoded: String,
    ) -> Result<NativeCaptureRecordV1, Error> {
        let mut next = self.capture.clone();
        next.apply(event, &self.native.records)?;
        // The existing append implementation owns write/flush/sync and poisons
        // this same control owner after any uncertain persistence failure.
        self.append_with_capture_budget(&encoded, next.pending_response_bytes())?;
        self.capture = next;
        self.capture
            .records
            .get(id)
            .cloned()
            .ok_or(Error::RequestNotFound)
    }
}

impl NativeCaptureJournal {
    pub(super) fn pending_response_bytes(&self) -> u64 {
        let pending = self
            .records
            .values()
            .filter(|record| record.response.is_none())
            .count();
        pending as u64 * RESPONSE_RESERVE_BYTES
    }

    pub(super) fn replay(
        &mut self,
        json: &str,
        native: &BTreeMap<String, NativeRunRecord>,
    ) -> Result<(), Error> {
        let event = serde_json::from_str(json)
            .map_err(|_| Error::CorruptJournal("native capture decode"))?;
        self.apply(event, native)
    }

    fn apply(
        &mut self,
        event: Event,
        native: &BTreeMap<String, NativeRunRecord>,
    ) -> Result<(), Error> {
        match event {
            Event::Begin { request } => {
                let physical = native
                    .get(&request.native_request_id)
                    .ok_or(Error::RequestNotFound)?;
                validate_request(&request, physical)?;
                if self.records.contains_key(&request.native_request_id) {
                    return Err(Error::Conflict);
                }
                self.records.insert(
                    request.native_request_id.clone(),
                    NativeCaptureRecordV1 {
                        request,
                        response: None,
                        commit_intent: None,
                    },
                );
            }
            Event::Response {
                native_request_id,
                attempt_id,
                request_digest,
                response,
            } => {
                let record = self
                    .records
                    .get_mut(&native_request_id)
                    .ok_or(Error::RequestNotFound)?;
                let physical = native
                    .get(&native_request_id)
                    .ok_or(Error::RequestNotFound)?;
                validate_request(&record.request, physical)?;
                validate_json(&response.response_json, MAX_CAPTURE_RESPONSE_BYTES_V1)?;
                validate_digest(&response.response_digest, "capture response")?;
                if record.request.attempt_id != attempt_id
                    || record.request.request_digest != request_digest
                    || response.response_digest
                        != Digest32::of_bytes(response.response_json.as_bytes()).to_string()
                    || record.response.is_some()
                {
                    return Err(Error::Conflict);
                }
                record.response = Some(response);
            }
            Event::CommitIntent {
                native_request_id,
                intent,
            } => {
                let record = self
                    .records
                    .get_mut(&native_request_id)
                    .ok_or(Error::RequestNotFound)?;
                let physical = native
                    .get(&native_request_id)
                    .ok_or(Error::RequestNotFound)?;
                validate_request(&record.request, physical)?;
                validate_commit_intent(record, &intent)?;
                if record.commit_intent.is_some() {
                    return Err(Error::Conflict);
                }
                record.commit_intent = Some(intent);
            }
        }
        Ok(())
    }
}

fn validate_commit_intent(
    record: &NativeCaptureRecordV1,
    intent: &NativeCaptureCommitIntentV1,
) -> Result<(), Error> {
    let response = record.response.as_ref().ok_or(Error::Conflict)?;
    validate_digest(&intent.expected_predecessor, "capture commit predecessor")?;
    if intent.attempt_id != record.request.attempt_id
        || intent.request_digest != record.request.request_digest
        || intent.response_digest != response.response_digest
    {
        return Err(Error::Conflict);
    }
    Ok(())
}

fn validate_native(native: &NativeRunRecord) -> Result<(), Error> {
    if native.state != NativeReservationState::Released
        || !native.observation.as_ref().is_some_and(|output| {
            output.terminal_observed
                && output.owner_authority == NativeOwnerAuthority::ObservedReady
                && output.codex_terminal_correlation_digest.is_some()
        })
        || native
            .dispatch
            .as_ref()
            .is_none_or(|dispatch| dispatch.codex_request_digest.is_none())
    {
        return Err(Error::TerminalObservationMissing);
    }
    Ok(())
}

fn validate_request(
    request: &NativeCaptureRequestV1,
    native: &NativeRunRecord,
) -> Result<(), Error> {
    validate_native(native)?;
    validate_identity(&request.native_request_id, "native capture request")?;
    for (value, field) in [
        (&request.attempt_id, "capture attempt"),
        (&request.native_record_digest, "capture physical record"),
        (&request.ledger_binding_digest, "capture ledger binding"),
        (
            &request.observer_endpoint_digest,
            "capture observer endpoint",
        ),
        (&request.expected_predecessor, "capture predecessor"),
        (&request.request_digest, "capture request body"),
    ] {
        validate_digest(value, field)?;
    }
    validate_json(&request.request_json, MAX_CAPTURE_REQUEST_BYTES_V1)?;
    if request.native_request_id != native.request.request_id
        || request.native_record_digest != native_capture_record_digest_v1(native)?.to_string()
        || request.request_digest != Digest32::of_bytes(request.request_json.as_bytes()).to_string()
        || request.attempt_id != attempt_digest(request)?.to_string()
    {
        return Err(Error::Conflict);
    }
    Ok(())
}

fn attempt_digest(request: &NativeCaptureRequestV1) -> Result<Digest32, Error> {
    let bytes = serde_json::to_vec(&(
        &request.native_request_id,
        &request.native_record_digest,
        &request.ledger_binding_digest,
        &request.observer_endpoint_digest,
        &request.expected_predecessor,
        &request.request_digest,
        &request.request_json,
    ))
    .map_err(|_| Error::CorruptJournal("capture identity encode"))?;
    Ok(Digest32::of_parts(&[
        b"hepta.native-capture.attempt.v1\0",
        &bytes,
    ]))
}

fn validate_json(value: &str, maximum: usize) -> Result<(), Error> {
    if value.is_empty() || value.len() > maximum {
        return Err(Error::CapacityExceeded);
    }
    let parsed: serde_json::Value =
        serde_json::from_str(value).map_err(|_| Error::CorruptJournal("capture JSON"))?;
    if !parsed.is_object() {
        return Err(Error::CorruptJournal("capture JSON object"));
    }
    Ok(())
}

fn encode(event: &Event) -> Result<String, Error> {
    let json =
        serde_json::to_string(event).map_err(|_| Error::CorruptJournal("native capture encode"))?;
    Ok(format!("{JOURNAL_PREFIX}{json}\n"))
}

#[cfg(test)]
#[path = "native_capture_journal_tests.rs"]
mod tests;
