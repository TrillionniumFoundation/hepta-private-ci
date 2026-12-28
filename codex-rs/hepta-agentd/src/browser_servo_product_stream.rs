//! Bounded inherited-channel calls for one retained Browser port.
//!
//! This adapter owns no transport and cannot spawn or replace a child. Once a
//! call reaches the port, any error ends the stream. The outer binary retains
//! the existing process-shutdown wait; channel retirement is not evidence that
//! an unknown browser effect has become terminal.

use std::io;
use std::io::BufRead;
use std::io::Write;

use serde::Deserialize;
use serde_json::Value;
use serde_json::json;

use super::HostCall;
use super::MAX_CALL_BYTES;

pub(super) struct CallFailure {
    message: String,
    retire_channel: bool,
}

impl CallFailure {
    pub(super) fn before_dispatch(error: impl std::fmt::Display) -> Self {
        Self {
            message: bounded(error.to_string()),
            retire_channel: false,
        }
    }

    pub(super) fn after_dispatch(error: impl std::fmt::Display) -> Self {
        Self {
            message: bounded(error.to_string()),
            retire_channel: true,
        }
    }
}

pub(super) fn run(
    input: &mut impl BufRead,
    output: &mut impl Write,
    mut invoke: impl FnMut(HostCall) -> Result<Value, CallFailure>,
) -> io::Result<()> {
    let mut next_request_id = 1_u64;
    while let Some(bytes) = read_bounded_line(input)? {
        let decoded = decode_call(&bytes, next_request_id);
        let (request_id, call) = match decoded {
            Ok(decoded) => decoded,
            Err(error) => {
                respond(
                    output,
                    json!({
                        "requestId": Value::Null,
                        "ok": false,
                        "error": bounded(error),
                        "channelRetired": false,
                    }),
                )?;
                continue;
            }
        };
        next_request_id = next_request_id
            .checked_add(/*rhs*/ 1)
            .ok_or_else(|| invalid("Browser host request id exhausted"))?;
        match invoke(call) {
            Ok(result) => respond(
                output,
                json!({
                    "requestId": request_id,
                    "ok": true,
                    "result": result,
                }),
            )?,
            Err(failure) => {
                respond(
                    output,
                    json!({
                        "requestId": request_id,
                        "ok": false,
                        "error": failure.message,
                        "channelRetired": failure.retire_channel,
                    }),
                )?;
                if failure.retire_channel {
                    return Err(io::Error::other(
                        "Browser port failed; original channel retired",
                    ));
                }
            }
        }
    }
    output.flush()
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct StreamCall {
    request_id: Option<String>,
    method: super::HostMethod,
    input: Value,
    signed_grant: Option<super::SignedFinalUseGrant>,
    binding: Option<super::FinalUseBinding>,
}

fn decode_call(bytes: &[u8], next_request_id: u64) -> Result<(String, HostCall), String> {
    let value: StreamCall = serde_json::from_slice(bytes).map_err(|error| error.to_string())?;
    let request_id = match value.request_id {
        None => format!("browser.host.{next_request_id}"),
        Some(value) => {
            if value.is_empty()
                || value.len() > 128
                || !value
                    .bytes()
                    .all(|byte| byte.is_ascii_alphanumeric() || b"._:-".contains(&byte))
            {
                return Err("Browser request_id must be a bounded stable identifier".into());
            }
            value
        }
    };
    let call = HostCall {
        method: value.method,
        input: value.input,
        signed_grant: value.signed_grant,
        binding: value.binding,
    };
    Ok((request_id, call))
}

fn read_bounded_line(input: &mut impl BufRead) -> io::Result<Option<Vec<u8>>> {
    let mut bytes = Vec::new();
    let maximum = MAX_CALL_BYTES as usize;
    loop {
        let available = input.fill_buf()?;
        if available.is_empty() {
            return if bytes.is_empty() {
                Ok(None)
            } else {
                Err(invalid("Browser call channel ended with a partial frame"))
            };
        }
        if let Some(position) = available.iter().position(|byte| *byte == b'\n') {
            if bytes.len() + position > maximum {
                return Err(invalid("Browser call exceeds the bounded line protocol"));
            }
            bytes.extend_from_slice(&available[..position]);
            input.consume(position + 1);
            if bytes.is_empty() {
                return Err(invalid("Browser call line is empty"));
            }
            return Ok(Some(bytes));
        }
        if bytes.len() + available.len() > maximum {
            return Err(invalid("Browser call exceeds the bounded line protocol"));
        }
        let consumed = available.len();
        bytes.extend_from_slice(available);
        input.consume(consumed);
    }
}

fn respond(output: &mut impl Write, value: Value) -> io::Result<()> {
    serde_json::to_writer(&mut *output, &value).map_err(io::Error::other)?;
    output.write_all(b"\n")?;
    output.flush()
}

fn invalid(message: &'static str) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, message)
}

fn bounded(value: impl AsRef<str>) -> String {
    value.as_ref().chars().take(/*n*/ 512).collect()
}

#[cfg(test)]
#[path = "browser_servo_product_stream_tests.rs"]
mod tests;
