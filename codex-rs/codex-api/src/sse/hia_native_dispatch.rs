//! Responses dispatch types and the checked bridge to the native HIA owner.

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub(super) struct EventFields {
    pub(super) item: bool,
    pub(super) delta: bool,
    pub(super) item_id: bool,
    pub(super) call_id: bool,
    pub(super) summary_index: bool,
    pub(super) text: bool,
    pub(super) content_index: bool,
    pub(super) response: bool,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) enum EventAction {
    NoEvent,
    OutputItemDone,
    OutputTextDelta,
    ToolCallInputDeltaItemId,
    ToolCallInputDeltaCallId,
    ReasoningSummaryDelta,
    ReasoningSummaryDone,
    ReasoningContentDelta,
    Created,
    FailedResponse,
    FailedMissingResponse,
    Incomplete,
    Completed,
    OutputItemAdded,
    ReasoningSummaryPartAdded,
    IgnoredEvent,
    UnknownDelta,
    UnknownEvent,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) enum ErrorAction {
    ContextWindowExceeded,
    QuotaExceeded,
    UsageNotIncluded,
    CyberPolicy,
    MisalignmentPolicyViolation,
    InvalidRequest,
    ServerOverloaded,
    RateLimited,
    Retryable,
}

#[cfg(feature = "hia-native")]
pub(super) use wire::error_action;
#[cfg(feature = "hia-native")]
pub(super) use wire::event_action;

#[cfg(feature = "hia-native")]
mod wire {
    use super::ErrorAction;
    use super::EventAction;
    use super::EventFields;

    pub(super) const SOURCE_BYTES: usize = 112;
    pub(super) const RESULT_BYTES: usize = 128;
    type NativeResult<T> = Result<T, &'static str>;

    #[derive(Clone, Copy)]
    #[repr(u64)]
    pub(super) enum Operation {
        Event = 0,
        Error = 1,
    }

    // The complete byte length, first 48 bytes and last 6 bytes preserve every
    // observation needed by the HIA owner, without bounding the original name.
    // Field bits report Option presence, including empty strings and negative
    // indices. No event or error-code decision is made during encoding.
    pub(super) fn encode(
        operation: Operation,
        value: Option<&str>,
        fields: EventFields,
    ) -> NativeResult<[u8; SOURCE_BYTES]> {
        let bytes = value.unwrap_or_default().as_bytes();
        let length = u64::try_from(bytes.len())
            .map_err(|_| "response dispatch observation length exceeds the ABI domain")?;
        let bitmap = u64::from(fields.item)
            | (u64::from(fields.delta) << 1)
            | (u64::from(fields.item_id) << 2)
            | (u64::from(fields.call_id) << 3)
            | (u64::from(fields.summary_index) << 4)
            | (u64::from(fields.text) << 5)
            | (u64::from(fields.content_index) << 6)
            | (u64::from(fields.response) << 7);
        let mut source = [0_u8; SOURCE_BYTES];
        for (chunk, word) in source[..48].chunks_exact_mut(8).zip([
            1,
            operation as u64,
            length,
            bitmap,
            u64::from(value.is_some()),
            0,
        ]) {
            chunk.copy_from_slice(&word.to_le_bytes());
        }
        let prefix_length = bytes.len().min(48);
        source[48..48 + prefix_length].copy_from_slice(&bytes[..prefix_length]);
        let tail = &bytes[bytes.len().saturating_sub(6)..];
        source[96..96 + tail.len()].copy_from_slice(tail);
        Ok(source)
    }

    unsafe extern "C" {
        fn codex_hia_responses_dispatch(
            source: *const u8,
            source_len: u64,
            output: *mut u8,
            output_capacity: u64,
            workspace: *mut u8,
            workspace_len: u64,
        ) -> u64;
    }

    fn call(source: &[u8; SOURCE_BYTES]) -> NativeResult<u64> {
        let mut output = [0_u8; RESULT_BYTES];
        let mut workspace = [];
        // SAFETY: separate live arrays cover the complete advertised extents
        // during this synchronous call. HIA retains no pointers and validates
        // the complete source and capacity before any output write.
        let returned = unsafe {
            codex_hia_responses_dispatch(
                source.as_ptr(),
                source.len() as u64,
                output.as_mut_ptr(),
                output.len() as u64,
                workspace.as_mut_ptr(),
                workspace.len() as u64,
            )
        };
        checked_command(source, returned, &output)
    }

