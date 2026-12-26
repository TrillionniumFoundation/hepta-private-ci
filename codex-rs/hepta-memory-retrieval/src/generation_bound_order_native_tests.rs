//! These tests exercise the real host encoder, validator and reordering code.
//! Replies are explicit protocol fixtures; they do not execute a native kernel.

use super::*;
use crate::generation_bound::RetrievalChannelV1;
use codex_hepta_cognitive_types::Citation;
use codex_hepta_cognitive_types::MemoryKind;
use codex_hepta_cognitive_types::MemoryRecord;
use codex_hepta_cognitive_types::RecordState;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::Revision;
use codex_hepta_types::StableId;

fn entry(identity: &str, revision: u64, score: i64) -> CandidateUnionEntryV1 {
    let record_id =
        StableId::new(identity).unwrap_or_else(|error| panic!("valid fixture identity: {error}"));
    CandidateUnionEntryV1 {
        record: MemoryRecord {
            record_id: record_id.clone(),
            revision: Revision::new(revision)
                .unwrap_or_else(|error| panic!("valid fixture revision: {error}")),
            kind: MemoryKind::Fact,
            content_digest: Digest32::of_bytes(identity.as_bytes()),
            predecessor_digest: None,
            citations: vec![Citation {
                source_id: record_id,
                source_digest: Digest32::of_bytes(b"source"),
            }],
            state: RecordState::Live,
        },
        channels: vec![RetrievalChannelV1::Lexical],
        weighted_score: FixedQ32::from_raw(score),
        maximum_ood: ProbabilityQ32::from_raw(/*raw*/ 0)
            .unwrap_or_else(|error| panic!("valid fixture probability: {error}")),
        support_digests: vec![Digest32::of_bytes(b"support")],
        contradiction_evidence: Vec::new(),
    }
}

fn reply(indices: &[u64]) -> Vec<u8> {
    let mut bytes = Vec::new();
    bytes.extend_from_slice(&1_u64.to_le_bytes());
    bytes.extend_from_slice(&(indices.len() as u64).to_le_bytes());
    for index in indices {
        bytes.extend_from_slice(&index.to_le_bytes());
    }
    bytes
}

#[test]
fn codec_encodes_exact_scores_and_reorders_a_three_cycle() -> Result<(), RecallErrorV1> {
    let mut entries = vec![
        entry("a", /*revision*/ 1, /*score*/ 1),
        entry("b", /*revision*/ 1, /*score*/ 0),
        entry("c", /*revision*/ 1, /*score*/ 2),
    ];
    let expected = vec![entries[2].clone(), entries[0].clone(), entries[1].clone()];
    let expected_source = [1_u64, 3, 1, 0, 2]
        .into_iter()
        .flat_map(u64::to_le_bytes)
        .collect::<Vec<_>>();
    let fixture = reply(&[2, 0, 1]);
    order_with(&mut entries, |source, output, workspace| {
        assert_eq!(source, expected_source);
        assert_eq!(workspace.len(), 24);
        assert_eq!(output.len(), fixture.len());
        output.copy_from_slice(&fixture);
        Ok(fixture.len() as u32)
    })?;
    assert_eq!(entries, expected);
    Ok(())
}

#[test]
fn codec_covers_empty_and_all_512_tied_entries() -> Result<(), RecallErrorV1> {
    let mut empty = Vec::new();
    let empty_reply = reply(&[]);
    order_with(&mut empty, |source, output, workspace| {
        assert_eq!(source, empty_reply);
        assert!(workspace.is_empty());
        output.copy_from_slice(&empty_reply);
        Ok(empty_reply.len() as u32)
    })?;
    assert_eq!(empty, Vec::<CandidateUnionEntryV1>::new());

    let mut entries = (0..MAX_GENERATION_BOUND_CANDIDATES)
        .map(|index| {
            entry(
                &format!("memory:{index:03}"),
                /*revision*/ 1,
                FixedQ32::ONE.raw(),
            )
        })
        .collect::<Vec<_>>();
    let expected = entries.clone();
    let indices = (0..MAX_GENERATION_BOUND_CANDIDATES as u64).collect::<Vec<_>>();
    let fixture = reply(&indices);
    order_with(&mut entries, |source, output, workspace| {
        assert_eq!(source.len(), 4112);
        assert_eq!(word(source, /*offset*/ 8), 512);
        for score in source[HEADER_BYTES..].chunks_exact(WORD_BYTES) {
            assert_eq!(score, FixedQ32::ONE.raw().to_le_bytes());
        }
        assert_eq!(workspace.len(), 4096);
        output.copy_from_slice(&fixture);
        Ok(fixture.len() as u32)
    })?;
    assert_eq!(entries, expected);
    Ok(())
}

