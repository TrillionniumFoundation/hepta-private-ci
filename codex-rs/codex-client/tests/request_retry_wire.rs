#![cfg(feature = "hia-native")]

use codex_client::RetryOn;
use codex_http_client::TransportError;
use pretty_assertions::assert_eq;

#[path = "../src/hia_request_retry.rs"]
mod bridge;

fn request(attempt: u64, maximum: u64) -> [u8; bridge::SOURCE_BYTES] {
    bridge::encode(
        &RetryOn {
            retry_429: false,
            retry_5xx: false,
            retry_transport: true,
        },
        &TransportError::Timeout,
        attempt,
        maximum,
    )
}

fn reply(
    source: &[u8; bridge::SOURCE_BYTES],
    action: u64,
    next: u64,
) -> [u8; bridge::RESULT_BYTES] {
    let mut output = [0_u8; bridge::RESULT_BYTES];
    output[..bridge::SOURCE_BYTES].copy_from_slice(source);
    output[64..72].copy_from_slice(&action.to_le_bytes());
    output[72..80].copy_from_slice(&next.to_le_bytes());
    output
}

#[test]
fn actual_native_call_preserves_full_width_next_attempt() -> Result<(), TransportError> {
    assert_eq!(
        bridge::next_attempt(
            &RetryOn {
                retry_429: false,
                retry_5xx: false,
                retry_transport: true,
            },
            &TransportError::Timeout,
            u64::MAX - 1,
            u64::MAX,
        )?,
        Some(u64::MAX)
    );
    Ok(())
}

#[test]
fn every_echo_bit_is_checked() {
    let source = request(/*attempt*/ 0, /*maximum*/ 1);
    for at in 0..bridge::SOURCE_BYTES {
        for bit in 0..8 {
            let mut output = reply(&source, /*action*/ 1, /*next*/ 1);
            output[at] ^= 1 << bit;
            assert!(bridge::decode(&source, /*returned*/ 96, &output).is_err());
        }
    }
}

#[test]
fn full_return_word_and_exact_reply_extent_are_checked() {
    let source = request(/*attempt*/ 0, /*maximum*/ 1);
    let output = reply(&source, /*action*/ 1, /*next*/ 1);
    for returned in [
        0,
        1,
        95,
        97,
        u64::MAX,
        (1_u64 << 32) | 96,
        (1_u64 << 63) | 96,
    ] {
        assert!(bridge::decode(&source, returned, &output).is_err());
    }
    for length in [0, 1, 64, 95, 97, 128] {
        let mut malformed = output.to_vec();
        malformed.resize(length, 0);
        assert!(bridge::decode(&source, /*returned*/ 96, &malformed).is_err());
    }
}

#[test]
fn every_reserved_reply_bit_is_checked() {
    let source = request(/*attempt*/ 0, /*maximum*/ 1);
    for at in 80..96 {
        for bit in 0..8 {
            let mut output = reply(&source, /*action*/ 1, /*next*/ 1);
            output[at] ^= 1 << bit;
            assert!(bridge::decode(&source, /*returned*/ 96, &output).is_err());
        }
    }
}

#[test]
fn a_matching_echo_does_not_legalize_an_invalid_request() {
    for (at, value) in [
        (0, 0),
        (0, 2),
        (0, 1_u64 << 32),
        (8, 8),
        (8, 1_u64 << 63),
        (16, 6),
        (16, u64::MAX),
        (24, 429),
        (24, u64::MAX),
        (48, 1),
        (48, 1_u64 << 63),
        (56, 1),
        (56, 1_u64 << 63),
    ] {
        let mut source = request(/*attempt*/ 0, /*maximum*/ 1);
        source[at..at + 8].copy_from_slice(&value.to_le_bytes());
        let output = reply(&source, /*action*/ 1, /*next*/ 1);
        assert!(bridge::decode(&source, /*returned*/ 96, &output).is_err());
    }
    for status in [0_u64, 1, 99, 1000, u64::MAX] {
        let mut source = request(/*attempt*/ 0, /*maximum*/ 1);
        source[16..24].copy_from_slice(&0_u64.to_le_bytes());
        source[24..32].copy_from_slice(&status.to_le_bytes());
        let output = reply(&source, /*action*/ 0, /*next*/ 0);
        assert!(bridge::decode(&source, /*returned*/ 96, &output).is_err());
    }
}

#[test]
fn actions_cannot_change_budget_or_error_eligibility() {
    let allowed = request(/*attempt*/ 0, /*maximum*/ 1);
    let exhausted = request(/*attempt*/ 1, /*maximum*/ 1);
    assert!(
        bridge::decode(
            &allowed,
            /*returned*/ 96,
            &reply(&allowed, /*action*/ 0, /*next*/ 0)
        )
        .is_err()
    );
    assert!(
        bridge::decode(
            &exhausted,
            /*returned*/ 96,
            &reply(&exhausted, /*action*/ 1, /*next*/ 2)
        )
        .is_err()
    );
    for action in [2_u64, 3, 1_u64 << 32, u64::MAX] {
        assert!(
            bridge::decode(
                &allowed,
                /*returned*/ 96,
                &reply(&allowed, action, /*next*/ 1)
            )
            .is_err()
        );
    }
    let mut disabled = allowed;
    disabled[8..16].copy_from_slice(&0_u64.to_le_bytes());
    assert!(
        bridge::decode(
            &disabled,
            /*returned*/ 96,
            &reply(&disabled, /*action*/ 1, /*next*/ 1)
        )
        .is_err()
    );
}

#[test]
fn next_index_must_increment_exactly_without_truncation() {
    let source = request(u64::from(u32::MAX), u64::MAX);
    assert_eq!(
        bridge::decode(
            &source,
            /*returned*/ 96,
            &reply(&source, /*action*/ 1, /*next*/ 1_u64 << 32)
        ),
        Ok(Some(1_u64 << 32))
    );
    for next in [0, 1, u64::from(u32::MAX), (1_u64 << 32) + 1, u64::MAX] {
        assert!(
            bridge::decode(
                &source,
                /*returned*/ 96,
                &reply(&source, /*action*/ 1, next)
            )
            .is_err()
        );
    }
}

#[test]
fn stop_cannot_carry_a_pending_retry() {
    let source = request(u64::MAX, u64::MAX);
    assert_eq!(
        bridge::decode(
            &source,
            /*returned*/ 96,
            &reply(&source, /*action*/ 0, /*next*/ 0)
        ),
        Ok(None)
    );
    for next in [1, 1_u64 << 32, u64::MAX] {
        assert!(
            bridge::decode(
                &source,
                /*returned*/ 96,
                &reply(&source, /*action*/ 0, next)
            )
            .is_err()
        );
    }
    assert!(
        bridge::decode(
            &source,
            /*returned*/ 96,
            &reply(&source, /*action*/ 1, /*next*/ 0)
        )
        .is_err()
    );
}
