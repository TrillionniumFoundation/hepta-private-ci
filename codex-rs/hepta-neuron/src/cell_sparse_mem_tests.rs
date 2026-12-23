//! Same-owner current readsets. All model/native outputs here are fixtures.
use super::*;
use pretty_assertions::assert_eq;

#[path = "cell_sparse_mem_bounds_tests.rs"]
mod bounds;

fn mem_scope() -> CellScopeV1 {
    CellScopeV1 {
        cell_id: id("cell.mem"),
        ..scope("run1")
    }
}

fn pair_specs() -> Vec<CellJournalPartitionV2> {
    let mut table: Vec<_> = specs()
        .into_iter()
        .map(CellJournalPartitionV2::Sparse)
        .collect();
    let mut definition = mem_definition();
    definition.cell_id = mem_scope().cell_id;
    table.push(CellJournalPartitionV2::MemPair(CellMemJournalPartitionV1 {
        scope: mem_scope(),
        definition,
        source_frontier: d("mem-frontier"),
        writer_epoch: 1,
    }));
    table
}

fn pair_owner(fixture: &Fixture) -> CellOwnerJournalV1<FileAnchorWitnessStore> {
    checked(CellOwnerJournalV1::open_heterogeneous(
        fixture.file("journal"),
        fixture.witness(),
        pair_specs(),
        /*max_records*/ 64,
    ))
}

fn pair_request<W: AnchorWitnessStore>(
    journal: &CellOwnerJournalV1<W>,
    operation: &str,
    action: CellMemActionV1,
) -> CellMemStepInputV1 {
    let snapshot = checked(journal.mem_snapshot(&mem_scope()));
    CellMemStepInputV1 {
        operation_id: id(operation),
        macro_sequence: snapshot.checkpoint.macro_sequence() + 1,
        snapshot,
        action,
    }
}

fn pair_commit<W: AnchorWitnessStore>(
    journal: &mut CellOwnerJournalV1<W>,
    operation: &str,
    action: CellMemActionV1,
) -> CellMemReceiptV1 {
    let input = pair_request(journal, operation, action);
    let ready = prepared(journal, input);
    let admitted = checked(journal.admit_mem(ready));
    let proposed = checked(run_cell_mem(admitted, &mut LiteralPort::default()));
    checked(journal.commit_mem(proposed))
}

fn plan<W: AnchorWitnessStore>(
    journal: &CellOwnerJournalV1<W>,
    sparse: &CellDecisionReceiptV1,
    mem: &CellMemReceiptV1,
) -> CellSparseMemReadSetQueryV1 {
    let s = checked(journal.witnessed_checkpoint(
        &sparse.scope,
        &sparse.operation_id,
        sparse.semantic_request_digest,
    ));
    let m = checked(journal.witnessed_mem_checkpoint(
        &mem.after.scope,
        &mem.operation_id,
        mem.operation_digest,
    ));
    assert_eq!(
        (s.journal_header_digest, s.shared_frame_anchor),
        (m.journal_header_digest, m.shared_frame_anchor)
    );
    CellSparseMemReadSetQueryV1 {
        journal_header_digest: s.journal_header_digest,
        shared_frame_anchor: s.shared_frame_anchor,
        sparse: CellSparseCurrentCommitKeyV1 {
            scope: s.partition_snapshot.scope.clone(),
            definition_digest: s.partition_snapshot.definition_digest,
            source_frontier: s.partition_snapshot.source_frontier,
            writer_epoch: s.partition_snapshot.writer_epoch,
            revision: s.partition_snapshot.revision,
            checkpoint_digest: checked(
                s.partition_snapshot
                    .checkpoint
                    .as_ref()
                    .ok_or("Sparse checkpoint"),
            )
            .digest(),
            operation_id: sparse.operation_id.clone(),
            semantic_request_digest: sparse.semantic_request_digest,
        },
        mem: CellMemCurrentCommitKeyV1 {
            scope: m.partition_snapshot.scope.clone(),
            definition_digest: m.partition_snapshot.definition_digest,
            source_frontier: m.partition_snapshot.source_frontier,
            writer_epoch: m.partition_snapshot.writer_epoch,
            revision: m.partition_snapshot.revision,
            checkpoint_digest: m.partition_snapshot.checkpoint.digest(),
            operation_id: mem.operation_id.clone(),
            request_digest: mem.operation_digest,
        },
    }
}

