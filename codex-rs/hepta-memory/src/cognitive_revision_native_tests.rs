use super::*;

use codex_hepta_contracts::Sha256Digest;
use pretty_assertions::assert_eq;

use crate::cognitive_model::MemoryVerification;

fn draft() -> MemoryRevisionDraft {
    MemoryRevisionDraft {
        scope: CognitiveScope::AgentPrivate,
        content: "original observation".to_string(),
        verification: MemoryVerification::Verified,
        lifecycle: MemoryLifecycleState::Active,
        valid_from_unix_seconds: 0,
        valid_to_unix_seconds: None,
        citations: Vec::new(),
    }
}

fn reply(source: &[u8], output: &mut [u8], status: u64, next: u64) {
    let values = [
        VERSION,
        word(source, /*offset*/ 8),
        status,
        next,
        word(source, /*offset*/ 64),
        word(source, /*offset*/ 72),
        word(source, /*offset*/ 16),
        word(source, /*offset*/ 56),
    ];
    for (index, value) in values.into_iter().enumerate() {
        put_word(output, index * 8, value);
    }
}

fn is_boundary(value: Result<(u64, u64), CognitiveStoreError>) {
    assert!(
        matches!(value, Err(CognitiveStoreError::NativeBoundary(_))),
        "{value:?}"
    );
}

#[test]
fn draft_encoding_preserves_full_signed_time_and_byte_lengths() {
    let mut draft = draft();
    draft.content = "é".repeat(32768);
    draft.valid_from_unix_seconds = i64::MIN;
    draft.valid_to_unix_seconds = Some(i64::MAX);
    draft.lifecycle = MemoryLifecycleState::Tombstoned {
        reason: "\u{3000}".repeat(1024),
    };
    let source = encode_draft(&draft).expect("encode observations");
    assert_eq!(word(&source, /*offset*/ 16), 65536);
    assert_eq!(&source[24..32], &i64::MIN.to_le_bytes());
    assert_eq!(&source[40..48], &i64::MAX.to_le_bytes());
    assert_eq!(word(&source, /*offset*/ 56), 3072);
    assert_eq!(
        &source[256..512],
        &"\u{3000}".repeat(1024).as_bytes()[..256]
    );
}

#[test]
fn transition_encoding_preserves_unbounded_public_draft_digest_and_lifecycle() {
    let mut draft = draft();
    let digest = format!("{}{}", "a".repeat(64), "\u{3000}".repeat(1024 * 1024));
    draft.scope = CognitiveScope::WorkspacePrivate {
        workspace_sha256: serde_json::from_value(serde_json::json!(digest))
            .expect("original serde construction"),
    };
    let current_scope = CognitiveScope::WorkspacePrivate {
        workspace_sha256: Sha256Digest::parse("a".repeat(64)).expect("decoded scope"),
    };
    let lifecycle = format!("tombstoned{}", "x".repeat(1024 * 1024));
    let source = encode_transition(
        /*current_revision*/ i64::MIN,
        /*expected_revision*/ u64::MAX,
        &current_scope,
        &lifecycle,
        &draft,
    )
    .expect("encode observations");
    assert_eq!(word(&source, /*offset*/ 104), 64 + 3 * 1024 * 1024);
    assert_eq!(&source[112..176], &source[176..240]);
    assert_eq!(word(&source, /*offset*/ 96), 10 + 1024 * 1024);
    assert_eq!(&source[240..250], b"tombstoned");
    assert_eq!(&source[64..72], &i64::MIN.to_le_bytes());
    assert_eq!(word(&source, /*offset*/ 72), u64::MAX);
}

#[test]
fn bridge_errors_are_native_boundary_without_retry() {
    let source = encode_draft(&draft()).expect("source");
    let calls = std::cell::Cell::new(0);
    is_boundary(invoke_with(&source, |_, _, _| {
        calls.set(calls.get() + 1);
        Err(NativeAbiError::InvalidRequest)
    }));
    assert_eq!(calls.get(), 1);
}

