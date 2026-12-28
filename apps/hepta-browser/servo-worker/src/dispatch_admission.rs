use std::io::Write;

use serde_json::json;

use crate::Frame;
use crate::MAX_SAFE_INTEGER;
use crate::write_worker_frame;

/// Acknowledges a retained worker operation over the original private channel.
/// This is process-local admission, not a terminal or persisted-effect receipt.
pub(super) fn write_dispatch_boundary(
    output: &mut impl Write,
    request: &Frame,
    response_sequence: &mut u64,
) -> Result<(), String> {
    if request.kind != "dispatch" {
        return Err("dispatch admission requires a dispatch request".to_string());
    }
    let sequence = *response_sequence;
    let following = sequence
        .checked_add(1)
        .filter(|following| sequence > 0 && *following <= MAX_SAFE_INTEGER)
        .ok_or_else(|| "dispatch admission response sequence exhausted".to_string())?;
    write_worker_frame(
        output,
        request,
        sequence,
        "dispatch_boundary",
        json!({
            "localDispatchCrossed": true,
            "requestKind": request.kind,
            "requestPayloadDigest": request.payload_digest,
            "requestSequence": request.sequence,
        }),
    )?;
    *response_sequence = following;
    Ok(())
}

#[cfg(test)]
#[path = "dispatch_admission_tests.rs"]
mod tests;
