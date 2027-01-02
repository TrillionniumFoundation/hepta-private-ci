use super::*;
use codex_hepta_cognitive_types::MemoryKind;
use codex_hepta_cognitive_types::RecordState;
use codex_hepta_types::Revision;

fn id(value: &str) -> StableId {
    let Ok(value) = StableId::new(value) else {
        panic!("test identifier must be valid");
    };
    value
}

fn revision() -> Revision {
    let Ok(value) = Revision::new(/*value*/ 1) else {
        panic!("test revision must be valid");
    };
    value
}

fn candidate(name: &str, snapshot: Digest32, score: i64) -> RetrievalCandidate {
    RetrievalCandidate {
        record: MemoryRecord {
            record_id: id(name),
            revision: revision(),
            kind: MemoryKind::Fact,
            content_digest: Digest32::of_bytes(name.as_bytes()),
            predecessor_digest: None,
            citations: Vec::new(),
            state: RecordState::Live,
        },
        snapshot_digest: snapshot,
        lexical_score: FixedQ32::from_raw(score),
        graph_score: FixedQ32::ZERO,
        freshness_score: FixedQ32::ZERO,
    }
}

#[test]
fn ranking_is_deterministic_and_explainable() {
    let snapshot = Digest32::of_bytes(b"snapshot");
    let request = RetrievalRequest {
        query_id: id("query:1"),
        query_digest: Digest32::of_bytes(b"query"),
        snapshot_digest: snapshot,
        maximum_results: 2,
        candidates: vec![
            candidate("memory:b", snapshot, /*score*/ 10),
            candidate("memory:a", snapshot, /*score*/ 10),
        ],
    };
    let Ok(receipt) = retrieve(request) else {
        panic!("retrieval must succeed");
    };
    assert_eq!(receipt.results[0].record_id, id("memory:a"));
    assert_eq!(
        receipt.results[0].lexical_score,
        FixedQ32::from_raw(/*raw*/ 10)
    );
    assert!(!receipt.authority.grants_any());
}

#[test]
fn stale_candidate_snapshot_is_rejected() {
    let snapshot = Digest32::of_bytes(b"snapshot");
    let request = RetrievalRequest {
        query_id: id("query:1"),
        query_digest: Digest32::of_bytes(b"query"),
        snapshot_digest: snapshot,
        maximum_results: 1,
        candidates: vec![candidate(
            "memory:a",
            Digest32::of_bytes(b"stale"),
            /*score*/ 10,
        )],
    };
    assert_eq!(
        retrieve(request),
        Err(Error::SnapshotMismatch("memory:a".to_string()))
    );
}

#[test]
fn result_count_is_bounded() {
    let snapshot = Digest32::of_bytes(b"snapshot");
    let request = RetrievalRequest {
        query_id: id("query:1"),
        query_digest: Digest32::of_bytes(b"query"),
        snapshot_digest: snapshot,
        maximum_results: 1,
        candidates: vec![
            candidate("memory:a", snapshot, /*score*/ 20),
            candidate("memory:b", snapshot, /*score*/ 10),
        ],
    };
    let Ok(receipt) = retrieve(request) else {
        panic!("retrieval must succeed");
    };
    assert_eq!(receipt.results.len(), 1);
    assert_eq!(receipt.omitted_count, 1);
}

#[test]
fn tombstone_candidates_are_rejected_before_result_truncation() {
    let snapshot = Digest32::of_bytes(b"snapshot");
    let mut tombstone = candidate("memory:deleted", snapshot, /*score*/ 10);
    tombstone.record.state = RecordState::Tombstone;
    let live = candidate("memory:live", snapshot, /*score*/ 20);

    // A low-ranked deletion must still invalidate the input when it would
    // fall outside the requested top-k. No partial receipt may hide it.
    for candidates in [
        vec![tombstone.clone()],
        vec![tombstone.clone(), live.clone()],
        vec![live, tombstone],
    ] {
        let request = RetrievalRequest {
            query_id: id("query:1"),
            query_digest: Digest32::of_bytes(b"query"),
            snapshot_digest: snapshot,
            maximum_results: 1,
            candidates,
        };
        assert_eq!(
            retrieve(request),
            Err(Error::TombstoneRecord("memory:deleted".to_string()))
        );
    }
}

