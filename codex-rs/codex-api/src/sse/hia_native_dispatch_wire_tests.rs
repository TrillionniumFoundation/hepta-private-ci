use super::ErrorAction;
use super::EventAction;
use super::EventFields;
use super::wire::Operation;
use super::wire::RESULT_BYTES;
use super::wire::SOURCE_BYTES;
use super::wire::checked_command;
use super::wire::decode_error;
use super::wire::decode_event;
use super::wire::encode;
use pretty_assertions::assert_eq;

fn fields(bitmap: u8) -> EventFields {
    EventFields {
        item: bitmap & 1 != 0,
        delta: bitmap & 2 != 0,
        item_id: bitmap & 4 != 0,
        call_id: bitmap & 8 != 0,
        summary_index: bitmap & 16 != 0,
        text: bitmap & 32 != 0,
        content_index: bitmap & 64 != 0,
        response: bitmap & 128 != 0,
    }
}

fn reply(source: &[u8; SOURCE_BYTES], action: u64) -> [u8; RESULT_BYTES] {
    let mut output = [0_u8; RESULT_BYTES];
    output[..SOURCE_BYTES].copy_from_slice(source);
    output[112..120].copy_from_slice(&action.to_le_bytes());
    output
}

#[test]
fn observation_preserves_complete_byte_length_prefix_tail_and_presence() -> Result<(), &'static str>
{
    // A byte boundary may split a UTF-8 scalar: this ABI observes bytes and does
    // not impose a second string-validity or name-length restriction.
    let kind = format!("a{}tail", "界".repeat(20_000));
    let bytes = kind.as_bytes();
    let source = encode(Operation::Event, Some(&kind), fields(/*bitmap*/ 255))?;
    let mut expected = [0_u8; SOURCE_BYTES];
    for (chunk, value) in
        expected[..48]
            .chunks_exact_mut(8)
            .zip([1_u64, 0, bytes.len() as u64, 255, 1, 0])
    {
        chunk.copy_from_slice(&value.to_le_bytes());
    }
    expected[48..96].copy_from_slice(&bytes[..48]);
    expected[96..102].copy_from_slice(&bytes[bytes.len() - 6..]);
    assert_eq!(source, expected);
    Ok(())
}

#[test]
fn empty_and_absent_error_codes_have_distinct_observations() -> Result<(), &'static str> {
    let absent = encode(
        Operation::Error,
        /*value*/ None,
        EventFields::default(),
    )?;
    let present = encode(Operation::Error, Some(""), EventFields::default())?;
    let mut expected_absent = [0_u8; SOURCE_BYTES];
    expected_absent[0] = 1;
    expected_absent[8] = 1;
    let mut expected_present = expected_absent;
    expected_present[32] = 1;
    assert_eq!(absent, expected_absent);
    assert_eq!(present, expected_present);
    Ok(())
}

#[test]
fn short_observations_have_canonical_zero_padding() -> Result<(), &'static str> {
    let source = encode(Operation::Event, Some("abc"), EventFields::default())?;
    let mut expected = [0_u8; SOURCE_BYTES];
    expected[0] = 1;
    expected[16] = 3;
    expected[32] = 1;
    expected[48..51].copy_from_slice(b"abc");
    expected[96..99].copy_from_slice(b"abc");
    assert_eq!(source, expected);
    for bit in 0..8 {
        let bitmap = 1_u8 << bit;
        let encoded = encode(Operation::Event, Some("abc"), fields(bitmap))?;
        let mut with_field = expected;
        with_field[24] = bitmap;
        assert_eq!(encoded, with_field);
    }
    Ok(())
}

#[test]
fn every_echo_byte_and_reserved_byte_is_checked() -> Result<(), &'static str> {
    let source = encode(
        Operation::Event,
        Some("response.incomplete"),
        fields(/*bitmap*/ 255),
    )?;
    let valid = reply(&source, /*action*/ 11);
    assert_eq!(checked_command(&source, /*returned*/ 128, &valid), Ok(11));
    for offset in (0..112).chain(120..128) {
        for bit in 0..8 {
            let mut corrupted = valid;
            corrupted[offset] ^= 1 << bit;
            assert!(checked_command(&source, /*returned*/ 128, &corrupted).is_err());
        }
    }
    Ok(())
}

