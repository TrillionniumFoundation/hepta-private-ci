//! Pure observation admission over ordered bounded HIA windows; the journal remains the writer.
use super::Error;
use super::NativeBoundaryStatus;
use super::NativeOwnerAuthority;
use super::NativeRunOutput;
use super::NativeRunRecord;
use super::NativeRunStatus;

#[cfg(not(feature = "hia-native"))]
use super::validate_digest;
#[cfg(not(feature = "hia-native"))]
use super::validate_identity;

#[cfg(not(feature = "hia-native"))]
pub(super) fn normalize(
    record: &NativeRunRecord,
    mut output: NativeRunOutput,
) -> Result<NativeRunOutput, Error> {
    let dispatch = record.dispatch.as_ref().ok_or(Error::AssignmentMismatch)?;
    if output.thread_id != dispatch.thread_id
        || output.model_provider != dispatch.model_provider
        || output.model != record.request.model
        || record
            .turn_id
            .as_ref()
            .is_some_and(|turn| turn != &output.turn_id)
    {
        return Err(Error::AssignmentMismatch);
    }
    if output.output.len() > 1024 * 1024
        || output
            .stop_reason
            .as_ref()
            .is_some_and(|reason| reason.len() > 4096)
    {
        return Err(Error::CapacityExceeded);
    }
    if let Some(digest) = &output.codex_terminal_correlation_digest {
        validate_digest(digest, "native codex terminal correlation")?;
    }
    let complete_frontier = dispatch.codex_authority_epoch.is_some()
        && dispatch.codex_revocation_revision.is_some()
        && dispatch.codex_revocation_head_sha256.is_some();
    if output.terminal_observed
        && output.boundary_status == NativeBoundaryStatus::Succeeded
        && dispatch.codex_request_digest.is_some()
        && !complete_frontier
    {
        output.boundary_status = NativeBoundaryStatus::Quarantined;
        output.stop_reason = Some(
            "historical runtime.codex dispatch lacks claim-time authority frontier; terminal truth retained but success qualification denied"
                .to_string(),
        );
    }
    if record.cancel_requested
        && output.terminal_observed
        && output.boundary_status == NativeBoundaryStatus::Succeeded
    {
        // The provider still finished and its usage can settle capacity, but
        // a finish after the durable cancellation cannot qualify as success.
        output.boundary_status = NativeBoundaryStatus::Cancelled;
        output.stop_reason.get_or_insert_with(|| {
            "durable cancellation was requested before terminal observation".to_string()
        });
    }
    if output.terminal_observed
        && dispatch.codex_request_digest.is_some()
        && (output.codex_terminal_correlation_digest.is_none()
            || output.boundary_status == NativeBoundaryStatus::Indeterminate)
    {
        return Err(Error::TerminalObservationMissing);
    }
    if let NativeOwnerAuthority::Lost { reason } = &output.owner_authority
        && (reason.is_empty() || reason.len() > 4096)
    {
        return Err(Error::InvalidIdentity("owner authority loss reason"));
    }
    if output.terminal_observed == (output.status == NativeRunStatus::Indeterminate)
        || (output.turn_id.is_empty()
            && (output.terminal_observed
                || output.observed_output_tokens.is_some()
                || !output.output.is_empty()))
    {
        return Err(Error::TerminalObservationMissing);
    }
    if let Some(previous) = &record.observation {
        // A late provider completion or usage refinement cannot erase a lost
        // owner, or retroactively authorize an unverified historical terminal.
        if (matches!(previous.owner_authority, NativeOwnerAuthority::Lost { .. })
            && previous.owner_authority != output.owner_authority)
            || (previous.terminal_observed
                && previous.owner_authority == NativeOwnerAuthority::Unverified
                && output.owner_authority == NativeOwnerAuthority::ObservedReady)
        {
            return Err(Error::Conflict);
        }
        if previous.terminal_observed
            && (previous.status != output.status
                || previous.boundary_status != output.boundary_status
                || !output.terminal_observed
                || previous.output != output.output
                || previous.codex_terminal_correlation_digest
                    != output.codex_terminal_correlation_digest)
        {
            return Err(Error::Conflict);
        }
        if previous.observed_output_tokens.is_some_and(|tokens| {
            output
                .observed_output_tokens
                .is_none_or(|next| next < tokens)
        }) {
            return Err(Error::Conflict);
        }
    }
    if !output.turn_id.is_empty() {
        validate_identity(&output.turn_id, "native turn")?;
    }
    Ok(output)
}

