use super::*;
use pretty_assertions::assert_eq;
use std::fs;
use std::io::Seek;
use std::io::SeekFrom;
use std::slice;

fn capture_typed<K: CellKernelV1>(
    journal: &CellOwnerJournalV1<FileAnchorWitnessStore, K>,
    receipt: &CellDecisionReceiptV1,
) -> (
    CellHistoricalCheckpointQueryV1,
    CellHistoricalCheckpointV1<K>,
) {
    let current = checked(journal.witnessed_checkpoint(
        &receipt.scope,
        &receipt.operation_id,
        receipt.semantic_request_digest,
    ));
    (
        CellHistoricalCheckpointQueryV1 {
            commit_frame_anchor: current.shared_frame_anchor,
            scope: receipt.scope.clone(),
            operation_id: receipt.operation_id.clone(),
            semantic_request_digest: receipt.semantic_request_digest,
        },
        CellHistoricalCheckpointV1 {
            commit_frame_anchor: current.shared_frame_anchor,
            partition_snapshot: current.partition_snapshot,
            receipt: current.receipt,
        },
    )
}

fn assert_history_is_read_only<K: CellKernelV1>(
    fixture: &Fixture,
    file_name: &str,
    journal: &mut CellOwnerJournalV1<FileAnchorWitnessStore, K>,
    queries: &[CellHistoricalCheckpointQueryV1],
    checkpoints: &[CellHistoricalCheckpointV1<K>],
) {
    checked(journal.file.seek(SeekFrom::Start(7)));
    let observe = |owner: &mut CellOwnerJournalV1<FileAnchorWitnessStore, K>| {
        (
            if cfg!(windows) {
                checked(crate::journal_lock::snapshot_bytes(&mut owner.file))
            } else {
                checked(fs::read(fixture.0.join(file_name)))
            },
            if cfg!(windows) {
                checked(owner.witness.snapshot_bytes())
            } else {
                checked(fs::read(fixture.0.join("witness")))
            },
            checked(owner.witness.current()),
            checked(owner.file.stream_position()),
            queries
                .iter()
                .map(|query| {
                    (
                        checked(owner.snapshot(&query.scope)),
                        checked(owner.pending_inference(&query.scope)),
                    )
                })
                .collect::<Vec<_>>(),
        )
    };
    let before = observe(journal);
    let expected = CellWitnessedHistoryV1 {
        journal_header_digest: Digest32::of_bytes(&journal.header),
        observed_current_head: checked(journal.head.ok_or("current head")),
        checkpoints: checkpoints.to_vec(),
    };
    assert_eq!(checked(journal.witnessed_history(queries)), expected);
    assert_eq!(observe(journal), before);
}

#[test]
fn v2_history_retains_fractional_state_across_updates_reset_pending_and_reopen() {
    let fixture = Fixture::new();
    let definition = definition_v2();
    let encoder = TraceEncoderV2(Cell::new(/*value*/ 0));
    let mut model = RecordedModel::default();
    let mut journal = checked(open_typed(&fixture, definition.clone()));
    commit(
        &mut journal,
        &definition,
        &encoder,
        &mut model,
        request("initial", /*time*/ 10, /*observation*/ 0),
    );
    let fractional = commit(
        &mut journal,
        &definition,
        &encoder,
        &mut model,
        request("fractional", /*time*/ 20, /*observation*/ 1),
    );
    let (query, historical) = capture_typed(&journal, &fractional);
    let state = checked(
        historical
            .partition_snapshot
            .checkpoint
            .as_ref()
            .ok_or("state"),
    );
    assert!(state.trace_q61()[0] > 0);
    assert_ne!(state.trace_q61()[0] % (1_i128 << 37), 0);
    assert_eq!(state.trace_q24().collect::<Vec<_>>(), vec![0, 0]);

    commit(
        &mut journal,
        &definition,
        &encoder,
        &mut model,
        request("later", /*time*/ 8212, /*observation*/ 1),
    );
    assert_ne!(
        checked(journal.snapshot(&query.scope)),
        historical.partition_snapshot
    );
    assert_eq!(
        journal.witnessed_checkpoint(
            &query.scope,
            &query.operation_id,
            query.semantic_request_digest,
        ),
        Err(CellExecutionError::CommitConflict)
    );
    assert_history_is_read_only(
        &fixture,
        JOURNAL_FILE,
        &mut journal,
        slice::from_ref(&query),
        slice::from_ref(&historical),
    );
    assert_eq!((model.calls, model.reads, encoder.0.get()), (3, 0, 3));

    checked(journal.reset_at_frontier(
        &query.scope,
        d("replacement-source"),
        /*writer_epoch*/ 2,
    ));
    let reset = checked(journal.snapshot(&query.scope));
    assert_eq!(reset.checkpoint, None);
    assert_eq!(
        journal.witnessed_checkpoint(
            &query.scope,
            &query.operation_id,
            query.semantic_request_digest,
        ),
        Err(CellExecutionError::CommitConflict)
    );
    let mut input = request("after-reset", /*time*/ 8222, /*observation*/ 2);
    input.source_frontier = d("replacement-source");
    let prepared = checked(prepare_cell_step(
        &definition,
        &journal,
        &encoder,
        input,
        /*now_micros*/ 8222,
    ));
    let inferred = checked(infer_cell(
        prepared,
        &mut journal,
        &mut model,
        /*now_micros*/ 8223,
    ));
    let pending = checked(decide_cell(inferred, /*now_micros*/ 8224));
    assert_history_is_read_only(
        &fixture,
        JOURNAL_FILE,
        &mut journal,
        slice::from_ref(&query),
        slice::from_ref(&historical),
    );
    drop(journal);
    let mut journal = checked(open_typed(&fixture, definition));
    assert_eq!(checked(journal.snapshot(&query.scope)), reset);
    assert_eq!(
        journal.witnessed_checkpoint(
            &query.scope,
            &query.operation_id,
            query.semantic_request_digest,
        ),
        Err(CellExecutionError::InferencePending)
    );
    assert_history_is_read_only(
        &fixture,
        JOURNAL_FILE,
        &mut journal,
        slice::from_ref(&query),
        slice::from_ref(&historical),
    );
    let committed = checked(commit_cell_step(
        &mut journal,
        pending,
        /*now_micros*/ 8225,
    ));
    let (latest_query, latest) = capture_typed(&journal, &committed);
    assert_ne!(latest.partition_snapshot, historical.partition_snapshot);
    assert_eq!(
        journal.witnessed_checkpoint(
            &query.scope,
            &query.operation_id,
            query.semantic_request_digest,
        ),
        Err(CellExecutionError::CommitConflict)
    );
    assert_history_is_read_only(
        &fixture,
        JOURNAL_FILE,
        &mut journal,
        &[latest_query, query],
        &[latest, historical],
    );
    assert_eq!((model.calls, model.reads, encoder.0.get()), (4, 0, 4));
}

