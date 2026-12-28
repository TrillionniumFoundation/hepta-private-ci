use std::cell::Cell;

use codex_hepta_contracts::Sha256Digest;
use pretty_assertions::assert_eq;

use super::*;
use crate::LedgerSourceKind;
use crate::MemoryRevisionId;
use crate::MemoryRevisionRecord;
use crate::ProjectionGeneration;
use crate::SourceEventId;
use crate::SourceRevisionId;
use crate::StableMemoryId;
use crate::cognitive_retrieval::SourceCitationRecord;
use crate::cognitive_retrieval::binding_from_explanation;

fn explanation() -> MemoryExplanation {
    let citations = (0..3)
        .map(|index| SourceCitationRecord {
            id: SourceRevisionId {
                source_id: SourceEventId::parse(format!("source:v1:{index:064x}")).unwrap(),
                revision: 1,
            },
            scope: CognitiveScope::AgentPrivate,
            kind: LedgerSourceKind::UserMessage,
            content: vec![1],
            content_sha256: Sha256Digest::for_bytes(&[1]),
            observed_at_unix_seconds: 0,
        })
        .collect::<Vec<_>>();
    MemoryExplanation {
        memory: MemoryRevisionRecord {
            id: MemoryRevisionId {
                memory_id: StableMemoryId::parse(format!("memory:v2:{}", "a".repeat(64))).unwrap(),
                revision: 1,
            },
            scope: CognitiveScope::AgentPrivate,
            content: String::new(),
            content_sha256: Sha256Digest::for_bytes(b""),
            verification: MemoryVerification::Verified,
            lifecycle: MemoryLifecycleState::Active,
            valid_from_unix_seconds: i64::MIN,
            valid_to_unix_seconds: None,
            supersedes_revision: None,
            citations: citations.iter().map(|source| source.id.clone()).collect(),
        },
        citations,
        kg_projection_generation: Some(ProjectionGeneration(7)),
        kg_projection_generation_sha256: Some(Sha256Digest::for_bytes(b"generation")),
    }
}

#[test]
fn exact_original_values_remain_current_at_signed_extremes() {
    let current = explanation();
    let binding = binding_from_explanation(&current);
    for now in [i64::MIN, -1, 0, i64::MAX] {
        assert_eq!(revalidate(&current, &binding, now).unwrap(), None);
    }
}

#[test]
fn late_citation_identity_drift_overrides_early_source_hash() {
    let current = explanation();
    let mut binding = binding_from_explanation(&current);
    binding.citations[0].content_sha256 = Sha256Digest::for_bytes(b"drift");
    binding.citations[2].id.revision += 1;
    assert_eq!(
        revalidate(&current, &binding, 0).unwrap(),
        Some(RevalidationDrift::CitationSet)
    );
}

#[test]
fn duplicate_rows_and_order_keep_their_original_meaning() {
    let mut current = explanation();
    current.citations[1] = current.citations[0].clone();
    let mut binding = binding_from_explanation(&current);
    assert_eq!(revalidate(&current, &binding, 0).unwrap(), None);
    binding.citations[1].content_sha256 = Sha256Digest::for_bytes(b"second duplicate");
    assert_eq!(
        revalidate(&current, &binding, 0).unwrap(),
        Some(RevalidationDrift::SourceHash)
    );
    binding.citations.swap(0, 2);
    assert_eq!(
        revalidate(&current, &binding, 0).unwrap(),
        Some(RevalidationDrift::CitationSet)
    );
}

#[test]
fn unbounded_reason_uses_complete_original_bytes() {
    let mut current = explanation();
    current.memory.lifecycle = MemoryLifecycleState::Tombstoned {
        reason: "亡".repeat(350_000),
    };
    let mut binding = binding_from_explanation(&current);
    assert_eq!(
        revalidate(&current, &binding, 0).unwrap(),
        Some(RevalidationDrift::NotEligible)
    );
    if let MemoryLifecycleState::Tombstoned { reason } = &mut binding.lifecycle {
        reason.push('別');
    }
    assert_eq!(
        revalidate(&current, &binding, 0).unwrap(),
        Some(RevalidationDrift::Lifecycle)
    );
}

#[test]
fn optional_zero_validity_and_last_eligibility_remain_distinct() {
    let mut current = explanation();
    current.memory.valid_to_unix_seconds = Some(0);
    let mut binding = binding_from_explanation(&current);
    assert_eq!(revalidate(&current, &binding, -1).unwrap(), None);
    assert_eq!(
        revalidate(&current, &binding, 0).unwrap(),
        Some(RevalidationDrift::NotEligible)
    );
    binding.kg_projection_generation = None;
    assert_eq!(
        revalidate(&current, &binding, 0).unwrap(),
        Some(RevalidationDrift::KgProjectionGeneration)
    );
    binding.valid_to_unix_seconds = None;
    assert_eq!(
        revalidate(&current, &binding, 0).unwrap(),
        Some(RevalidationDrift::Validity)
    );
}

#[test]
fn native_failure_is_returned_without_fallback_or_replay() {
    let current = explanation();
    let binding = binding_from_explanation(&current);
    let calls = Cell::new(0);
    let error = revalidate_with(&current, &binding, 0, |source, output, workspace| {
        calls.set(calls.get() + 1);
        if calls.get() == 2 {
            return Err(NativeAbiError::InvalidRequest);
        }
        codex_utils_hia_native::cognitive_revalidation(source, output, workspace)
    })
    .unwrap_err();
    assert!(matches!(error, CognitiveStoreError::NativeBoundary(_)));
    assert_eq!(calls.get(), 2);
}

#[test]
fn malformed_reply_envelopes_fail_at_the_first_call() {
    let current = explanation();
    let binding = binding_from_explanation(&current);
    for variant in 0..7 {
        let calls = Cell::new(0);
        let error = revalidate_with(&current, &binding, 0, |source, output, _| {
            calls.set(calls.get() + 1);
            for (offset, value) in [(0, 1), (8, word(source, 8)), (16, 0), (24, 0)] {
                put_word(output, offset, value);
            }
            match variant {
                1 => put_word(output, 0, 0),
                2 => put_word(output, 8, 5),
                3 => put_word(output, 16, 1),
                4 => put_word(output, 16, 11),
                5 => put_word(output, 24, 1),
                6 => output.fill(0xa5),
                _ => {}
            }
            Ok(if variant == 0 { 31 } else { 32 })
        })
        .unwrap_err();
        assert!(matches!(error, CognitiveStoreError::NativeBoundary(_)));
        assert_eq!(calls.get(), 1);
    }
}