#[test]
fn codec_rejects_late_invalid_replies_without_mutating_any_entry() {
    let original = vec![
        entry("a", /*revision*/ 1, /*score*/ 1),
        entry("b", /*revision*/ 1, /*score*/ 0),
        entry("c", /*revision*/ 1, /*score*/ 2),
        entry("d", /*revision*/ 1, /*score*/ 3),
    ];
    let valid = reply(&[3, 2, 0, 1]);
    let mut wrong_version = valid.clone();
    wrong_version[..8].copy_from_slice(&2_u64.to_le_bytes());
    let mut wrong_count = valid.clone();
    wrong_count[8..16].copy_from_slice(&3_u64.to_le_bytes());
    for (fixture, written) in [
        (reply(&[3, 2, 0, 0]), valid.len() as u32),
        (reply(&[3, 2, 0, 4]), valid.len() as u32),
        (reply(&[3, 2, 0, u64::MAX]), valid.len() as u32),
        (reply(&[3, 2, 1, 0]), valid.len() as u32),
        (wrong_version, valid.len() as u32),
        (wrong_count, valid.len() as u32),
        (valid.clone(), (valid.len() - WORD_BYTES) as u32),
        (valid.clone(), (valid.len() + WORD_BYTES) as u32),
    ] {
        let mut entries = original.clone();
        let result = order_with(&mut entries, |_, output, _| {
            output.copy_from_slice(&fixture);
            Ok(written)
        });
        assert_eq!(result, Err(RecallErrorV1::NativeBoundary));
        assert_eq!(entries, original);
    }
    for failure in [RecallErrorV1::Arithmetic, RecallErrorV1::NativeBoundary] {
        let mut entries = original.clone();
        assert_eq!(
            order_with(&mut entries, |_, _, _| Err(failure.clone())),
            Err(failure)
        );
        assert_eq!(entries, original);
    }
}

#[test]
fn codec_rejects_late_tie_reversal_and_noncanonical_input() {
    let original = vec![
        entry("a", /*revision*/ 1, /*score*/ 1),
        entry("a", /*revision*/ 2, /*score*/ 1),
        entry("b", /*revision*/ 1, /*score*/ 1),
        entry("c", /*revision*/ 1, /*score*/ 1),
    ];
    let mut entries = original.clone();
    let fixture = reply(&[0, 1, 3, 2]);
    assert_eq!(
        order_with(&mut entries, |_, output, _| {
            output.copy_from_slice(&fixture);
            Ok(fixture.len() as u32)
        }),
        Err(RecallErrorV1::NativeBoundary)
    );
    assert_eq!(entries, original);

    let over_limit = (0..=MAX_GENERATION_BOUND_CANDIDATES)
        .map(|index| {
            entry(
                &format!("memory:{index:03}"),
                /*revision*/ 1,
                /*score*/ 1,
            )
        })
        .collect::<Vec<_>>();
    for mut entries in [
        vec![original[1].clone(), original[0].clone()],
        vec![original[0].clone(), original[0].clone()],
        over_limit,
    ] {
        let before = entries.clone();
        let mut called = false;
        assert_eq!(
            order_with(&mut entries, |_, _, _| {
                called = true;
                Err(RecallErrorV1::Arithmetic)
            }),
            Err(RecallErrorV1::Arithmetic)
        );
        assert!(!called);
        assert_eq!(entries, before);
    }
}

