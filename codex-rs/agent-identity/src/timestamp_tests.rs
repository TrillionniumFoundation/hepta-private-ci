use super::seconds_at;
use crate::AgentIdentityKey;
use crate::BASE64_STANDARD;
use crate::sign_agent_assertion_payload;
use crate::sign_task_registration_payload;
use base64::Engine as _;
use ed25519_dalek::Signature;
use ed25519_dalek::SigningKey;
use ed25519_dalek::Verifier as _;
use ed25519_dalek::pkcs8::EncodePrivateKey;
use jiff::Timestamp;
use jiff::tz::Offset;
use pretty_assertions::assert_eq;

#[test]
fn seconds_timestamp_preserves_utc_bytes_and_truncates_fraction() -> anyhow::Result<()> {
    let cases = [
        (Timestamp::UNIX_EPOCH, "1970-01-01T00:00:00Z"),
        (
            "2024-02-29T23:59:59.999999999Z".parse()?,
            "2024-02-29T23:59:59Z",
        ),
        (
            "2024-03-01T00:30:00.123456789+01:00".parse()?,
            "2024-02-29T23:30:00Z",
        ),
    ];
    for (now, expected) in cases {
        assert_eq!(seconds_at(now), expected);
    }
    Ok(())
}

#[test]
fn timestamp_bytes_remain_bound_to_both_original_signed_payloads() {
    let signing_key = SigningKey::from_bytes(&[7u8; 32]);
    let private_key = signing_key.to_pkcs8_der().expect("encode signing key");
    let encoded_key = BASE64_STANDARD.encode(private_key.as_bytes());
    let key = AgentIdentityKey {
        agent_runtime_id: "agent-123",
        private_key_pkcs8_base64: &encoded_key,
    };
    let timestamp = seconds_at(
        "2024-02-29T23:59:59.999999999Z"
            .parse()
            .expect("valid timestamp fixture"),
    );
    assert_eq!(timestamp, "2024-02-29T23:59:59Z");
    let cases = [
        (
            sign_agent_assertion_payload(key, "task-123", &timestamp)
                .expect("sign agent assertion"),
            b"agent-123:task-123:2024-02-29T23:59:59Z".as_slice(),
        ),
        (
            sign_task_registration_payload(key, &timestamp).expect("sign task registration"),
            b"agent-123:2024-02-29T23:59:59Z".as_slice(),
        ),
    ];
    for (encoded, expected_payload) in cases {
        let bytes = BASE64_STANDARD.decode(encoded).expect("decode signature");
        let signature = Signature::from_slice(&bytes).expect("parse signature");
        signing_key
            .verifying_key()
            .verify(expected_payload, &signature)
            .expect("signature must verify over the original literal payload bytes");
    }
}

#[test]
fn agent_timestamps_keep_utc_whole_seconds_without_rounding() {
    let cases = [
        (0, "1970-01-01T00:00:00Z"),
        (-1, "1969-12-31T23:59:59Z"),
        (999_999_999, "1970-01-01T00:00:00Z"),
        (1_000_000_000, "1970-01-01T00:00:01Z"),
        (1_709_251_199_123_456_789, "2024-02-29T23:59:59Z"),
        (-62_135_596_800_000_000_000, "0001-01-01T00:00:00Z"),
    ];

    for (nanoseconds, expected) in cases {
        let timestamp = Timestamp::from_nanosecond(nanoseconds).expect("valid timestamp fixture");
        assert_eq!(seconds_at(timestamp), expected);
        for offset_seconds in [-43_200, 19_800, 50_400] {
            let offset = Offset::from_seconds(offset_seconds).expect("valid UTC offset");
            assert_eq!(
                seconds_at(timestamp.to_zoned(offset.to_time_zone()).timestamp()),
                expected,
            );
        }
    }
}
