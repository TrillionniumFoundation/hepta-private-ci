use super::*;
use pretty_assertions::assert_eq;

#[test]
fn global_head_and_complete_prepared_material_reject_substitution_without_writes() {
    let fixture = Fixture::new();
    let specs = catalog();
    let mut journal = open(&fixture);
    let mut control = Control::default();
    let parent = checked(step(
        &mut journal,
        &specs[0],
        request(&specs[0], "parent", 10),
        &mut control,
    ));
    let install = split_request(&parent);
    let bytes = journal_bytes(&mut journal);
    let mut changed_receipt = checked(journal.prepare_sparse_split(install.clone()));
    changed_receipt
        .material
        .parent_receipt
        .cost
        .checkpoint_bytes += 1;
    assert_eq!(
        journal.commit_sparse_split(changed_receipt),
        Err(CellExecutionError::CommitConflict)
    );
    let mut changed_child = checked(journal.prepare_sparse_split(install.clone()));
    changed_child.material.children[1].source_frontier = d("substituted-source");
    assert_eq!(
        journal.commit_sparse_split(changed_child),
        Err(CellExecutionError::CommitConflict)
    );
    assert_eq!(journal_bytes(&mut journal), bytes);
    let prepared = checked(journal.prepare_sparse_split(install.clone()));
    let parent_before = checked(journal.snapshot(&specs[0].scope));
    checked(step(
        &mut journal,
        &specs[3],
        request(&specs[3], "spectator", 20),
        &mut control,
    ));
    let advanced = journal_bytes(&mut journal);
    assert_eq!(checked(journal.snapshot(&specs[0].scope)), parent_before);
    assert_eq!(
        journal.commit_sparse_split(prepared),
        Err(CellExecutionError::CommitConflict)
    );
    assert_eq!(journal_bytes(&mut journal), advanced);
    let prepared = checked(journal.prepare_sparse_split(install.clone()));
    checked(journal.commit_sparse_split(prepared));
    let mut changed = install.clone();
    changed.parent_semantic_request_digest = d("different-original-request");
    assert_eq!(
        journal.lookup_sparse_split(&install.operation_id, checked(changed.digest())),
        Err(CellExecutionError::OperationConflict)
    );
    assert_eq!((control.calls, control.reads), (2, 0));
}

#[test]
fn parent_pending_unknown_survives_reopen_and_original_readback_before_split() {
    let fixture = Fixture::new();
    let specs = catalog();
    let mut journal = open(&fixture);
    let mut control = Control::default();
    let parent = checked(step(
        &mut journal,
        &specs[0],
        request(&specs[0], "first", 10),
        &mut control,
    ));
    control.unknown = true;
    let next = request(&specs[0], "unknown-parent", 20);
    assert_eq!(
        step(&mut journal, &specs[0], next.clone(), &mut control),
        Err(CellExecutionError::Backend(NeuronModelError::Indeterminate))
    );
    let pending = checked(journal.pending_inference(&specs[0].scope));
    let bytes = journal_bytes(&mut journal);
    assert!(matches!(
        journal.prepare_sparse_split(split_request(&parent)),
        Err(CellExecutionError::InferencePending)
    ));
    assert_eq!(journal_bytes(&mut journal), bytes);
    drop(journal);
    let mut journal = open(&fixture);
    assert_eq!(checked(journal.pending_inference(&specs[0].scope)), pending);
    assert!(matches!(
        journal.prepare_sparse_split(split_request(&parent)),
        Err(CellExecutionError::InferencePending)
    ));
    let inferred = checked(recover_cell_inference(
        &specs[0].definition,
        &journal,
        &Encoder,
        next,
        &mut control,
        /*now_micros*/ 30,
    ));
    let proposal = checked(decide_cell(inferred, /*now_micros*/ 31));
    let latest = checked(commit_cell_step(
        &mut journal,
        proposal,
        /*now_micros*/ 32,
    ));
    assert!(matches!(
        journal.prepare_sparse_split(split_request(&parent)),
        Err(CellExecutionError::CommitConflict)
    ));
    let prepared = checked(journal.prepare_sparse_split(split_request(&latest)));
    checked(journal.commit_sparse_split(prepared));
    assert_eq!((control.calls, control.reads), (2, 1));
}