#[test]
fn malformed_reply_width_and_protocol_are_rejected() {
    let source = encode_draft(&draft()).expect("source");
    for width in [0, 1, 63, 65, u32::MAX] {
        is_boundary(invoke_with(&source, |source, output, _| {
            reply(source, output, /*status*/ 0, /*next*/ 0);
            Ok(width)
        }));
    }
    for offset in [0, 8, 32, 40, 48, 56] {
        is_boundary(invoke_with(&source, |source, output, _| {
            reply(source, output, /*status*/ 0, /*next*/ 0);
            output[offset] ^= 1;
            Ok(OUTPUT_BYTES as u32)
        }));
    }
}

#[test]
fn statuses_are_bound_to_the_original_observation_phase() {
    let draft = draft();
    let draft_source = encode_draft(&draft).expect("draft source");
    let transition = encode_transition(
        /*current_revision*/ 1,
        /*expected_revision*/ 1,
        &CognitiveScope::AgentPrivate,
        "active",
        &draft,
    )
    .expect("transition source");
    for status in [4, 5, 6, 7, 8, 9, u64::MAX] {
        is_boundary(invoke_with(&draft_source, |source, output, _| {
            reply(source, output, status, /*next*/ 0);
            Ok(OUTPUT_BYTES as u32)
        }));
    }
    for status in [1, 2, 3, 9, u64::MAX] {
        is_boundary(invoke_with(&transition, |source, output, _| {
            reply(source, output, status, /*next*/ 0);
            Ok(OUTPUT_BYTES as u32)
        }));
    }
}

#[test]
fn failure_successors_and_inconsistent_success_are_rejected() {
    let source = encode_transition(
        /*current_revision*/ 17,
        /*expected_revision*/ 17,
        &CognitiveScope::AgentPrivate,
        "active",
        &draft(),
    )
    .expect("source");
    for status in [4, 5, 6, 7, 8] {
        is_boundary(invoke_with(&source, |source, output, _| {
            reply(source, output, status, /*next*/ 18);
            Ok(OUTPUT_BYTES as u32)
        }));
    }
    for next in [0, 1, 17, 19, i64::MAX as u64 + 1, u64::MAX] {
        is_boundary(invoke_with(&source, |source, output, _| {
            reply(source, output, /*status*/ 0, next);
            Ok(OUTPUT_BYTES as u32)
        }));
    }
}

#[test]
fn impossible_native_overflow_cannot_enter_corrupt_recovery() {
    for (current, expected, lifecycle) in [
        (1, 1, "active"),
        (i64::MAX, 1, "active"),
        (i64::MAX, i64::MAX as u64, "tombstoned"),
    ] {
        let source = encode_transition(
            current,
            expected,
            &CognitiveScope::AgentPrivate,
            lifecycle,
            &draft(),
        )
        .expect("source");
        is_boundary(invoke_with(&source, |source, output, _| {
            reply(source, output, /*status*/ 8, /*next*/ 0);
            Ok(OUTPUT_BYTES as u32)
        }));
    }
    let current_scope = CognitiveScope::WorkspacePrivate {
        workspace_sha256: Sha256Digest::parse("a".repeat(64)).expect("current scope"),
    };
    for scope in [
        CognitiveScope::AgentPrivate,
        CognitiveScope::WorkspacePrivate {
            workspace_sha256: Sha256Digest::parse("b".repeat(64)).expect("different digest"),
        },
        CognitiveScope::WorkspacePrivate {
            workspace_sha256: serde_json::from_value(serde_json::json!(format!(
                "{}x",
                "a".repeat(64)
            )))
            .expect("long digest with the current prefix"),
        },
    ] {
        let mut draft = draft();
        draft.scope = scope;
        let source = encode_transition(
            /*current_revision*/ i64::MAX,
            /*expected_revision*/ i64::MAX as u64,
            &current_scope,
            "active",
            &draft,
        )
        .expect("source");
        is_boundary(invoke_with(&source, |source, output, _| {
            reply(source, output, /*status*/ 8, /*next*/ 0);
            Ok(OUTPUT_BYTES as u32)
        }));
    }
}