#[cfg(any(feature = "hia-native", test))]
const FIXED_BYTES: usize = 9_952;
#[cfg(any(feature = "hia-native", test))]
const MAX_OUTPUT_BYTES: usize = 1_048_576;
#[cfg(any(feature = "hia-native", test))]
const WINDOW_BYTES: usize = 519_280;
#[cfg(any(feature = "hia-native", test))]
const REPLY_EXTRA: usize = 64;

#[cfg(any(feature = "hia-native", test))]
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum Normalization {
    Unchanged,
    Quarantine,
    CancelInsertReason,
    CancelKeepReason,
}

#[cfg(any(feature = "hia-native", test))]
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum Step {
    Continue(usize),
    Complete(Normalization),
}

#[cfg(feature = "hia-native")]
pub(super) fn normalize(
    record: &NativeRunRecord,
    mut output: NativeRunOutput,
) -> Result<NativeRunOutput, Error> {
    let metadata = encode_metadata(record, &output);
    let current = output.output.as_bytes();
    let previous = record
        .observation
        .as_ref()
        .map_or(&[][..], |value| value.output.as_bytes());
    let mut offset = 0;
    let action = loop {
        let source = encode_window(&metadata, current, previous, offset);
        let mut reply = vec![0xa5; source.len() + REPLY_EXTRA];
        let written =
            codex_utils_hia_native::native_observation_admission(&source, &mut reply, &mut [])
                .unwrap_or_else(|error| {
                    panic!("HIA native observation admission ABI failed: {error}")
                });
        #[cfg(test)]
        let written = tests::corrupt_reply(written, offset, &mut reply);
        match decode(&source, written, &reply)? {
            Step::Continue(next) => {
                assert!(
                    next > offset && next <= 2 * WINDOW_BYTES,
                    "HIA observation continuation did not advance"
                );
                offset = next;
            }
            Step::Complete(action) => break action,
        }
    };
    match action {
        Normalization::Unchanged => {}
        Normalization::Quarantine => {
            output.boundary_status = NativeBoundaryStatus::Quarantined;
            output.stop_reason = Some(
                "historical runtime.codex dispatch lacks claim-time authority frontier; terminal truth retained but success qualification denied"
                    .to_string(),
            );
        }
        Normalization::CancelInsertReason => {
            output.boundary_status = NativeBoundaryStatus::Cancelled;
            output.stop_reason.get_or_insert_with(|| {
                "durable cancellation was requested before terminal observation".to_string()
            });
        }
        Normalization::CancelKeepReason => {
            output.boundary_status = NativeBoundaryStatus::Cancelled;
        }
    }
    Ok(output)
}

#[cfg(any(feature = "hia-native", test))]
fn run_status_tag(value: &NativeRunStatus) -> u64 {
    match value {
        NativeRunStatus::Completed => 0,
        NativeRunStatus::Failed => 1,
        NativeRunStatus::Interrupted => 2,
        NativeRunStatus::Indeterminate => 3,
    }
}

#[cfg(any(feature = "hia-native", test))]
fn boundary_tag(value: &NativeBoundaryStatus) -> u64 {
    match value {
        NativeBoundaryStatus::Succeeded => 0,
        NativeBoundaryStatus::Failed => 1,
        NativeBoundaryStatus::Interrupted => 2,
        NativeBoundaryStatus::Cancelled => 3,
        NativeBoundaryStatus::TimedOut => 4,
        NativeBoundaryStatus::Quarantined => 5,
        NativeBoundaryStatus::Indeterminate => 6,
    }
}

#[cfg(any(feature = "hia-native", test))]
fn authority_tag(value: &NativeOwnerAuthority) -> u64 {
    match value {
        NativeOwnerAuthority::Unverified => 0,
        NativeOwnerAuthority::ObservedReady => 1,
        NativeOwnerAuthority::Lost { .. } => 2,
    }
}

#[cfg(any(feature = "hia-native", test))]
fn lost_reason(value: &NativeOwnerAuthority) -> &str {
    match value {
        NativeOwnerAuthority::Lost { reason } => reason,
        _ => "",
    }
}

#[cfg(any(feature = "hia-native", test))]
fn word(source: &[u8], offset: usize) -> u64 {
    let mut value = [0; 8];
    value.copy_from_slice(&source[offset..offset + 8]);
    u64::from_le_bytes(value)
}