    pub(in crate::sse) fn event_action(
        kind: &str,
        fields: EventFields,
    ) -> NativeResult<EventAction> {
        let source = encode(Operation::Event, Some(kind), fields)?;
        decode_event(fields, call(&source)?)
    }

    pub(in crate::sse) fn error_action(code: Option<&str>) -> NativeResult<ErrorAction> {
        let source = encode(Operation::Error, code, EventFields::default())?;
        decode_error(code.is_some(), call(&source)?)
    }

    fn word(bytes: &[u8], offset: usize) -> NativeResult<u64> {
        let field = bytes
            .get(offset..offset + 8)
            .ok_or("incomplete response dispatch reply word")?;
        let mut encoded = [0_u8; 8];
        encoded.copy_from_slice(field);
        Ok(u64::from_le_bytes(encoded))
    }

    pub(super) fn checked_command(
        source: &[u8; SOURCE_BYTES],
        returned: u64,
        output: &[u8],
    ) -> NativeResult<u64> {
        // Compare the full u64 return and action. A matching low word never
        // admits high-bit contamination or a rejection marker.
        if returned != RESULT_BYTES as u64 || output.len() != RESULT_BYTES {
            return Err("native response dispatch rejected or returned an invalid extent");
        }
        if output[..SOURCE_BYTES] != source[..] || word(output, /*offset*/ 120)? != 0 {
            return Err("native response dispatch reply does not bind the whole request");
        }
        word(output, /*offset*/ 112)
    }

    pub(super) fn decode_event(fields: EventFields, command: u64) -> NativeResult<EventAction> {
        // These guards enforce the command's operand domain. HIA alone owns
        // name recognition, missing-field admission and tool-ID preference.
        let action = match command {
            0 => EventAction::NoEvent,
            1 if fields.item => EventAction::OutputItemDone,
            2 if fields.delta => EventAction::OutputTextDelta,
            3 if fields.delta && fields.item_id => EventAction::ToolCallInputDeltaItemId,
            4 if fields.delta && fields.call_id && !fields.item_id => {
                EventAction::ToolCallInputDeltaCallId
            }
            5 if fields.delta && fields.summary_index => EventAction::ReasoningSummaryDelta,
            6 if fields.item_id && fields.text && fields.summary_index => {
                EventAction::ReasoningSummaryDone
            }
            7 if fields.delta && fields.content_index => EventAction::ReasoningContentDelta,
            8 if fields.response => EventAction::Created,
            9 if fields.response => EventAction::FailedResponse,
            10 if !fields.response => EventAction::FailedMissingResponse,
            11 => EventAction::Incomplete,
            12 if fields.response => EventAction::Completed,
            13 if fields.item => EventAction::OutputItemAdded,
            14 if fields.summary_index => EventAction::ReasoningSummaryPartAdded,
            15 => EventAction::IgnoredEvent,
            16 => EventAction::UnknownDelta,
            17 => EventAction::UnknownEvent,
            _ => return Err("native response event command is outside its operand domain"),
        };
        Ok(action)
    }

    pub(super) fn decode_error(present: bool, command: u64) -> NativeResult<ErrorAction> {
        let action = match command {
            100 if present => ErrorAction::ContextWindowExceeded,
            101 if present => ErrorAction::QuotaExceeded,
            102 if present => ErrorAction::UsageNotIncluded,
            103 if present => ErrorAction::CyberPolicy,
            104 if present => ErrorAction::MisalignmentPolicyViolation,
            105 if present => ErrorAction::InvalidRequest,
            106 if present => ErrorAction::ServerOverloaded,
            107 if present => ErrorAction::RateLimited,
            108 => ErrorAction::Retryable,
            _ => return Err("native response error command is outside its operand domain"),
        };
        Ok(action)
    }
}

#[cfg(all(test, feature = "hia-native"))]
#[path = "hia_native_dispatch_wire_tests.rs"]
mod wire_tests;