#[test]
fn native_draft_preserves_original_validation_priority_and_unicode_trim() {
    let mut draft = draft();
    draft.content.clear();
    draft.valid_to_unix_seconds = Some(0);
    draft.lifecycle = MemoryLifecycleState::Tombstoned {
        reason: "\u{3000}".to_string(),
    };
    assert!(
        matches!(validate_revision_draft(&draft), Err(CognitiveStoreError::Invalid(message))
        if message == "memory content must contain 1..=65536 bytes")
    );
    draft.content = "x".to_string();
    assert!(
        matches!(validate_revision_draft(&draft), Err(CognitiveStoreError::Invalid(message))
        if message == "memory valid_to must be after valid_from")
    );
    draft.valid_to_unix_seconds = Some(1);
    assert!(
        matches!(validate_revision_draft(&draft), Err(CognitiveStoreError::Invalid(message))
        if message == "tombstone reason must contain 1..=256 bytes")
    );
    draft.lifecycle = MemoryLifecycleState::Tombstoned {
        reason: "\0".to_string(),
    };
    validate_revision_draft(&draft).expect("original NUL reason is nonblank");
}

#[test]
fn native_transition_preserves_scope_range_cas_and_lifecycle_priority() {
    let draft = draft();
    let workspace = CognitiveScope::WorkspacePrivate {
        workspace_sha256: Sha256Digest::parse("a".repeat(64)).expect("scope"),
    };
    assert!(matches!(
        next_revision(
            /*current_revision*/ 1,
            /*expected_revision*/ u64::MAX,
            &workspace,
            "tombstoned",
            &draft
        ),
        Err(CognitiveStoreError::AccessDenied(_))
    ));
    assert!(matches!(
        next_revision(
            /*current_revision*/ 1,
            /*expected_revision*/ u64::MAX,
            &CognitiveScope::AgentPrivate,
            "tombstoned",
            &draft
        ),
        Err(CognitiveStoreError::Invalid(_))
    ));
    assert!(
        matches!(next_revision(/*current_revision*/ 1, /*expected_revision*/ 2,
        &CognitiveScope::AgentPrivate, "tombstoned", &draft), Err(CognitiveStoreError::Conflict(message))
        if message == "expected memory revision 2, found 1")
    );
    assert!(
        matches!(next_revision(/*current_revision*/ 1, /*expected_revision*/ 1,
        &CognitiveScope::AgentPrivate, "tombstoned", &draft), Err(CognitiveStoreError::Conflict(message))
        if message == "a tombstoned memory cannot be resurrected by correction")
    );
    assert!(
        matches!(next_revision(/*current_revision*/ i64::MAX, /*expected_revision*/ i64::MAX as u64,
        &CognitiveScope::AgentPrivate, "active", &draft), Err(CognitiveStoreError::Corrupt(message))
        if message == "memory revision overflow")
    );
    assert_eq!(
        next_revision(
            /*current_revision*/ 1,
            /*expected_revision*/ 1,
            &CognitiveScope::AgentPrivate,
            "tombstonedx",
            &draft
        )
        .expect("nonmatching original lifecycle"),
        2
    );
    let mut scoped = draft;
    scoped.scope = workspace.clone();
    assert!(
        matches!(next_revision(/*current_revision*/ i64::MAX, /*expected_revision*/ i64::MAX as u64,
        &workspace, "active", &scoped), Err(CognitiveStoreError::Corrupt(message))
        if message == "memory revision overflow")
    );
}

#[test]
fn native_scope_comparison_does_not_truncate_serde_constructed_digest() {
    let current_scope = CognitiveScope::WorkspacePrivate {
        workspace_sha256: Sha256Digest::parse("a".repeat(64)).expect("current scope"),
    };
    let mut draft = draft();
    let digest = format!("{}{}", "a".repeat(64), "x".repeat(1024 * 1024));
    draft.scope = CognitiveScope::WorkspacePrivate {
        workspace_sha256: serde_json::from_value(serde_json::json!(digest)).expect("draft scope"),
    };
    assert!(
        matches!(next_revision(/*current_revision*/ 1, /*expected_revision*/ 1,
        &current_scope, "active", &draft), Err(CognitiveStoreError::AccessDenied(message))
        if message == "memory scope cannot change across revisions")
    );
}