fn populated(
    fixture: &Fixture,
    mem_first: bool,
) -> (
    CellOwnerJournalV1<FileAnchorWitnessStore>,
    CellSparseMemReadSetQueryV1,
) {
    let mut journal = pair_owner(fixture);
    let early =
        mem_first.then(|| pair_commit(&mut journal, "mem-original", CellMemActionV1::Write(0)));
    let sparse = proposal(&mut journal, input("run1"));
    let sparse = checked(commit_cell_step(
        &mut journal,
        sparse,
        /*now_micros*/ 13,
    ));
    let mem = early
        .unwrap_or_else(|| pair_commit(&mut journal, "mem-original", CellMemActionV1::Write(0)));
    let query = plan(&journal, &sparse, &mem);
    (journal, query)
}

#[derive(Debug, Eq, PartialEq)]
struct OwnerImage {
    journal: Vec<u8>,
    witness: Vec<u8>,
    sparse: Vec<CellOwnerSnapshotV1>,
    sparse_pending: Vec<Option<CellInferenceAdmissionV1>>,
    mem: CellMemSnapshotV1,
    mem_pending: Option<CellMemStepInputV1>,
    head: Option<JournalAnchor>,
    reservations: usize,
}

fn image<W: AnchorWitnessStore>(
    journal: &mut CellOwnerJournalV1<W>,
    fixture: &Fixture,
) -> OwnerImage {
    OwnerImage {
        journal: journal_bytes(journal),
        witness: checked(fs::read(fixture.0.join("witness"))),
        sparse: ["run1", "run2"]
            .into_iter()
            .map(|run| checked(journal.snapshot(&scope(run))))
            .collect(),
        sparse_pending: ["run1", "run2"]
            .into_iter()
            .map(|run| checked(journal.pending_inference(&scope(run))))
            .collect(),
        mem: checked(journal.mem_snapshot(&mem_scope())),
        mem_pending: checked(journal.pending_mem(&mem_scope())),
        head: journal.head,
        reservations: journal.pending_record_reservations(),
    }
}

#[test]
fn composite_capture_full_equality_and_cold_reopen_preserve_both_production_orders() {
    for mem_first in [false, true] {
        let fixture = Fixture::new();
        let (mut journal, query) = populated(&fixture, mem_first);
        let before = image(&mut journal, &fixture);
        let readset = checked(journal.witnessed_sparse_mem_readset(&query));
        let sparse = checked(journal.witnessed_checkpoint(
            &query.sparse.scope,
            &query.sparse.operation_id,
            query.sparse.semantic_request_digest,
        ));
        let mem = checked(journal.witnessed_mem_checkpoint(
            &query.mem.scope,
            &query.mem.operation_id,
            query.mem.request_digest,
        ));
        assert_eq!((&readset.sparse, &readset.mem), (&sparse, &mem));
        assert_eq!(
            (readset.journal_header_digest, readset.shared_frame_anchor),
            (query.journal_header_digest, query.shared_frame_anchor)
        );
        checked(journal.require_sparse_mem_readset_current(&query, &readset));
        assert!(!checked(readset.state_digest()).is_zero());
        assert_eq!(image(&mut journal, &fixture), before);
        drop(journal);
        let mut cold = pair_owner(&fixture);
        assert_eq!(checked(cold.witnessed_sparse_mem_readset(&query)), readset);
        checked(cold.require_sparse_mem_readset_current(&query, &readset));
        assert_eq!(image(&mut cold, &fixture), before);
    }
}

