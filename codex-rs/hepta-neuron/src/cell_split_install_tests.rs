use super::*;
use crate::cell_journal::tests::FailOnce;
use crate::cell_journal::tests::Fixture;
use crate::cell_journal::tests::journal_bytes;
use crate::cell_test_support::*;
use crate::*;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;
use std::fs;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;

#[path = "cell_split_install_test_support.rs"]
mod support;
use support::step;
use support::*;
#[path = "cell_split_install_boundary_tests.rs"]
mod boundaries;
#[path = "cell_split_install_recovery_tests.rs"]
mod recovery;

#[test]
fn real_ten_to_five_plus_five_executes_both_children_and_replays_complete_history() {
    let fixture = Fixture::new();
    let specs = catalog();
    let mut journal = open(&fixture);
    let mut control = Control::default();
    let before = journal_bytes(&mut journal);
    assert_eq!(
        step(
            &mut journal,
            &specs[1],
            request(&specs[1], "early", 10),
            &mut control
        ),
        Err(CellExecutionError::PartitionDormant)
    );
    assert_eq!(journal_bytes(&mut journal), before);
    assert_eq!(control.calls, 0);
    assert_eq!(
        journal
            .owner
            .current_parts(&specs[1].scope, &id("early"), d("unused-current-key")),
        Err(CellExecutionError::PartitionDormant)
    );

    let parent_input = request(&specs[0], "parent-tick", 10);
    let parent = checked(step(
        &mut journal,
        &specs[0],
        parent_input.clone(),
        &mut control,
    ));
    let parent_anchor = checked(journal.head.ok_or("missing anchor"));
    let parent_snapshot = checked(journal.snapshot(&specs[0].scope));
    let stale = checked(prepare_cell_step(
        &specs[0].definition,
        &journal,
        &Encoder,
        request(&specs[0], "unadmitted-old-parent", 20),
        /*now_micros*/ 20,
    ));
    let install = split_request(&parent);
    let duplicate = checked(journal.prepare_sparse_split(install.clone()));
    let prepared = checked(journal.prepare_sparse_split(install.clone()));
    let receipt = checked(journal.commit_sparse_split(prepared));
    assert_eq!(receipt.parent_snapshot(), &parent_snapshot);
    assert_eq!(receipt.parent_receipt(), &parent);
    assert_eq!(receipt.predecessor_anchor(), parent_anchor);
    assert_eq!(
        receipt.installed_anchor().sequence,
        parent_anchor.sequence + 1
    );
    let installed_bytes = journal_bytes(&mut journal);
    assert_eq!(checked(journal.commit_sparse_split(duplicate)), receipt);
    assert_eq!(journal_bytes(&mut journal), installed_bytes);
    assert_eq!(control.calls, 1);

    assert_eq!(
        step(&mut journal, &specs[0], parent_input, &mut control),
        Err(CellExecutionError::PartitionRetired)
    );
    assert!(matches!(
        infer_cell(stale, &mut journal, &mut control, /*now_micros*/ 21),
        Err(CellExecutionError::PartitionRetired)
    ));
    assert_eq!(
        journal.snapshot(&specs[0].scope),
        Err(CellExecutionError::PartitionRetired)
    );
    assert_eq!(
        journal.owner.current_parts(
            &parent.scope,
            &parent.operation_id,
            parent.semantic_request_digest
        ),
        Err(CellExecutionError::PartitionRetired)
    );
    assert_eq!(
        journal.pending_inference(&specs[0].scope),
        Err(CellExecutionError::PartitionRetired)
    );
    assert_eq!(
        journal.reconcile(&parent.scope, &parent.operation_id, parent.operation_digest),
        Err(CellExecutionError::PartitionRetired)
    );
    assert_eq!(
        journal.reset_at_frontier(&parent.scope, d("new-source"), /*writer_epoch*/ 3),
        Err(CellExecutionError::PartitionRetired)
    );
    assert_eq!(journal_bytes(&mut journal), installed_bytes);

    assert_eq!(
        step(
            &mut journal,
            &specs[1],
            request(&specs[1], "same-old-time", 10),
            &mut control
        ),
        Err(CellExecutionError::StateTransitionRejected)
    );
    assert_eq!(journal_bytes(&mut journal), installed_bytes);

    let mut queries = vec![CellHistoricalCheckpointQueryV1 {
        commit_frame_anchor: parent_anchor,
        scope: parent.scope.clone(),
        operation_id: parent.operation_id.clone(),
        semantic_request_digest: parent.semantic_request_digest,
    }];
    let mut not_a_decision = queries[0].clone();
    not_a_decision.commit_frame_anchor = receipt.installed_anchor();
    assert!(matches!(
        journal.witnessed_history(&[not_a_decision]),
        Err(CellExecutionError::OperationConflict)
    ));
    assert_eq!(journal_bytes(&mut journal), installed_bytes);
    let mut children = Vec::new();
    for index in 0..2 {
        let spec = &specs[index + 1];
        let seed = &receipt.installed_children()[index];
        assert_eq!(checked(journal.snapshot(&spec.scope)), *seed);
        assert_eq!(
            checked(seed.checkpoint.as_ref().ok_or("missing seed")).sequence(),
            0
        );
        assert!(
            journal
                .witnessed_checkpoint(
                    &spec.scope,
                    &parent.operation_id,
                    parent.semantic_request_digest
                )
                .is_err()
        );
        let child = checked(step(
            &mut journal,
            spec,
            request(spec, "child-first", 30),
            &mut control,
        ));
        assert_eq!(
            child.checkpoint_before,
            checked(seed.checkpoint.as_ref().ok_or("missing seed")).digest()
        );
        let snapshot = checked(journal.snapshot(&spec.scope));
        assert_eq!(
            checked(snapshot.checkpoint.as_ref().ok_or("missing child")).sequence(),
            1
        );
        assert_eq!((snapshot.revision, snapshot.writer_epoch), (2, 2));
        let exported = checked(journal.witnessed_checkpoint(
            &spec.scope,
            &child.operation_id,
            child.semantic_request_digest,
        ));
        assert_eq!(exported.partition_snapshot, snapshot);
        assert_eq!(exported.receipt, child);
        queries.push(CellHistoricalCheckpointQueryV1 {
            commit_frame_anchor: checked(journal.head.ok_or("missing anchor")),
            scope: spec.scope.clone(),
            operation_id: child.operation_id.clone(),
            semantic_request_digest: child.semantic_request_digest,
        });
        children.push((snapshot, child));
    }
    let history = checked(journal.witnessed_history(&queries));
    let frozen = journal_bytes(&mut journal);
    assert_eq!(
        checked(journal.lookup_sparse_split(&install.operation_id, checked(install.digest()))),
        Some(receipt.clone())
    );
    drop(journal);
    let mut reopened = open(&fixture);
    assert_eq!(checked(reopened.witnessed_history(&queries)), history);
    assert_eq!(
        checked(reopened.lookup_sparse_split(&install.operation_id, checked(install.digest()))),
        Some(receipt)
    );
    for (snapshot, child) in children {
        assert_eq!(checked(reopened.snapshot(&snapshot.scope)), snapshot);
        assert_eq!(
            checked(reopened.lookup(
                &child.scope,
                &child.operation_id,
                child.semantic_request_digest
            )),
            Some(child)
        );
    }
    assert_eq!(journal_bytes(&mut reopened), frozen);
    assert_eq!((control.calls, control.reads), (3, 0));
}