#[test]
fn initial_reset_or_concentrated_parent_cannot_be_silently_seeded() {
    let fixture = Fixture::new();
    let specs = catalog();
    let mut journal = open(&fixture);
    let initial = SparseSplitRequestV1 {
        operation_id: id("split-install"),
        descriptor_digest: checked(descriptor(&specs).digest()),
        parent_operation_id: id("missing"),
        parent_semantic_request_digest: d("missing"),
    };
    let bytes = journal_bytes(&mut journal);
    assert!(matches!(
        journal.prepare_sparse_split(initial),
        Err(CellExecutionError::CommitConflict)
    ));
    assert_eq!(journal_bytes(&mut journal), bytes);
    let mut control = Control::default();
    control.concentrated = true;
    let parent = checked(step(
        &mut journal,
        &specs[0],
        request(&specs[0], "concentrated", 10),
        &mut control,
    ));
    let bytes = journal_bytes(&mut journal);
    assert!(matches!(
        journal.prepare_sparse_split(split_request(&parent)),
        Err(CellExecutionError::StateTransitionRejected)
    ));
    assert_eq!(journal_bytes(&mut journal), bytes);
    checked(journal.reset_at_frontier(
        &specs[0].scope,
        d("source-deleted"),
        /*writer_epoch*/ 2,
    ));
    let bytes = journal_bytes(&mut journal);
    assert!(matches!(
        journal.prepare_sparse_split(split_request(&parent)),
        Err(CellExecutionError::CommitConflict)
    ));
    assert_eq!(journal_bytes(&mut journal), bytes);
}

#[test]
fn retired_parent_cannot_ack_a_previously_committed_proposal_again() {
    let fixture = Fixture::new();
    let specs = catalog();
    let mut journal = open(&fixture);
    let mut control = Control::default();
    let prepared = checked(prepare_cell_step(
        &specs[0].definition,
        &journal,
        &Encoder,
        request(&specs[0], "parent", 10),
        /*now_micros*/ 10,
    ));
    let inferred = checked(infer_cell(
        prepared,
        &mut journal,
        &mut control,
        /*now_micros*/ 11,
    ));
    let proposal = checked(decide_cell(inferred, /*now_micros*/ 12));
    let duplicate = CellStateProposalV1 {
        snapshot: proposal.snapshot.clone(),
        checkpoint: proposal.checkpoint.clone(),
        receipt: proposal.receipt.clone(),
        deadline_micros: proposal.deadline_micros,
        tick: proposal.tick.clone(),
        abstain_candidate: proposal.abstain_candidate.clone(),
        decided_at_micros: proposal.decided_at_micros,
        settled_at_micros: proposal.settled_at_micros,
    };
    let parent = checked(commit_cell_step(
        &mut journal,
        proposal,
        /*now_micros*/ 13,
    ));
    let prepared = checked(journal.prepare_sparse_split(split_request(&parent)));
    checked(journal.commit_sparse_split(prepared));
    let bytes = journal_bytes(&mut journal);
    assert_eq!(
        commit_cell_step(&mut journal, duplicate, /*now_micros*/ 40),
        Err(CellExecutionError::PartitionRetired)
    );
    assert_eq!(journal_bytes(&mut journal), bytes);
    assert_eq!(control.calls, 1);
}