#[test]
fn composite_query_binds_every_source_key_and_common_scope_relation_without_writes() {
    let fixture = Fixture::new();
    let (mut journal, query) = populated(&fixture, /*mem_first*/ false);
    let original = checked(journal.witnessed_sparse_mem_readset(&query));
    let before = image(&mut journal, &fixture);
    for change in [
        "header",
        "sequence",
        "anchor",
        "s-agent",
        "m-run",
        "m-principal",
        "same-cell",
        "zero-principal",
        "s-definition",
        "s-frontier",
        "s-epoch",
        "s-revision",
        "s-checkpoint",
        "s-operation",
        "s-request",
        "m-definition",
        "m-frontier",
        "m-epoch",
        "m-revision",
        "m-checkpoint",
        "m-operation",
        "m-request",
    ] {
        let mut bad = query.clone();
        match change {
            "header" => bad.journal_header_digest = d("wrong-header"),
            "sequence" => bad.shared_frame_anchor.sequence += 1,
            "anchor" => bad.shared_frame_anchor.checkpoint_digest = d("wrong-anchor"),
            "s-agent" => bad.sparse.scope.agent_id = id("other-agent"),
            "m-run" => bad.mem.scope.run_id = id("other-run"),
            "m-principal" => bad.mem.scope.principal_digest = d("other-principal"),
            "same-cell" => bad.mem.scope.cell_id = bad.sparse.scope.cell_id.clone(),
            "zero-principal" => {
                bad.sparse.scope.principal_digest = Digest32::ZERO;
                bad.mem.scope.principal_digest = Digest32::ZERO;
            }
            "s-definition" => bad.sparse.definition_digest = d("wrong-definition"),
            "s-frontier" => bad.sparse.source_frontier = d("wrong-frontier"),
            "s-epoch" => bad.sparse.writer_epoch += 1,
            "s-revision" => bad.sparse.revision += 1,
            "s-checkpoint" => bad.sparse.checkpoint_digest = d("wrong-checkpoint"),
            "s-operation" => bad.sparse.operation_id = id("wrong-operation"),
            "s-request" => bad.sparse.semantic_request_digest = d("wrong-request"),
            "m-definition" => bad.mem.definition_digest = d("wrong-definition"),
            "m-frontier" => bad.mem.source_frontier = d("wrong-frontier"),
            "m-epoch" => bad.mem.writer_epoch += 1,
            "m-revision" => bad.mem.revision += 1,
            "m-checkpoint" => bad.mem.checkpoint_digest = d("wrong-checkpoint"),
            "m-operation" => bad.mem.operation_id = id("wrong-operation"),
            "m-request" => bad.mem.request_digest = d("wrong-request"),
            _ => unreachable!(),
        }
        assert!(
            journal.witnessed_sparse_mem_readset(&bad).is_err(),
            "{change}"
        );
        assert!(
            journal
                .require_sparse_mem_readset_current(&bad, &original)
                .is_err(),
            "{change}"
        );
        assert_eq!(image(&mut journal, &fixture), before, "{change}");
    }
}