#[test]
fn score_accumulation_preserves_signed_bounds_and_first_overflow() {
    let snapshot = Digest32::of_bytes(b"score-boundaries");
    let cases = [
        (0, 0, 0, Ok(0)),
        (i64::MAX, 0, 0, Ok(i64::MAX)),
        (i64::MIN, 0, 0, Ok(i64::MIN)),
        (i64::MIN, 1, i64::MAX, Ok(0)),
        (i64::MAX, -1, 1, Ok(i64::MAX)),
        (i64::MIN, 1, -1, Ok(i64::MIN)),
        (i64::MAX, 1, -1, Err(Error::Arithmetic)),
        (i64::MIN, -1, 1, Err(Error::Arithmetic)),
        (i64::MAX, -1, 2, Err(Error::Arithmetic)),
        (i64::MIN, 1, -2, Err(Error::Arithmetic)),
    ];
    for (lexical, graph, freshness, expected) in cases {
        let mut input = candidate("memory:bounds", snapshot, lexical);
        input.graph_score = FixedQ32::from_raw(graph);
        input.freshness_score = FixedQ32::from_raw(freshness);
        let record_digest = input.record.record_digest();
        let request = RetrievalRequest {
            query_id: id("query:bounds"),
            query_digest: Digest32::of_bytes(b"bounds"),
            snapshot_digest: snapshot,
            maximum_results: 1,
            candidates: vec![input],
        };
        match expected {
            Ok(raw) => {
                let receipt = retrieve(request)
                    .unwrap_or_else(|error| panic!("valid checked score: {error}"));
                assert_eq!(
                    receipt.results,
                    vec![RetrievalResult {
                        record_id: id("memory:bounds"),
                        record_digest,
                        total_score: FixedQ32::from_raw(raw),
                        lexical_score: FixedQ32::from_raw(lexical),
                        graph_score: FixedQ32::from_raw(graph),
                        freshness_score: FixedQ32::from_raw(freshness),
                    }]
                );
                assert_eq!(
                    (receipt.omitted_count, receipt.authority),
                    (0, AuthorityPosture::DENY_ALL)
                );
            }
            Err(error) => assert_eq!(retrieve(request), Err(error)),
        }
    }
}

#[test]
fn negative_score_ties_preserve_receipt_under_input_reversal() {
    let snapshot = Digest32::of_bytes(b"signed-order");
    let mut request = RetrievalRequest {
        query_id: id("query:order"),
        query_digest: Digest32::of_bytes(b"order"),
        snapshot_digest: snapshot,
        maximum_results: 3,
        candidates: vec![
            candidate("memory:c", snapshot, /*score*/ -1),
            candidate("memory:low", snapshot, i64::MIN),
            candidate("memory:b", snapshot, /*score*/ -1),
            candidate("memory:high", snapshot, i64::MAX),
            candidate("memory:a", snapshot, /*score*/ -1),
        ],
    };
    let forward =
        retrieve(request.clone()).unwrap_or_else(|error| panic!("valid signed ordering: {error}"));
    request.candidates.reverse();
    let reverse =
        retrieve(request).unwrap_or_else(|error| panic!("valid reversed ordering: {error}"));
    assert_eq!(forward, reverse);
    assert_eq!(
        forward
            .results
            .iter()
            .map(|row| (row.record_id.as_str(), row.total_score.raw()))
            .collect::<Vec<_>>(),
        vec![
            ("memory:high", i64::MAX),
            ("memory:a", -1),
            ("memory:b", -1)
        ]
    );
    assert_eq!(forward.omitted_count, 2);
}

#[test]
fn validation_and_arithmetic_errors_keep_their_pre_truncation_order() {
    let snapshot = Digest32::of_bytes(b"validation-order");
    let mut overflow = candidate("memory:overflow", snapshot, i64::MAX);
    overflow.graph_score = FixedQ32::from_raw(/*raw*/ 1);
    let mut stale = overflow.clone();
    stale.snapshot_digest = Digest32::of_bytes(b"stale");
    let mut deleted = overflow.clone();
    deleted.record.state = RecordState::Tombstone;
    let duplicate = candidate("memory:overflow", snapshot, /*score*/ 0);
    let mut omitted_overflow = candidate("memory:low", snapshot, i64::MIN);
    omitted_overflow.graph_score = FixedQ32::from_raw(/*raw*/ -1);
    let cases = [
        (
            vec![stale],
            Error::SnapshotMismatch("memory:overflow".to_string()),
        ),
        (
            vec![deleted],
            Error::TombstoneRecord("memory:overflow".to_string()),
        ),
        (
            vec![duplicate, overflow],
            Error::DuplicateRecord("memory:overflow".to_string()),
        ),
        (
            vec![
                candidate("memory:high", snapshot, i64::MAX),
                omitted_overflow,
            ],
            Error::Arithmetic,
        ),
    ];
    for (candidates, expected) in cases {
        let request = RetrievalRequest {
            query_id: id("query:errors"),
            query_digest: Digest32::of_bytes(b"errors"),
            snapshot_digest: snapshot,
            maximum_results: 1,
            candidates,
        };
        assert_eq!(retrieve(request), Err(expected));
    }
}
