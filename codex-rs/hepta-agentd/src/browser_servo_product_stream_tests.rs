use super::CallFailure;
use super::MAX_CALL_BYTES;
use super::read_bounded_line;
use super::run;
use pretty_assertions::assert_eq;
use serde_json::Value;
use serde_json::json;
use std::io;
use std::io::BufReader;
use std::io::Cursor;
use std::io::Write;

fn call_line(request_id: Option<&str>) -> Vec<u8> {
    let mut value = json!({"method": "observe_page", "input": {"profileId": "p"}});
    if let Some(request_id) = request_id {
        value["request_id"] = json!(request_id);
    }
    let mut bytes = serde_json::to_vec(&value).expect("call JSON");
    bytes.push(b'\n');
    bytes
}
fn responses(output: &[u8]) -> Vec<Value> {
    String::from_utf8(output.to_vec())
        .expect("response UTF-8")
        .lines()
        .map(|line| serde_json::from_str(line).expect("response JSON"))
        .collect()
}

#[test]
fn two_calls_keep_the_same_handler_and_preserve_request_identity() {
    let mut input = call_line(Some("caller.first"));
    input.extend(call_line(/*request_id*/ None));
    let mut output = Vec::new();
    let mut calls = 0;
    run(
        &mut BufReader::with_capacity(/*capacity*/ 3, Cursor::new(input)),
        &mut output,
        |call| {
            let request = super::super::request_for(call).expect("original read validation");
            assert_eq!(
                request.method,
                super::super::BrowserServoMethod::ObservePage
            );
            calls += 1;
            Ok(json!({"sameOwnerCall": calls}))
        },
    )
    .expect("stream");
    assert_eq!(calls, 2);
    let rows = responses(&output);
    assert_eq!(rows[0]["requestId"], "caller.first");
    assert_eq!(rows[1]["requestId"], "browser.host.2");
    assert_eq!(rows[0]["result"]["sameOwnerCall"], 1);
    assert_eq!(rows[1]["result"]["sameOwnerCall"], 2);
}
#[test]
fn malformed_unknown_and_duplicate_fields_never_reach_the_port() {
    let mut input = b"{broken}\n{\"method\":\"observe_page\",\"input\":{},\"unknown\":true}\n{\"method\":\"observe_page\",\"method\":\"close_profile\",\"input\":{}}\n".to_vec();
    input.extend(call_line(/*request_id*/ None));
    let mut output = Vec::new();
    let mut calls = 0;
    run(&mut Cursor::new(input), &mut output, |_| {
        calls += 1;
        Ok(json!({"read": true}))
    })
    .expect("local rejection");
    assert_eq!(calls, 1);
    let rows = responses(&output);
    assert_eq!(rows.len(), 4);
    for row in &rows[..3] {
        assert_eq!(row["ok"], false);
        assert_eq!(row["requestId"], Value::Null);
        assert_eq!(row["channelRetired"], false);
    }
    assert_eq!(rows[3]["requestId"], "browser.host.1");
    assert_eq!(rows[3]["ok"], true);
}
#[test]
fn missing_effect_authority_is_rejected_before_the_port() {
    let mut input = b"{\"method\":\"navigate_or_act\",\"input\":{}}\n".to_vec();
    input.extend(call_line(/*request_id*/ None));
    let mut output = Vec::new();
    let mut port_calls = 0;
    run(&mut Cursor::new(input), &mut output, |call| {
        super::super::request_for(call).map_err(CallFailure::before_dispatch)?;
        port_calls += 1;
        Ok(json!({"read": true}))
    })
    .expect("invalid effect is local");
    assert_eq!(port_calls, 1);
    let rows = responses(&output);
    assert_eq!(rows[0]["ok"], false);
    assert!(
        rows[0]["error"]
            .as_str()
            .expect("error")
            .contains("signed final-use grant")
    );
    assert_eq!(rows[0]["channelRetired"], false);
    assert_eq!(rows[1]["ok"], true);
}
#[test]
fn a_port_error_ends_the_channel_without_processing_the_next_call() {
    let mut input = call_line(Some("first"));
    input.extend(call_line(Some("must.not.run")));
    let mut output = Vec::new();
    let mut port_calls = 0;
    let result = run(&mut Cursor::new(input), &mut output, |_| {
        port_calls += 1;
        Err(CallFailure::after_dispatch("original channel failure"))
    });
    assert!(result.is_err());
    assert_eq!(port_calls, 1);
    let rows = responses(&output);
    assert_eq!(rows.len(), 1);
    assert_eq!(rows[0]["requestId"], "first");
    assert_eq!(rows[0]["ok"], false);
    assert_eq!(rows[0]["channelRetired"], true);
    assert_eq!(rows[0]["error"], "original channel failure");
    assert_eq!(rows[0].get("terminalObserved"), None);
}
#[test]
fn a_pre_dispatch_refresh_error_keeps_the_same_handler() {
    let mut input = call_line(/*request_id*/ None);
    input.extend(call_line(/*request_id*/ None));
    let mut output = Vec::new();
    let mut calls = 0;
    run(&mut Cursor::new(input), &mut output, |_| {
        calls += 1;
        if calls == 1 {
            Err(CallFailure::before_dispatch("trusted feed unavailable"))
        } else {
            Ok(json!({"read": true}))
        }
    })
    .expect("pre-dispatch rejection");
    assert_eq!(calls, 2);
    let rows = responses(&output);
    assert_eq!(rows[0]["channelRetired"], false);
    assert_eq!(rows[1]["ok"], true);
}
#[test]
fn the_exact_byte_limit_accepts_split_reads() {
    let mut bytes = vec![b'x'; MAX_CALL_BYTES as usize];
    bytes.push(b'\n');
    let mut input = BufReader::with_capacity(/*capacity*/ 7, Cursor::new(bytes));
    let line = read_bounded_line(&mut input)
        .expect("bounded line")
        .expect("one line");
    assert_eq!(line.len(), MAX_CALL_BYTES as usize);
    assert!(line.iter().all(|byte| *byte == b'x'));
    assert!(read_bounded_line(&mut input).expect("EOF").is_none());
}
#[test]
fn oversized_empty_and_partial_frames_fail_before_any_call() {
    let mut too_large = vec![b'x'; MAX_CALL_BYTES as usize + 1];
    too_large.push(b'\n');
    for bytes in [
        too_large,
        b"\n".to_vec(),
        b"{\"method\":\"observe_page\",\"input\":{}}".to_vec(),
    ] {
        let mut output = Vec::new();
        let mut calls = 0;
        let result = run(
            &mut BufReader::with_capacity(/*capacity*/ 13, Cursor::new(bytes)),
            &mut output,
            |_| {
                calls += 1;
                Ok(json!({}))
            },
        );
        assert!(result.is_err());
        assert_eq!(calls, 0);
        assert!(output.is_empty());
    }
}
#[test]
fn a_partial_tail_does_not_replay_the_completed_call() {
    let mut input = call_line(/*request_id*/ None);
    input.extend(b"{\"method\":\"observe_page\",\"input\":{}}");
    let mut output = Vec::new();
    let mut calls = 0;
    let result = run(&mut Cursor::new(input), &mut output, |_| {
        calls += 1;
        Ok(json!({"read": true}))
    });
    assert!(result.is_err());
    assert_eq!(calls, 1);
    assert_eq!(responses(&output).len(), 1);
}
struct BrokenOutput;
impl Write for BrokenOutput {
    fn write(&mut self, _: &[u8]) -> io::Result<usize> {
        Err(io::Error::new(io::ErrorKind::BrokenPipe, "closed caller"))
    }
    fn flush(&mut self) -> io::Result<()> {
        Ok(())
    }
}
#[test]
fn caller_output_failure_prevents_another_dispatch() {
    let mut input = call_line(/*request_id*/ None);
    input.extend(call_line(/*request_id*/ None));
    let mut calls = 0;
    let result = run(&mut Cursor::new(input), &mut BrokenOutput, |_| {
        calls += 1;
        Ok(json!({"read": true}))
    });
    assert!(result.is_err());
    assert_eq!(calls, 1);
}
#[test]
fn invalid_client_identifiers_and_duplicate_optional_fields_are_rejected() {
    let mut input = call_line(Some("contains space"));
    input.extend(b"{\"request_id\":null,\"request_id\":\"duplicate\",\"method\":\"observe_page\",\"input\":{}}\n");
    input.extend(b"{\"request_id\":42,\"method\":\"observe_page\",\"input\":{}}\n");
    input.extend(call_line(/*request_id*/ None));
    let mut output = Vec::new();
    let mut calls = 0;
    run(&mut Cursor::new(input), &mut output, |_| {
        calls += 1;
        Ok(json!({}))
    })
    .expect("invalid local identifiers");
    assert_eq!(calls, 1);
    let rows = responses(&output);
    assert_eq!(rows.len(), 4);
    assert!(rows[..3].iter().all(|row| row["ok"] == false));
    assert_eq!(rows[3]["requestId"], "browser.host.1");
}
#[test]
fn legacy_single_call_shape_and_optional_feed_config_remain_accepted() {
    let call: super::super::HostCall =
        serde_json::from_slice(b"{\"method\":\"observe_page\",\"input\":{}}")
            .expect("legacy one-shot call");
    assert!(super::super::request_for(call).is_ok());
    let config: super::super::HostConfig = serde_json::from_value(json!({
        "signer_id": "host",
        "verifying_key": [0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0],
        "authority_state_dir": "/test/authority", "authority_epoch": 1, "revocation_revision": 1,
        "revoked_grant_ids": [], "node_path": "/test/node", "service_path": "/test/service",
        "service_sha256": "11", "worker_path": "/test/worker", "worker_sha256": "22",
        "profile_root": "/test/profiles", "journal_path": "/test/journal",
        "bwrap_path": "/test/bwrap", "driver_timeout_ms": 1000
    }))
    .expect("legacy config parses; artifact validation remains separate");
    assert!(config.revocation_feed_path.is_none());
}