#[test]
fn composite_borrowed_recheck_rejects_full_material_substitution_even_with_original_keys() {
    let fixture = Fixture::new();
    let (mut journal, query) = populated(&fixture, /*mem_first*/ false);
    let original = checked(journal.witnessed_sparse_mem_readset(&query));
    let before = image(&mut journal, &fixture);
    for change in [
        "outer-header",
        "outer-anchor",
        "s-header",
        "s-anchor",
        "s-snapshot",
        "s-receipt",
        "s-drive",
        "s-prediction",
        "s-policy",
        "s-cost",
        "m-header",
        "m-anchor",
        "m-snapshot",
        "m-before",
        "m-after",
        "m-operation",
        "m-cost",
    ] {
        let mut bad = original.clone();
        match change {
            "outer-header" => bad.journal_header_digest = d("other"),
            "outer-anchor" => bad.shared_frame_anchor.sequence += 1,
            "s-header" => bad.sparse.journal_header_digest = d("other"),
            "s-anchor" => bad.sparse.shared_frame_anchor.sequence += 1,
            "s-snapshot" => bad.sparse.partition_snapshot.checkpoint = None,
            "s-receipt" => bad.sparse.receipt.model_output_digest = d("other"),
            "s-drive" => Arc::make_mut(&mut bad.sparse.receipt.representation).drive_q24[0] += 1,
            "s-prediction" => {
                Arc::make_mut(&mut bad.sparse.receipt.representation).prediction_q24[0] += 1
            }
            "s-policy" => {
                bad.sparse.receipt.policy[0].allowed = !bad.sparse.receipt.policy[0].allowed
            }
            "s-cost" => bad.sparse.receipt.cost.transient_allocation_bytes += 1,
            "m-header" => bad.mem.journal_header_digest = d("other"),
            "m-anchor" => bad.mem.shared_frame_anchor.sequence += 1,
            "m-snapshot" => bad.mem.partition_snapshot.revision += 1,
            "m-before" => bad.mem.receipt.before.writer_epoch += 1,
            "m-after" => bad.mem.receipt.after.source_frontier = d("other"),
            "m-operation" => bad.mem.receipt.operation_id = id("other"),
            "m-cost" => bad.mem.receipt.dispatch_wall_nanos += 1,
            _ => unreachable!(),
        }
        assert_eq!(
            journal.require_sparse_mem_readset_current(&query, &bad),
            Err(CellExecutionError::CommitConflict),
            "{change}"
        );
        assert_eq!(image(&mut journal, &fixture), before, "{change}");
    }
    assert_eq!(
        checked(journal.witnessed_sparse_mem_readset(&query)),
        original
    );
}

#[test]
fn composite_target_pending_refuses_but_unrelated_pending_requires_its_exact_global_head() {
    for target in ["sparse", "mem", "unrelated"] {
        let fixture = Fixture::new();
        let (mut journal, query) = populated(&fixture, /*mem_first*/ false);
        let original = checked(journal.witnessed_sparse_mem_readset(&query));
        if target == "mem" {
            let input = pair_request(&journal, "next-pending", CellMemActionV1::Hold);
            let ready = prepared(&journal, input);
            drop(checked(journal.admit_mem(ready)));
        } else {
            let mut next = input(if target == "sparse" { "run1" } else { "run2" });
            next.operation_id = id("next-pending");
            next.monotonic_micros = 20;
            drop(proposal(&mut journal, next));
        }
        let before = image(&mut journal, &fixture);
        assert_eq!(
            journal.require_sparse_mem_readset_current(&query, &original),
            Err(CellExecutionError::CommitConflict)
        );
        let mut current = query.clone();
        current.shared_frame_anchor = checked(journal.head.ok_or("head"));
        if target == "unrelated" {
            let readset = checked(journal.witnessed_sparse_mem_readset(&current));
            assert_eq!(
                (
                    &readset.sparse.partition_snapshot,
                    &readset.sparse.receipt,
                    &readset.mem.partition_snapshot,
                    &readset.mem.receipt
                ),
                (
                    &original.sparse.partition_snapshot,
                    &original.sparse.receipt,
                    &original.mem.partition_snapshot,
                    &original.mem.receipt
                )
            );
            checked(journal.require_sparse_mem_readset_current(&current, &readset));
        } else {
            assert_eq!(
                journal.witnessed_sparse_mem_readset(&current),
                Err(CellExecutionError::InferencePending)
            );
        }
        assert_eq!(image(&mut journal, &fixture), before);
    }
}

