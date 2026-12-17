use super::DeliveryDecision;
use super::decide;
use super::decide_with;
use crate::CognitiveContextItem;
use crate::CognitiveContextSnapshot;
use crate::MAX_COGNITIVE_CONTEXT_BYTES;
use codex_utils_hia_native::NativeAbiError;
use codex_utils_hia_native::NativeBuffer;
use pretty_assertions::assert_eq;

#[test]
fn native_budget_precedes_limit_at_the_exact_serialized_boundary() {
    let maximum = MAX_COGNITIVE_CONTEXT_BYTES;
    let ceiling = maximum - 1024;
    for (encoded, count, limit, expected) in [
        (ceiling - 1, 1, 1, DeliveryDecision::KeepAndFinish),
        (ceiling, 1, 1, DeliveryDecision::KeepAndFinish),
        (ceiling + 1, 1, 1, DeliveryDecision::DropOversized),
        (ceiling - 1, 3, 4, DeliveryDecision::Keep),
        (ceiling, 3, 4, DeliveryDecision::Keep),
        (ceiling + 1, 3, 4, DeliveryDecision::DropOversized),
        (ceiling - 1, 4, 4, DeliveryDecision::KeepAndFinish),
        (ceiling, 4, 4, DeliveryDecision::KeepAndFinish),
        (ceiling + 1, 4, 4, DeliveryDecision::DropOversized),
    ] {
        assert_eq!(decide(encoded, count, limit, maximum).unwrap(), expected);
    }
}

#[test]
fn real_json_escape_bytes_skip_an_oversized_item_and_stop_after_the_limit() {
    let large = 2000;
    let small = 20;
    let text = [
        "\"\\\n".repeat(large),
        "é🧠".repeat(small),
        "short".to_string(),
        "must not materialize after the limit".to_string(),
    ];
    let digest_length = 64;
    let mut response = CognitiveContextSnapshot {
        snapshot_digest: "a".repeat(digest_length),
        read_digest: "b".repeat(digest_length),
        omitted_records: 0,
        items: Vec::new(),
        plan: None,
    };
    let limit = 2;
    let mut materialized = 0;
    let mut expected = Vec::new();
    for (index, content) in text.into_iter().enumerate() {
        let item = CognitiveContextItem {
            memory_id: format!("memory-{index}"),
            revision: index as u64 + 1,
            content,
            content_sha256: "c".repeat(digest_length),
        };
        if index == 1 || index == 2 {
            expected.push(item.clone());
        }
        materialized += 1;
        response.items.push(item);
        let encoded = serde_json::to_vec(&response).unwrap().len();
        match decide(
            encoded,
            response.items.len(),
            limit,
            MAX_COGNITIVE_CONTEXT_BYTES,
        )
        .unwrap()
        {
            DeliveryDecision::DropOversized => {
                response.items.pop();
                continue;
            }
            DeliveryDecision::Keep => {}
            DeliveryDecision::KeepAndFinish => break,
        }
    }
    assert_eq!((response.items, materialized), (expected, 3));
}

#[test]
fn every_native_failure_closes_only_the_read_without_rust_fallback() {
    let encoded = 100;
    let count = 1;
    let limit = 4;
    for error in [
        NativeAbiError::InvalidRequest,
        NativeAbiError::InsufficientBuffer,
        NativeAbiError::InvalidResult(u64::MAX),
        NativeAbiError::BufferTooLarge {
            buffer: NativeBuffer::Source,
            actual: usize::MAX,
        },
    ] {
        let result = decide_with(
            encoded,
            count,
            limit,
            MAX_COGNITIVE_CONTEXT_BYTES,
            |_, _, _| Err(error),
        );
        assert!(matches!(
            result,
            Err(super::CognitiveContextError::ReadUnavailable(_))
        ));
    }
}

#[test]
fn malformed_native_reply_cannot_admit_a_delivery() {
    let encoded = 100;
    let count = 1;
    let limit = 4;
    for (written, version, action) in [
        (0, 1, 1),
        (15, 1, 1),
        (17, 1, 1),
        (16, 0, 1),
        (16, 1, 3),
        (16, 1, u64::MAX),
    ] {
        let result = decide_with(
            encoded,
            count,
            limit,
            MAX_COGNITIVE_CONTEXT_BYTES,
            |_, output, _| {
                output[..8].copy_from_slice(&u64::to_le_bytes(version));
                output[8..].copy_from_slice(&u64::to_le_bytes(action));
                Ok(written)
            },
        );
        assert!(matches!(
            result,
            Err(super::CognitiveContextError::ReadUnavailable(_))
        ));
    }
}

#[test]
fn native_rejects_an_impossible_post_push_state() {
    let encoded = 100;
    for (count, limit) in [(0, 1), (2, 1), (1, 0), (1, 5)] {
        assert!(matches!(
            decide(encoded, count, limit, MAX_COGNITIVE_CONTEXT_BYTES),
            Err(super::CognitiveContextError::ReadUnavailable(_))
        ));
    }
}
