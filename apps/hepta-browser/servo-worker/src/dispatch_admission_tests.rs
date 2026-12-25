use std::io;
use std::io::Write;

use serde_json::Value;
use serde_json::json;

use super::write_dispatch_boundary;
use crate::Frame;
use crate::MAX_SAFE_INTEGER;
use crate::PROTOCOL_VERSION;
use crate::SCHEMA;
use crate::canonical_json;
use crate::sha256_hex;
use crate::write_response;

fn request() -> Frame {
    let payload = json!({
        "operationId": "operation.admission",
        "pageGeneration": 7,
        "documentDigest": "1".repeat(64),
        "typedAction": {"kind": "click", "selector": "#submit"},
    });
    Frame {
        schema: SCHEMA.to_string(),
        protocol_version: PROTOCOL_VERSION,
        session_id: "session.admission".to_string(),
        generation: 3,
        sequence: 11,
        kind: "dispatch".to_string(),
        request_id: "request.admission".to_string(),
        payload_digest: sha256_hex(canonical_json(&payload).as_bytes()),
        payload,
    }
}

fn take_frame(bytes: &[u8]) -> (Value, &[u8]) {
    let length = u32::from_be_bytes(bytes[..4].try_into().expect("frame prefix")) as usize;
    let body = &bytes[4..4 + length];
    let frame: Value = serde_json::from_slice(body).expect("framed JSON");
    assert_eq!(canonical_json(&frame).as_bytes(), body);
    assert_eq!(
        frame["payloadDigest"],
        sha256_hex(canonical_json(&frame["payload"]).as_bytes()),
    );
    (frame, &bytes[4 + length..])
}

#[test]
fn admission_binds_the_original_request_without_a_terminal_receipt() {
    let request = request();
    let mut output = Vec::new();
    let mut sequence = 13;
    write_dispatch_boundary(&mut output, &request, &mut sequence).expect("admission");
    let (frame, rest) = take_frame(&output);
    assert!(rest.is_empty());
    assert_eq!(sequence, 14);
    assert_eq!(frame["kind"], "dispatch_boundary");
    assert_eq!(
        request.payload_digest,
        "59eb257aa7a19a90baede0255686c7f258f0fb2d8cb5bc943225210f3373c411"
    );
    assert_eq!(
        frame["payloadDigest"],
        "090455e9d55dd6a94275f4f6ada5becefe812d74bc26655e27fc625f04bc4c5d"
    );
    assert_eq!(frame["sessionId"], request.session_id);
    assert_eq!(frame["generation"], request.generation);
    assert_eq!(frame["requestId"], request.request_id);
    assert_eq!(frame["sequence"], 13);
    assert_eq!(
        frame["payload"],
        json!({
            "localDispatchCrossed": true,
            "requestKind": "dispatch",
            "requestPayloadDigest": request.payload_digest,
            "requestSequence": 11,
        }),
    );
    assert!(frame["payload"].get("terminalObserved").is_none());
}

#[test]
fn admission_and_original_response_share_one_monotonic_output_sequence() {
    let request = request();
    let mut output = Vec::new();
    let mut sequence = 2;
    write_dispatch_boundary(&mut output, &request, &mut sequence).expect("admission");
    let payload = json!({"ok": true, "observation": {"terminalObserved": false}});
    write_response(&mut output, &request, sequence, payload.clone()).expect("response");
    let (boundary, rest) = take_frame(&output);
    let (response, rest) = take_frame(rest);
    assert!(rest.is_empty());
    assert_eq!(boundary["sequence"], 2);
    assert_eq!(response["sequence"], 3);
    assert_eq!(response["kind"], "response");
    assert_eq!(response["requestId"], boundary["requestId"]);
    assert_eq!(response["payload"], payload);
}

struct FailingWriter {
    bytes: Vec<u8>,
    limit: usize,
    fail_flush: bool,
}

impl Write for FailingWriter {
    fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
        let remaining = self.limit.saturating_sub(self.bytes.len());
        if remaining == 0 {
            return Err(io::Error::other("controlled private channel write failure"));
        }
        let length = bytes.len().min(remaining);
        self.bytes.extend_from_slice(&bytes[..length]);
        Ok(length)
    }

    fn flush(&mut self) -> io::Result<()> {
        if self.fail_flush {
            Err(io::Error::other("controlled private channel flush failure"))
        } else {
            Ok(())
        }
    }
}

#[test]
fn prefix_body_and_flush_failures_never_confirm_admission() {
    for (limit, fail_flush) in [(0, false), (2, false), (9, false), (usize::MAX, true)] {
        let mut output = FailingWriter {
            bytes: Vec::new(),
            limit,
            fail_flush,
        };
        let mut sequence = 5;
        let result = write_dispatch_boundary(&mut output, &request(), &mut sequence);
        assert!(result.is_err());
        assert_eq!(sequence, 5);
    }
}

#[test]
fn invalid_kind_or_exhausted_sequence_emit_no_admission_bytes() {
    let mut wrong_kind = request();
    wrong_kind.kind = "reconcile".to_string();
    let mut output = Vec::new();
    let mut sequence = 1;
    assert!(write_dispatch_boundary(&mut output, &wrong_kind, &mut sequence).is_err());
    assert!(output.is_empty());
    assert_eq!(sequence, 1);
    for invalid in [0, MAX_SAFE_INTEGER, u64::MAX] {
        let mut sequence = invalid;
        assert!(write_dispatch_boundary(&mut output, &request(), &mut sequence).is_err());
        assert!(output.is_empty());
        assert_eq!(sequence, invalid);
    }
}