#[test]
fn composite_same_values_new_revision_and_other_partition_commit_invalidate_original_plan() {
    let fixture = Fixture::new();
    let (mut journal, original_query) = populated(&fixture, /*mem_first*/ false);
    let original = checked(journal.witnessed_sparse_mem_readset(&original_query));
    let next = pair_commit(&mut journal, "same-values-hold", CellMemActionV1::Hold);
    let old_values: Vec<_> = checked(original.mem.partition_snapshot.checkpoint.registers())
        .into_iter()
        .map(|r| (r.present, r.value_q24))
        .collect();
    let new_values: Vec<_> = checked(next.after.checkpoint.registers())
        .into_iter()
        .map(|r| (r.present, r.value_q24))
        .collect();
    assert_eq!(old_values, new_values);
    let mut old_at_new_head = original_query;
    old_at_new_head.shared_frame_anchor = checked(journal.head.ok_or("head"));
    assert_eq!(
        journal.witnessed_sparse_mem_readset(&old_at_new_head),
        Err(CellExecutionError::CommitConflict)
    );
    let current = plan(&journal, &original.sparse.receipt, &next);
    let observation = checked(journal.witnessed_sparse_mem_readset(&current));
    let unrelated = proposal(&mut journal, input("run2"));
    checked(commit_cell_step(
        &mut journal,
        unrelated,
        /*now_micros*/ 13,
    ));
    let before = image(&mut journal, &fixture);
    assert_eq!(
        journal.require_sparse_mem_readset_current(&current, &observation),
        Err(CellExecutionError::CommitConflict)
    );
    assert_eq!(image(&mut journal, &fixture), before);
}

#[test]
fn composite_external_witness_change_rejects_capture_and_recheck_without_repair() {
    let fixture = Fixture::new();
    let (mut journal, query) = populated(&fixture, /*mem_first*/ false);
    let readset = checked(journal.witnessed_sparse_mem_readset(&query));
    let head = checked(journal.head.ok_or("head"));
    checked(journal.witness.compare_and_swap(
        Some(head),
        JournalAnchor {
            sequence: head.sequence + 1,
            checkpoint_digest: d("external-witness"),
        },
    ));
    let before = image(&mut journal, &fixture);
    assert_eq!(
        journal.witnessed_sparse_mem_readset(&query),
        Err(CellExecutionError::CommitUncertain)
    );
    assert_eq!(
        journal.require_sparse_mem_readset_current(&query, &readset),
        Err(CellExecutionError::CommitUncertain)
    );
    assert_eq!(image(&mut journal, &fixture), before);
}

#[test]
fn composite_read_refuses_cj03_and_keeps_legacy_bytes_unchanged() {
    let paired = Fixture::new();
    let (_, query) = populated(&paired, /*mem_first*/ false);
    let fixture = Fixture::new();
    let mut journal = fixture.open();
    let before = (
        journal_bytes(&mut journal),
        checked(fs::read(fixture.0.join("witness"))),
        checked(journal.snapshot(&scope("run1"))),
    );
    assert_eq!(
        journal.witnessed_sparse_mem_readset(&query),
        Err(CellExecutionError::JournalCorrupt)
    );
    assert_eq!(
        (
            journal_bytes(&mut journal),
            checked(fs::read(fixture.0.join("witness"))),
            checked(journal.snapshot(&scope("run1")))
        ),
        before
    );
}

#[test]
fn composite_native_reset_is_completed_but_owner_reset_without_new_commit_is_not() {
    let fixture = Fixture::new();
    let (mut journal, query) = populated(&fixture, /*mem_first*/ false);
    let original = checked(journal.witnessed_sparse_mem_readset(&query));
    let reset = pair_commit(&mut journal, "native-reset", CellMemActionV1::Reset);
    let reset_query = plan(&journal, &original.sparse.receipt, &reset);
    let reset_readset = checked(journal.witnessed_sparse_mem_readset(&reset_query));
    assert!(
        checked(reset_readset.mem.partition_snapshot.checkpoint.registers())
            .iter()
            .all(|r| !r.present && r.value_q24 == 0)
    );
    checked(journal.reset_mem_at_frontier(&mem_scope(), d("new-mem-source"), /*epoch*/ 2));
    let mem = checked(journal.mem_snapshot(&mem_scope()));
    let mut missing = reset_query;
    missing.shared_frame_anchor = checked(journal.head.ok_or("head"));
    missing.mem.source_frontier = mem.source_frontier;
    missing.mem.writer_epoch = mem.writer_epoch;
    missing.mem.revision = mem.revision;
    missing.mem.checkpoint_digest = mem.checkpoint.digest();
    let before = image(&mut journal, &fixture);
    assert!(journal.witnessed_sparse_mem_readset(&missing).is_err());
    assert_eq!(image(&mut journal, &fixture), before);
}