#[test]
fn rejection_extent_and_high_return_bits_are_not_truncated() -> Result<(), &'static str> {
    let source = encode(
        Operation::Error,
        /*value*/ None,
        EventFields::default(),
    )?;
    let valid = reply(&source, /*action*/ 108);
    for returned in [0, 127, 129, 0xFFFF_FFFE, 0xFFFF_FFFF, u64::MAX] {
        assert!(checked_command(&source, returned, &valid).is_err());
    }
    for bit in 32..64 {
        assert!(checked_command(&source, (1_u64 << bit) | 128, &valid).is_err());
    }
    assert!(checked_command(&source, /*returned*/ 128, &valid[..127]).is_err());
    let mut excess = valid.to_vec();
    excess.push(0);
    assert!(checked_command(&source, /*returned*/ 128, &excess).is_err());
    Ok(())
}

#[test]
fn event_commands_require_their_operands() {
    let cases = [
        (1, 1, EventAction::OutputItemDone),
        (2, 2, EventAction::OutputTextDelta),
        (3, 6, EventAction::ToolCallInputDeltaItemId),
        (4, 10, EventAction::ToolCallInputDeltaCallId),
        (5, 18, EventAction::ReasoningSummaryDelta),
        (6, 52, EventAction::ReasoningSummaryDone),
        (7, 66, EventAction::ReasoningContentDelta),
        (8, 128, EventAction::Created),
        (9, 128, EventAction::FailedResponse),
        (12, 128, EventAction::Completed),
        (13, 1, EventAction::OutputItemAdded),
        (14, 16, EventAction::ReasoningSummaryPartAdded),
    ];
    for (command, required, expected) in cases {
        assert_eq!(decode_event(fields(required), command), Ok(expected));
        for bit in 0..8 {
            let removed = required & !(1 << bit);
            if removed != required {
                assert!(decode_event(fields(removed), command).is_err());
            }
        }
    }
    assert!(decode_event(fields(/*bitmap*/ 14), /*command*/ 4).is_err());
    assert_eq!(
        decode_event(fields(/*bitmap*/ 14), /*command*/ 3),
        Ok(EventAction::ToolCallInputDeltaItemId)
    );
    assert_eq!(
        decode_event(fields(/*bitmap*/ 0), /*command*/ 10),
        Ok(EventAction::FailedMissingResponse)
    );
    assert!(decode_event(fields(/*bitmap*/ 128), /*command*/ 10).is_err());
}

#[test]
fn operand_free_event_commands_remain_valid_for_every_presence_bitmap() {
    let cases = [
        (0, EventAction::NoEvent),
        (11, EventAction::Incomplete),
        (15, EventAction::IgnoredEvent),
        (16, EventAction::UnknownDelta),
        (17, EventAction::UnknownEvent),
    ];
    for bitmap in 0..=u8::MAX {
        for (command, action) in cases {
            assert_eq!(decode_event(fields(bitmap), command), Ok(action));
        }
    }
}

#[test]
fn error_command_domain_preserves_rate_limit_and_code_presence() {
    let cases = [
        (100, ErrorAction::ContextWindowExceeded),
        (101, ErrorAction::QuotaExceeded),
        (102, ErrorAction::UsageNotIncluded),
        (103, ErrorAction::CyberPolicy),
        (104, ErrorAction::MisalignmentPolicyViolation),
        (105, ErrorAction::InvalidRequest),
        (106, ErrorAction::ServerOverloaded),
        (107, ErrorAction::RateLimited),
        (108, ErrorAction::Retryable),
    ];
    for (command, action) in cases {
        assert_eq!(decode_error(/*present*/ true, command), Ok(action));
        if command != 108 {
            assert!(decode_error(/*present*/ false, command).is_err());
        }
    }
    assert_eq!(
        decode_error(/*present*/ false, /*command*/ 108),
        Ok(ErrorAction::Retryable)
    );
}

#[test]
fn unknown_cross_operation_and_high_bit_commands_are_rejected() -> Result<(), &'static str> {
    let source = encode(
        Operation::Event,
        Some("response.incomplete"),
        fields(/*bitmap*/ 255),
    )?;
    for command in [18, 99, 100, 107, 108, 109, u64::MAX] {
        assert!(decode_event(fields(/*bitmap*/ 255), command).is_err());
    }
    for command in [0, 1, 11, 17, 18, 99, 109, u64::MAX] {
        assert!(decode_error(/*present*/ true, command).is_err());
    }
    for bit in 32..64 {
        let event_command = (1_u64 << bit) | 11;
        let output = reply(&source, event_command);
        let decoded = checked_command(&source, /*returned*/ 128, &output)?;
        assert_eq!(decoded, event_command);
        assert!(decode_event(fields(/*bitmap*/ 255), decoded).is_err());
        assert!(decode_error(/*present*/ true, (1_u64 << bit) | 108).is_err());
    }
    Ok(())
}
