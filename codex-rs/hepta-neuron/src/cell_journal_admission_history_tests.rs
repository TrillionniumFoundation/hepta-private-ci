use super::*;
use pretty_assertions::assert_eq;

struct FeatureEncoder;

impl CellInputEncoderV1 for FeatureEncoder {
    fn encode(
        &self,
        request: &CellEncodingRequestV1<'_>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        let first = i64::from(request.observation.first().copied().unwrap_or(0));
        Ok(CellEncodedInputV1 {
            encoder_digest: request.encoder_digest,
            feature_vector_q24: vec![first * 1024, -first * 2048],
            consumed_bytes: request.observation.len(),
            truncated_bytes: 0,
        })
    }
}

fn commit_admitted<W: AnchorWitnessStore>(
    journal: &mut CellOwnerJournalV1<W>,
    input: CellStepInputV1,
) -> (CellHistoricalCheckpointQueryV1, CellHistoricalAdmissionV1) {
    let now = input.monotonic_micros;
    let scope = input.scope.clone();
    let prepared = checked(prepare_cell_step(
        &definition(),
        journal,
        &FeatureEncoder,
        input,
        now,
    ));
    let inferred = checked(infer_cell(
        prepared,
        journal,
        &mut Model {
            calls: 0,
            latency: 20,
        },
        now + 1,
    ));
    let admission_at_commit = checked(
        checked(journal.pending_inference(&scope)).ok_or("original persisted admission"),
    );
    let proposed = checked(decide_cell(inferred, now + 2));
    let receipt = checked(commit_cell_step(journal, proposed, now + 3));
    let (query, checkpoint) = capture(journal, &receipt);
    (
        query,
        CellHistoricalAdmissionV1 {
            checkpoint,
            admission_at_commit,
        },
    )
}

#[test]
fn exact_admissions_survive_commit_reset_later_pending_and_cold_reopen() {
    let fixture = Fixture::new();
    let mut journal = fixture.open();
    let (first_query, first) = commit_admitted(&mut journal, input("run1"));
    let mut other = input("run2");
    other.observation = b"different features".to_vec();
    let (other_query, other) = commit_admitted(&mut journal, other);
    let mut next = input("run1");
    next.operation_id = id("next");
    next.monotonic_micros = 20;
    next.observation = b"new features".to_vec();
    let (next_query, next) = commit_admitted(&mut journal, next);
    assert_ne!(
        first.admission_at_commit.model_request.feature_vector_q24,
        next.admission_at_commit.model_request.feature_vector_q24
    );
    assert!(first.admission_at_commit.host_queue_age_micros.is_some());
    checked(journal.reset_at_frontier(
        &scope("run1"),
        d("replacement-source"),
        /*writer_epoch*/ 2,
    ));
    let mut later = input("run1");
    later.operation_id = id("after-reset");
    later.monotonic_micros = 30;
    later.source_frontier = d("replacement-source");
    let pending = proposal(&mut journal, later);
    let queries = [other_query, next_query, first_query];
    let expected = CellWitnessedAdmissionHistoryV1 {
        journal_header_digest: Digest32::of_bytes(&journal.header),
        observed_current_head: checked(journal.head.ok_or("current head")),
        admissions: vec![other, next, first],
    };
    checked(journal.file.seek(SeekFrom::Start(7)));
    let before = (
        journal_bytes(&mut journal),
        checked(journal.witness.current()),
        checked(journal.snapshot(&scope("run1"))),
        checked(journal.pending_inference(&scope("run1"))),
        checked(journal.file.stream_position()),
    );
    assert_eq!(checked(journal.witnessed_admission_history(&queries)), expected);
    assert_eq!(
        (
            journal_bytes(&mut journal),
            checked(journal.witness.current()),
            checked(journal.snapshot(&scope("run1"))),
            checked(journal.pending_inference(&scope("run1"))),
            checked(journal.file.stream_position()),
        ),
        before
    );
    drop(journal);
    let mut reopened = fixture.open();
    assert_eq!(checked(reopened.witnessed_admission_history(&queries)), expected);
    checked(commit_cell_step(
        &mut reopened,
        pending,
        /*now_micros*/ 41,
    ));
}

#[test]
fn admission_queries_require_exact_commit_identity_without_fencing_valid_owner() {
    let fixture = Fixture::new();
    let mut journal = fixture.open();
    let (query, expected) = commit_admitted(&mut journal, input("run1"));
    let mut cases = Vec::new();
    let mut changed = query.clone();
    changed.semantic_request_digest = d("wrong-semantics");
    cases.push(changed);
    let mut changed = query.clone();
    changed.operation_id = id("wrong-operation");
    cases.push(changed);
    let mut changed = query.clone();
    changed.commit_frame_anchor.checkpoint_digest = d("wrong-commit");
    cases.push(changed);
    checked(journal.file.seek(SeekFrom::Start(9)));
    let before = (journal_bytes(&mut journal), checked(journal.witness.current()));
    for changed in cases {
        assert_eq!(
            journal.witnessed_admission_history(&[changed]),
            Err(CellExecutionError::OperationConflict)
        );
        assert!(journal.healthy);
        assert_eq!(checked(journal.file.stream_position()), 9);
    }
    for queries in [Vec::new(), vec![query.clone(); 65]] {
        assert_eq!(
            journal.witnessed_admission_history(&queries),
            Err(CellExecutionError::CapacityExceeded)
        );
    }
    assert_eq!(
        checked(journal.witnessed_admission_history(&[query])).admissions,
        vec![expected]
    );
    assert_eq!(
        (journal_bytes(&mut journal), checked(journal.witness.current())),
        before
    );
}

#[test]
fn admission_read_validates_suffix_and_never_repairs_corruption() {
    let fixture = Fixture::new();
    let mut journal = fixture.open();
    let (query, _) = commit_admitted(&mut journal, input("run1"));
    commit_admitted(&mut journal, input("run2"));
    let mut bytes = journal_bytes(&mut journal);
    let last = bytes.len() - 1;
    bytes[last] ^= 1;
    checked(journal.file.seek(SeekFrom::Start(last as u64)));
    checked(journal.file.write_all(&bytes[last..]));
    checked(journal.file.seek(SeekFrom::Start(9)));
    let witness = checked(journal.witness.current());
    assert_eq!(
        journal.witnessed_admission_history(&[query]),
        Err(CellExecutionError::JournalCorrupt)
    );
    assert!(!journal.healthy);
    assert_eq!(checked(journal.file.stream_position()), 9);
    assert_eq!(journal_bytes(&mut journal), bytes);
    assert_eq!(checked(journal.witness.current()), witness);
}