#[test]
fn invalid_fixed_catalog_and_mapping_fail_before_a_journal_header_is_written() {
    for case in [
        "child_scope",
        "duplicate_index",
        "five_to_two_plus_three",
        "generation",
        "cross_inhibition",
        "parameter",
        "calibration",
        "oversize",
        "spectator_identity",
        "generation_overflow",
    ] {
        let fixture = Fixture::new();
        let mut specs = catalog();
        let mut plan = descriptor(&specs);
        match case {
            "child_scope" => plan.child_scopes[1] = plan.child_scopes[0].clone(),
            "duplicate_index" => {
                plan.partition.temporal_partitions[1][0] = 0;
                plan.partition.activation_partitions = plan.partition.temporal_partitions.clone();
            }
            "five_to_two_plus_three" => {
                specs[0].definition.native.width = 5;
                specs[0].definition.native.top_k = 1;
                specs[1].definition.native.width = 2;
                specs[2].definition.native.width = 3;
                plan.partition.temporal_partitions = vec![vec![0, 1], vec![2, 3, 4]];
                plan.partition.activation_partitions = plan.partition.temporal_partitions.clone();
            }
            "generation" => {
                specs[1].definition.native.generation = checked(Generation::new(/*value*/ 3))
            }
            "cross_inhibition" => specs[0].definition.native.inhibition.push(InhibitoryEdge {
                source: 0,
                target: 5,
                weight_q24: Q / 8,
            }),
            "parameter" => specs[1].definition.native.eligibility_decay_q24 = Q / 4,
            "calibration" => specs[1].definition.runtime.calibration.valid_from_sequence = 2,
            "oversize" => {
                plan.partition.temporal_partitions[0] = vec![0; 257];
                plan.partition.activation_partitions = plan.partition.temporal_partitions.clone();
            }
            "spectator_identity" => specs[3].scope.run_id = id("foreign-run"),
            "generation_overflow" => {
                specs[0].definition.native.generation = checked(Generation::new(u64::MAX));
                plan.partition.parent_generation = specs[0].definition.native.generation;
            }
            _ => unreachable!(),
        }
        for spec in &mut specs {
            spec.definition.runtime.generation = spec.definition.native.generation;
            spec.definition.runtime.calibration.generation = spec.definition.native.generation;
            spec.definition.runtime.state_width = spec.definition.native.width;
            if let Ok(digest) = spec.definition.native.digest() {
                spec.definition.runtime.native_config_digest = digest;
            }
        }
        assert!(
            CellOwnerJournalV1::open_sparse_split_profile(
                fixture.file("journal"),
                fixture.witness(),
                specs,
                plan,
                /*max_records*/ 64,
            )
            .is_err(),
            "invalid catalog accepted: {case}"
        );
        assert!(checked(fs::read(fixture.0.join("journal"))).is_empty());
    }
}

#[test]
fn original_epoch_cannot_wrap_and_legacy_profiles_cannot_open_cj05() {
    let fixture = Fixture::new();
    let specs = catalog();
    let mut journal = open(&fixture);
    checked(journal.reset_at_frontier(&specs[0].scope, d("frontier"), u64::MAX));
    let mut control = Control::default();
    let parent = checked(step(
        &mut journal,
        &specs[0],
        request(&specs[0], "parent", 10),
        &mut control,
    ));
    let bytes = journal_bytes(&mut journal);
    assert!(matches!(
        journal.prepare_sparse_split(split_request(&parent)),
        Err(CellExecutionError::CapacityExceeded)
    ));
    assert_eq!(journal_bytes(&mut journal), bytes);
    drop(journal);
    assert!(
        CellOwnerJournalV1::open(
            fixture.file("journal"),
            fixture.witness(),
            specs.clone(),
            /*max_records*/ 64
        )
        .is_err()
    );
    assert!(
        CellOwnerJournalV1::open_heterogeneous(
            fixture.file("journal"),
            fixture.witness(),
            specs
                .iter()
                .cloned()
                .map(CellJournalPartitionV2::Sparse)
                .collect(),
            /*max_records*/ 64
        )
        .is_err()
    );
    assert!(
        CellOwnerJournalReadbackV1::open(
            fixture.file("journal"),
            fixture.witness(),
            specs,
            /*max_records*/ 64
        )
        .is_err()
    );
    assert_eq!(checked(fs::read(fixture.0.join("journal"))), bytes);
}