#[test]
fn mixed_history_keeps_sparse_v1_and_v2_kinds_after_later_commits_and_reopen() {
    let fixture = Fixture::new();
    let table = version_table();
    let encoders = VersionEncoders {
        v1: TraceEncoder(Cell::new(/*value*/ 0)),
        v2: TraceEncoderV2(Cell::new(/*value*/ 0)),
    };
    let mut model = VersionControl {
        trace: RecordedModel::default(),
        sparse: RecordedControl::new(),
    };
    let mut journal = open_versions(&fixture, table.clone());
    let mut queries = Vec::new();
    let mut expected = Vec::new();
    for (time, observation) in [(10, 0), (20, 1)] {
        for (index, spec) in table.iter().enumerate() {
            let receipt = commit(
                &mut journal,
                &spec.definition,
                &encoders,
                &mut model,
                version_input(index, &spec.scope, time, observation),
            );
            if time == 20 {
                let (query, state) = capture_typed(&journal, &receipt);
                queries.push(query);
                expected.push(state);
            }
        }
    }
    assert!(matches!(
        &expected[0].partition_snapshot.checkpoint,
        Some(CellMixedCheckpointV1::Temporal(_))
    ));
    assert!(matches!(
        &expected[2].partition_snapshot.checkpoint,
        Some(CellMixedCheckpointV1::Sparse(_))
    ));
    let Some(CellMixedCheckpointV1::TemporalV2(state)) = &expected[1].partition_snapshot.checkpoint
    else {
        panic!("missing fractional V2 checkpoint");
    };
    assert_ne!(state.trace_q61()[0] % (1_i128 << 37), 0);
    assert_eq!(state.trace_q24().collect::<Vec<_>>(), vec![0, 0]);
    // Read order must follow the query order, not partition or frame order.
    queries.reverse();
    expected.reverse();
    for (index, spec) in table.iter().enumerate() {
        commit(
            &mut journal,
            &spec.definition,
            &encoders,
            &mut model,
            version_input(
                index,
                &spec.scope,
                /*time*/ 8212,
                /*observation*/ 1,
            ),
        );
    }
    let current: Vec<_> = queries
        .iter()
        .map(|query| checked(journal.snapshot(&query.scope)))
        .collect();
    for (snapshot, old) in current.iter().zip(&expected) {
        assert_ne!(snapshot, &old.partition_snapshot);
    }
    assert_history_is_read_only(
        &fixture,
        "mixed-versions",
        &mut journal,
        &queries,
        &expected,
    );
    drop(journal);
    let mut journal = open_versions(&fixture, table);
    assert_eq!(
        queries
            .iter()
            .map(|query| checked(journal.snapshot(&query.scope)))
            .collect::<Vec<_>>(),
        current
    );
    assert_history_is_read_only(
        &fixture,
        "mixed-versions",
        &mut journal,
        &queries,
        &expected,
    );
    assert_eq!(
        (
            model.trace.calls,
            model.trace.reads,
            model.sparse.executions,
            model.sparse.reads,
            encoders.v1.0.get(),
            encoders.v2.0.get(),
        ),
        (6, 0, 3, 0, 3, 3)
    );
}