#[cfg(any(feature = "hia-native", test))]
fn put_word(source: &mut [u8], offset: usize, value: u64) {
    source[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
}

#[cfg(any(feature = "hia-native", test))]
fn put_field(source: &mut [u8], offset: usize, capacity: usize, value: &str) {
    put_word(source, offset, value.len() as u64);
    let copied = value.len().min(capacity);
    source[offset + 8..offset + 8 + copied].copy_from_slice(&value.as_bytes()[..copied]);
}

#[cfg(any(feature = "hia-native", test))]
fn encode_metadata(record: &NativeRunRecord, output: &NativeRunOutput) -> [u8; FIXED_BYTES] {
    let dispatch = record.dispatch.as_ref();
    let previous = record.observation.as_ref();
    // These stored bounds were admitted before the existing journal writer committed them.
    // Incoming byte lengths remain complete, even when their copied prefixes are bounded.
    assert!(
        record.request.model.len() <= 256,
        "stored native model exceeds its contract"
    );
    if let Some(value) = dispatch {
        assert!(value.thread_id.len() <= 128 && value.model_provider.len() <= 128);
    }
    if let Some(value) = &record.turn_id {
        assert!(value.len() <= 128);
    }
    if let Some(value) = previous {
        assert!(value.output.len() <= MAX_OUTPUT_BYTES);
        assert!(lost_reason(&value.owner_authority).len() <= 4096);
        assert!(
            value
                .codex_terminal_correlation_digest
                .as_ref()
                .is_none_or(|digest| digest.len() <= 64)
        );
    }
    let values: [u64; 28] = [
        2,
        0,
        u64::from(dispatch.is_some()),
        u64::from(dispatch.is_some_and(|value| value.codex_request_digest.is_some())),
        u64::from(dispatch.is_some_and(|value| value.codex_authority_epoch.is_some())),
        u64::from(dispatch.is_some_and(|value| value.codex_revocation_revision.is_some())),
        u64::from(dispatch.is_some_and(|value| value.codex_revocation_head_sha256.is_some())),
        u64::from(record.turn_id.is_some()),
        u64::from(record.cancel_requested),
        u64::from(previous.is_some()),
        run_status_tag(&output.status),
        boundary_tag(&output.boundary_status),
        u64::from(output.terminal_observed),
        u64::from(output.observed_output_tokens.is_some()),
        output.observed_output_tokens.unwrap_or(0),
        authority_tag(&output.owner_authority),
        u64::from(output.codex_terminal_correlation_digest.is_some()),
        u64::from(output.stop_reason.is_some()),
        output
            .stop_reason
            .as_ref()
            .map_or(0, |value| value.len() as u64),
        previous.map_or(0, |value| run_status_tag(&value.status)),
        previous.map_or(0, |value| boundary_tag(&value.boundary_status)),
        u64::from(previous.is_some_and(|value| value.terminal_observed)),
        u64::from(previous.is_some_and(|value| value.observed_output_tokens.is_some())),
        previous
            .and_then(|value| value.observed_output_tokens)
            .unwrap_or(0),
        previous.map_or(0, |value| authority_tag(&value.owner_authority)),
        u64::from(previous.is_some_and(|value| value.codex_terminal_correlation_digest.is_some())),
        output.output.len() as u64,
        previous.map_or(0, |value| value.output.len() as u64),
    ];
    let mut source = [0; FIXED_BYTES];
    for (offset, value) in values.into_iter().enumerate() {
        put_word(&mut source, offset * 8, value);
    }
    put_field(
        &mut source,
        224,
        128,
        dispatch.map_or("", |value| value.thread_id.as_str()),
    );
    put_field(&mut source, 360, 128, &output.thread_id);
    put_field(
        &mut source,
        496,
        128,
        dispatch.map_or("", |value| value.model_provider.as_str()),
    );
    put_field(&mut source, 632, 128, &output.model_provider);
    put_field(&mut source, 768, 256, &record.request.model);
    put_field(&mut source, 1032, 256, &output.model);
    put_field(
        &mut source,
        1296,
        128,
        record.turn_id.as_deref().unwrap_or(""),
    );
    put_field(&mut source, 1432, 128, &output.turn_id);
    put_field(
        &mut source,
        1568,
        64,
        output
            .codex_terminal_correlation_digest
            .as_deref()
            .unwrap_or(""),
    );
    put_field(
        &mut source,
        1640,
        64,
        previous
            .and_then(|value| value.codex_terminal_correlation_digest.as_deref())
            .unwrap_or(""),
    );
    put_field(
        &mut source,
        1712,
        4096,
        lost_reason(&output.owner_authority),
    );
    put_field(
        &mut source,
        5816,
        4096,
        previous.map_or("", |value| lost_reason(&value.owner_authority)),
    );
    source
}

#[cfg(any(feature = "hia-native", test))]
fn encode_window(
    metadata: &[u8; FIXED_BYTES],
    current: &[u8],
    previous: &[u8],
    offset: usize,
) -> Vec<u8> {
    assert!(matches!(offset, 0 | WINDOW_BYTES) || offset == 2 * WINDOW_BYTES);
    assert_eq!(word(metadata, 208), current.len() as u64);
    assert_eq!(word(metadata, 216), previous.len() as u64);
    let current_length = current.len().min(MAX_OUTPUT_BYTES);
    let previous_length = previous.len().min(MAX_OUTPUT_BYTES);
    let current_width = current_length.saturating_sub(offset).min(WINDOW_BYTES);
    let previous_width = previous_length.saturating_sub(offset).min(WINDOW_BYTES);
    assert!(offset == 0 || current_width + previous_width != 0);
    let mut source = Vec::with_capacity(FIXED_BYTES + current_width + previous_width);
    source.extend_from_slice(metadata);
    put_word(&mut source, 9920, u64::from(offset != 0));
    put_word(&mut source, 9928, offset as u64);
    put_word(&mut source, 9936, current_width as u64);
    put_word(&mut source, 9944, previous_width as u64);
    let current_start = offset.min(current_length);
    let previous_start = offset.min(previous_length);
    source.extend_from_slice(&current[current_start..current_start + current_width]);
    source.extend_from_slice(&previous[previous_start..previous_start + previous_width]);
    assert!(source.len() + REPLY_EXTRA <= MAX_OUTPUT_BYTES);
    source
}

#[cfg(any(feature = "hia-native", test))]
fn decode(source: &[u8], written: u32, reply: &[u8]) -> Result<Step, Error> {
    assert!(
        source.len() >= FIXED_BYTES && source.len() + REPLY_EXTRA <= MAX_OUTPUT_BYTES,
        "HIA observation request extent differs"
    );
    let offset: usize = word(source, 9928)
        .try_into()
        .unwrap_or_else(|error| panic!("bounded window offset: {error:?}"));
    assert!(matches!(offset, 0 | WINDOW_BYTES) || offset == 2 * WINDOW_BYTES);
    assert_eq!(word(source, 9920), u64::from(offset != 0));
    let current_length = word(source, 208).min(MAX_OUTPUT_BYTES as u64) as usize;
    let previous_length = word(source, 216).min(MAX_OUTPUT_BYTES as u64) as usize;
    let current_width = current_length.saturating_sub(offset).min(WINDOW_BYTES);
    let previous_width = previous_length.saturating_sub(offset).min(WINDOW_BYTES);
    assert_eq!(word(source, 9936), current_width as u64);
    assert_eq!(word(source, 9944), previous_width as u64);
    assert_eq!(source.len(), FIXED_BYTES + current_width + previous_width);
    let end = offset + current_width.max(previous_width);
    let complete = end == current_length.max(previous_length);
    assert!(offset == 0 || end > offset);
    let required = source.len() + REPLY_EXTRA;
    assert!(
        reply.len() == required
            && written == required as u32
            && reply[..8] == 2_u64.to_le_bytes()
            && word(reply, 16) == source.len() as u64
            && reply[40..48] == [0; 8]
            && reply[48..48 + source.len()] == source[..]
            && reply[48 + source.len()..] == [0; 16],
        "HIA native observation admission reply framing differs"
    );
    let code = word(reply, 8);
    let state = word(reply, 24);
    let next = word(reply, 32);
    if code == 1024 {
        assert!(
            state == 1
                && next == end as u64
                && !complete
                && end > offset
                && (end == WINDOW_BYTES || end == 2 * WINDOW_BYTES),
            "HIA observation continuation coverage differs"
        );
        return Ok(Step::Continue(end));
    }
    assert!(
        state == 2 && next == 0,
        "HIA observation terminal state differs"
    );
    let action = match code {
        0 => Normalization::Unchanged,
        256 => Normalization::Quarantine,
        512 => {
            assert_eq!(
                word(source, 136),
                0,
                "HIA cancellation insertion presence differs"
            );
            Normalization::CancelInsertReason
        }
        768 => {
            assert_eq!(
                word(source, 136),
                1,
                "HIA cancellation preservation presence differs"
            );
            Normalization::CancelKeepReason
        }
        1 => return Err(Error::AssignmentMismatch),
        2 => return Err(Error::CapacityExceeded),
        3 => return Err(Error::InvalidDigest("native codex terminal correlation")),
        4 => return Err(Error::TerminalObservationMissing),
        5 => return Err(Error::InvalidIdentity("owner authority loss reason")),
        6 => return Err(Error::Conflict),
        7 => return Err(Error::InvalidIdentity("native turn")),
        value => panic!("HIA native observation admission returned an unknown status: {value}"),
    };
    assert!(
        complete,
        "HIA observation success preceded complete window coverage"
    );
    Ok(Step::Complete(action))
}

#[cfg(test)]
#[path = "native_observation_admission_tests.rs"]
mod tests;