#[test]
fn shared_codec_encodes_complete_signed_scores_once_and_preserves_payloads()
-> Result<(), RecallErrorV1> {
    let mut rows = vec![
        (
            entry("z", /*revision*/ 2, /*score*/ 0),
            FixedQ32::from_raw(i64::MIN),
        ),
        (
            entry("b", /*revision*/ 1, /*score*/ 1),
            FixedQ32::from_raw(i64::MAX),
        ),
        (
            entry("m", /*revision*/ 1, /*score*/ 2),
            FixedQ32::from_raw(/*raw*/ -1),
        ),
        (entry("a", /*revision*/ 2, /*score*/ 3), FixedQ32::ZERO),
        (
            entry("a", /*revision*/ 1, /*score*/ 4),
            FixedQ32::from_raw(i64::MAX),
        ),
    ];
    let expected = [1, 4, 3, 2, 0]
        .into_iter()
        .map(|index| rows[index].clone())
        .collect::<Vec<_>>();
    let mut expected_source = [1_u64, 5]
        .into_iter()
        .flat_map(u64::to_le_bytes)
        .collect::<Vec<_>>();
    for score in [i64::MIN, i64::MAX, -1, 0, i64::MAX] {
        expected_source.extend_from_slice(&score.to_le_bytes());
    }
    let fixture = reply(&[1, 4, 3, 2, 0]);
    let reads = std::cell::Cell::new(/*value*/ 0_usize);
    order_admitted_scores_with(
        &mut rows,
        |(_, activation)| {
            reads.set(reads.get() + 1);
            activation.raw()
        },
        |source, output, workspace| {
            assert_eq!(source, expected_source);
            assert_eq!(workspace.len(), 40);
            output.copy_from_slice(&fixture);
            Ok(fixture.len() as u32)
        },
    )?;
    assert_eq!(reads.get(), 5);
    assert_eq!(rows, expected);
    Ok(())
}

#[test]
fn shared_codec_refuses_late_reply_errors_without_changing_any_payload() {
    let original = vec![
        (
            entry("z", /*revision*/ 2, /*score*/ 0),
            FixedQ32::from_raw(/*raw*/ 1),
        ),
        (entry("b", /*revision*/ 1, /*score*/ 1), FixedQ32::ZERO),
        (
            entry("m", /*revision*/ 1, /*score*/ 2),
            FixedQ32::from_raw(/*raw*/ 2),
        ),
        (
            entry("a", /*revision*/ 1, /*score*/ 3),
            FixedQ32::from_raw(/*raw*/ 3),
        ),
    ];
    for fixture in [
        reply(&[3, 2, 0, 0]),
        reply(&[3, 2, 0, 4]),
        reply(&[3, 2, 1, 0]),
    ] {
        let mut rows = original.clone();
        let reads = std::cell::Cell::new(/*value*/ 0_usize);
        let result = order_admitted_scores_with(
            &mut rows,
            |(_, activation)| {
                reads.set(reads.get() + 1);
                activation.raw()
            },
            |_, output, _| {
                output.copy_from_slice(&fixture);
                Ok(fixture.len() as u32)
            },
        );
        assert_eq!(result, Err(RecallErrorV1::NativeBoundary));
        assert_eq!(reads.get(), original.len());
        assert_eq!(rows, original);
    }
    for failure in [RecallErrorV1::Arithmetic, RecallErrorV1::NativeBoundary] {
        let mut rows = original.clone();
        assert_eq!(
            order_admitted_scores_with(
                &mut rows,
                |row| row.1.raw(),
                |_, _, _| Err(failure.clone())
            ),
            Err(failure)
        );
        assert_eq!(rows, original);
    }

    let mut over_limit = vec![original[0].clone(); MAX_GENERATION_BOUND_CANDIDATES + 1];
    let before = over_limit.clone();
    let reads = std::cell::Cell::new(/*value*/ 0_usize);
    let mut called = false;
    assert_eq!(
        order_admitted_scores_with(
            &mut over_limit,
            |row| {
                reads.set(reads.get() + 1);
                row.1.raw()
            },
            |_, _, _| {
                called = true;
                Err(RecallErrorV1::Arithmetic)
            },
        ),
        Err(RecallErrorV1::Arithmetic)
    );
    assert!(!called);
    assert_eq!(reads.get(), 0);
    assert_eq!(over_limit, before);
}
