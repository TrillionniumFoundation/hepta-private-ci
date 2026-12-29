use super::*;
use pretty_assertions::assert_eq;

#[test]
fn pending_source_cannot_prepare_genesis_or_change_its_durable_history() {
    let mut source = Source::new();
    let input = raw_input(&source.spec, "pending", /*time*/ 13, &[1; 4]);
    let prepared = checked(prepare_cell_step(
        &source.spec.definition,
        &source.journal,
        &source.encoder,
        input,
        /*now_micros*/ 13,
    ));
    let _uncommitted = checked(infer_cell(
        prepared,
        &mut source.journal,
        &mut source.model,
        /*now_micros*/ 13,
    ));
    let before = (
        held_journal_bytes(&mut source.journal, &source.fixture.0.join("source")),
        held_witness_bytes(
            &mut source.journal.witness,
            &source.fixture.0.join("witness"),
        ),
        checked(source.journal.snapshot(&source.spec.scope)),
        checked(source.journal.pending_inference(&source.spec.scope)),
        source.model.0,
    );
    assert_eq!(
        source.prepare(children()),
        Err(CellExecutionError::InferencePending)
    );
    assert_eq!(
        (
            held_journal_bytes(&mut source.journal, &source.fixture.0.join("source")),
            held_witness_bytes(
                &mut source.journal.witness,
                &source.fixture.0.join("witness")
            ),
            checked(source.journal.snapshot(&source.spec.scope)),
            checked(source.journal.pending_inference(&source.spec.scope)),
            source.model.0
        ),
        before
    );
}

#[test]
fn invalid_second_child_is_rejected_before_any_target_or_witness_write() {
    let source = Source::new();
    let changes: &[(&str, fn(&mut [CellTemporalSplitChildV1]))] = &[
        ("duplicate index", |c| c[1].indices[0] = c[0].indices[0]),
        ("out of range", |c| c[1].indices[1] = 4),
        ("missing coordinate", |c| {
            c[1].indices = vec![3];
            let def = &mut c[1].partition.definition;
            def.native.width = 1;
            def.runtime.state_width = 1;
            def.runtime.input_feature_dimension = 1;
            def.candidates
                .retain(|candidate| candidate.kind == CellCandidateKindV1::Abstain);
            def.candidates[0].activation_index = 0;
            def.runtime.native_config_digest = checked(def.native.digest());
        }),
        ("duplicate child", |c| {
            c[1].partition = c[0].partition.clone()
        }),
        ("wrong generation", |c| {
            let def = &mut c[1].partition.definition;
            def.native.generation = checked(Generation::new(/*value*/ 3));
            def.runtime.generation = def.native.generation;
            def.runtime.calibration.generation = def.native.generation;
            def.runtime.native_config_digest = checked(def.native.digest());
        }),
        ("wrong schema", |c| {
            c[1].partition.definition.state_schema_digest = d("other-schema")
        }),
        ("wrong normalization", |c| {
            let def = &mut c[1].partition.definition;
            def.native.normalization_digest = d("other-normalization");
            def.runtime.normalization_digest = def.native.normalization_digest;
            def.runtime.native_config_digest = checked(def.native.digest());
        }),
        ("wrong tau", |c| {
            let def = &mut c[1].partition.definition;
            def.native.time_constant_micros = 1;
            def.runtime.native_config_digest = checked(def.native.digest());
        }),
        ("wrong epoch", |c| c[1].partition.writer_epoch = 2),
        ("different clock run", |c| {
            c[1].partition.scope.run_id = id("other-run")
        }),
        ("different principal", |c| {
            c[1].partition.scope.principal_digest = d("other-principal")
        }),
        ("wrong frontier", |c| {
            c[1].partition.source_frontier = d("other-frontier")
        }),
        ("checkpoint budget", |c| {
            c[1].partition
                .definition
                .runtime
                .resource_envelope
                .checkpoint_bytes = 1
        }),
        ("resident budget", |c| {
            c[1].partition.definition.max_resident_bytes = 1
        }),
        ("expired calibration", |c| {
            c[1].partition
                .definition
                .runtime
                .calibration
                .expires_after_sequence = 3
        }),
    ];
    for &(label, change) in changes {
        let target = Fixture::new();
        let file = target.file("children");
        let mut witness = target.witness();
        let before = held_witness_bytes(&mut witness, &target.0.join("witness"));
        let mut altered = children();
        change(&mut altered);
        let result = source.prepare(altered).and_then(|genesis| {
            TraceJournal::open_with_split_genesis(file, witness, genesis, /*max_records*/ 64)
        });
        assert!(result.is_err(), "accepted {label}");
        assert_eq!(
            checked(fs::read(target.0.join("children"))),
            Vec::<u8>::new()
        );
        assert_eq!(checked(fs::read(target.0.join("witness"))), before);
    }
    let valid = checked(source.prepare(children()));
    let target = Fixture::new();
    let mut witness = target.witness();
    let before = held_witness_bytes(&mut witness, &target.0.join("witness"));
    assert!(matches!(
        TraceJournal::open_with_split_genesis(
            target.file("children"),
            witness,
            valid.clone(),
            /*max_records*/ 6
        ),
        Err(CellExecutionError::CapacityExceeded)
    ));
    assert!(checked(fs::read(target.0.join("children"))).is_empty());
    assert_eq!(checked(fs::read(target.0.join("witness"))), before);
    // The writer revalidates retained material independently of preparation.
    let mut mismatched = valid.clone();
    mismatched.targets[1].writer_epoch += 1;
    assert!(matches!(
        TraceJournal::open_with_split_genesis(
            target.file("children"),
            target.witness(),
            mismatched,
            /*max_records*/ 64
        ),
        Err(CellExecutionError::IncompatibleBundle)
    ));
    assert!(checked(fs::read(target.0.join("children"))).is_empty());
    assert_eq!(checked(fs::read(target.0.join("witness"))), before);
    let owner = checked(TraceJournal::open_with_split_genesis(
        target.file("children"),
        target.witness(),
        valid,
        /*max_records*/ 64,
    ));
    assert!(
        checked(owner.snapshot(&children()[0].partition.scope))
            .checkpoint
            .is_some()
    );
    assert_eq!(source.model.0, 3);
}

#[test]
fn legacy_target_is_preserved_and_exact_genesis_retry_keeps_original_receipt() {
    let source = Source::new();
    let genesis = checked(source.prepare(children()));
    let legacy = Fixture::new();
    drop(checked(TraceJournal::open(
        legacy.file("children"),
        legacy.witness(),
        genesis.targets.clone(),
        /*max_records*/ 64,
    )));
    let legacy_bytes = checked(fs::read(legacy.0.join("children")));
    let legacy_witness = checked(fs::read(legacy.0.join("witness")));
    assert!(matches!(
        TraceJournal::open_with_split_genesis(
            legacy.file("children"),
            legacy.witness(),
            genesis.clone(),
            /*max_records*/ 64
        ),
        Err(CellExecutionError::JournalCorrupt)
    ));
    assert_eq!(checked(fs::read(legacy.0.join("children"))), legacy_bytes);
    assert_eq!(checked(fs::read(legacy.0.join("witness"))), legacy_witness);
    let target = Fixture::new();
    let owner = checked(TraceJournal::open_with_split_genesis(
        target.file("children"),
        target.witness(),
        genesis.clone(),
        /*max_records*/ 64,
    ));
    let receipt = checked(owner.split_genesis_receipt());
    drop(owner);
    let bytes = checked(fs::read(target.0.join("children")));
    let witness_bytes = checked(fs::read(target.0.join("witness")));
    let retry = checked(TraceJournal::open_with_split_genesis(
        target.file("children"),
        target.witness(),
        genesis.clone(),
        /*max_records*/ 64,
    ));
    assert_eq!(checked(retry.split_genesis_receipt()), receipt);
    drop(retry);
    let mut reordered = children();
    reordered[0].indices.swap(0, 1);
    let other = checked(source.prepare(reordered));
    assert_ne!(other.identity(), genesis.identity());
    assert!(matches!(
        TraceJournal::open_with_split_genesis(
            target.file("children"),
            target.witness(),
            other,
            /*max_records*/ 64
        ),
        Err(CellExecutionError::JournalCorrupt)
    ));
    assert_eq!(checked(fs::read(target.0.join("children"))), bytes);
    assert_eq!(checked(fs::read(target.0.join("witness"))), witness_bytes);
}

#[test]
fn complete_unacknowledged_genesis_cold_replays_without_repeating_source_work() {
    let source = Source::new();
    let genesis = checked(source.prepare(children()));
    let target = Fixture::new();
    let witness = FailOnce {
        inner: target.witness(),
        fail: Arc::new(AtomicBool::new(true)),
    };
    assert!(matches!(
        CellOwnerJournalV1::open_with_split_genesis(
            target.file("children"),
            witness,
            genesis.clone(),
            /*max_records*/ 64
        ),
        Err(CellExecutionError::CommitUncertain)
    ));
    assert_eq!(checked(target.witness().current()), None);
    let bytes = checked(fs::read(target.0.join("children")));
    assert!(bytes.len() > 72 + 36);
    let mut owner = checked(TraceJournal::reopen_with_split_genesis(
        target.file("children"),
        target.witness(),
        source.spec.clone(),
        genesis.targets.clone(),
        genesis.identity(),
        /*max_records*/ 64,
    ));
    let receipt = checked(owner.split_genesis_receipt());
    assert_eq!(receipt.genesis_digest, genesis.identity());
    assert_eq!(receipt.genesis_frame_anchor.sequence, 1);
    assert_eq!(
        checked(owner.witness.current()),
        Some(receipt.genesis_frame_anchor)
    );
    for child in &genesis.targets {
        assert!(checked(owner.snapshot(&child.scope)).checkpoint.is_some());
        assert_eq!(checked(owner.pending_inference(&child.scope)), None);
    }
    assert_eq!(
        held_journal_bytes(&mut owner, &target.0.join("children")),
        bytes
    );
    assert_eq!(source.model.0, 3);
}

#[test]
fn incomplete_or_corrupted_genesis_and_witness_ahead_never_repair_away_evidence() {
    let source = Source::new();
    let genesis = checked(source.prepare(children()));
    for mode in [
        "unacknowledged header",
        "unacknowledged partial",
        "acknowledged truncation",
        "corruption",
        "duplicate genesis",
        "witness ahead",
    ] {
        let target = Fixture::new();
        if mode.starts_with("unacknowledged") {
            let witness = FailOnce {
                inner: target.witness(),
                fail: Arc::new(AtomicBool::new(true)),
            };
            assert!(matches!(
                CellOwnerJournalV1::open_with_split_genesis(
                    target.file("children"),
                    witness,
                    genesis.clone(),
                    /*max_records*/ 64
                ),
                Err(CellExecutionError::CommitUncertain)
            ));
            checked(
                target
                    .file("children")
                    .set_len(if mode == "unacknowledged header" {
                        72
                    } else {
                        74
                    }),
            );
        } else {
            let owner = checked(TraceJournal::open_with_split_genesis(
                target.file("children"),
                target.witness(),
                genesis.clone(),
                /*max_records*/ 64,
            ));
            let anchor = checked(owner.split_genesis_receipt()).genesis_frame_anchor;
            drop(owner);
            match mode {
                "acknowledged truncation" => checked(target.file("children").set_len(72)),
                "corruption" => {
                    let mut bytes = checked(fs::read(target.0.join("children")));
                    let last = bytes.len() - 1;
                    bytes[last] ^= 1;
                    checked(fs::write(target.0.join("children"), bytes));
                }
                "duplicate genesis" => {
                    let mut bytes = checked(fs::read(target.0.join("children")));
                    let repeated_anchor =
                        checked(next_anchor(&bytes[..72], Some(anchor), &genesis.payload));
                    bytes.extend_from_slice(&(genesis.payload.len() as u32).to_be_bytes());
                    bytes.extend_from_slice(&genesis.payload);
                    bytes.extend_from_slice(repeated_anchor.checkpoint_digest.as_array());
                    checked(fs::write(target.0.join("children"), bytes));
                }
                "witness ahead" => checked(target.witness().compare_and_swap(
                    Some(anchor),
                    JournalAnchor {
                        sequence: anchor.sequence + 1,
                        checkpoint_digest: d("missing-frame"),
                    },
                )),
                _ => panic!("unexpected test mode"),
            }
        }
        let bytes = checked(fs::read(target.0.join("children")));
        let witness_bytes = checked(fs::read(target.0.join("witness")));
        let expected = match mode {
            "unacknowledged header" | "unacknowledged partial" => {
                CellExecutionError::CommitUncertain
            }
            "corruption" | "duplicate genesis" => CellExecutionError::JournalCorrupt,
            _ => CellExecutionError::AcknowledgedHistoryMissing,
        };
        assert_eq!(
            TraceJournal::reopen_with_split_genesis(
                target.file("children"),
                target.witness(),
                source.spec.clone(),
                genesis.targets.clone(),
                genesis.identity(),
                /*max_records*/ 64
            )
            .err(),
            Some(expected),
            "{mode}"
        );
        assert_eq!(
            checked(fs::read(target.0.join("children"))),
            bytes,
            "{mode}"
        );
        assert_eq!(
            checked(fs::read(target.0.join("witness"))),
            witness_bytes,
            "{mode}"
        );
    }
}

#[test]
fn migration_is_not_a_decision_but_successor_history_survives_cold_reopen() {
    let source = Source::new();
    let genesis = checked(source.prepare(children()));
    let target = Fixture::new();
    let mut owner = checked(TraceJournal::open_with_split_genesis(
        target.file("children"),
        target.witness(),
        genesis.clone(),
        /*max_records*/ 64,
    ));
    let migration = checked(owner.split_genesis_receipt());
    let child = &genesis.targets[0];
    let invalid = CellHistoricalCheckpointQueryV1 {
        commit_frame_anchor: migration.genesis_frame_anchor,
        scope: child.scope.clone(),
        operation_id: migration.operation_id.clone(),
        semantic_request_digest: d("migration-is-not-a-decision"),
    };
    assert_eq!(
        owner.witnessed_history(&[invalid]),
        Err(CellExecutionError::OperationConflict)
    );
    assert_eq!(checked(owner.split_genesis_receipt()), migration);
    let encoder = RawEncoder::default();
    let mut model = Echo::default();
    let receipt = commit(
        &mut owner,
        &child.definition,
        &encoder,
        &mut model,
        raw_input(child, "first-decision", /*time*/ 13, &[3, 1]),
    );
    let observed = checked(owner.witnessed_checkpoint(
        &child.scope,
        &receipt.operation_id,
        receipt.semantic_request_digest,
    ));
    let query = CellHistoricalCheckpointQueryV1 {
        commit_frame_anchor: observed.shared_frame_anchor,
        scope: child.scope.clone(),
        operation_id: receipt.operation_id.clone(),
        semantic_request_digest: receipt.semantic_request_digest,
    };
    commit(
        &mut owner,
        &child.definition,
        &encoder,
        &mut model,
        raw_input(child, "second-decision", /*time*/ 17, &[2, 4]),
    );
    let history = checked(owner.witnessed_history(&[query.clone()]));
    assert_eq!(
        history.checkpoints,
        vec![CellHistoricalCheckpointV1 {
            commit_frame_anchor: observed.shared_frame_anchor,
            partition_snapshot: observed.partition_snapshot,
            receipt,
        }]
    );
    assert_eq!(checked(owner.split_genesis_receipt()), migration);
    drop(owner);
    let bytes = checked(fs::read(target.0.join("children")));
    let witness_bytes = checked(fs::read(target.0.join("witness")));
    let mut reopened = checked(TraceJournal::reopen_with_split_genesis(
        target.file("children"),
        target.witness(),
        source.spec,
        genesis.targets.clone(),
        genesis.identity(),
        /*max_records*/ 64,
    ));
    assert_eq!(checked(reopened.split_genesis_receipt()), migration);
    assert_eq!(checked(reopened.witnessed_history(&[query])), history);
    assert_eq!(
        held_journal_bytes(&mut reopened, &target.0.join("children")),
        bytes
    );
    assert_eq!(
        held_witness_bytes(&mut reopened.witness, &target.0.join("witness")),
        witness_bytes
    );
    assert_eq!(model.0, 2);
}

#[test]
fn reset_source_uses_dynamic_frontier_and_epoch_with_original_definition_table() {
    let mut source = Source::new();
    checked(source.journal.reset_at_frontier(
        &source.spec.scope,
        d("reset-frontier"),
        /*writer_epoch*/ 2,
    ));
    let mut input = raw_input(&source.spec, "after-reset", /*time*/ 20, &[1, 2, 3, 4]);
    input.source_frontier = d("reset-frontier");
    commit(
        &mut source.journal,
        &source.spec.definition,
        &source.encoder,
        &mut source.model,
        input.clone(),
    );
    source.last = input;
    assert_eq!(
        source.prepare(children()),
        Err(CellExecutionError::IncompatibleBundle)
    );
    let mut targets = children();
    for child in &mut targets {
        child.partition.source_frontier = d("reset-frontier");
        child.partition.writer_epoch = 2;
    }
    let genesis = checked(source.prepare(targets));
    let target = Fixture::new();
    let owner = checked(TraceJournal::open_with_split_genesis(
        target.file("children"),
        target.witness(),
        genesis.clone(),
        /*max_records*/ 64,
    ));
    let expected: Vec<_> = genesis
        .targets
        .iter()
        .map(|child| checked(owner.snapshot(&child.scope)))
        .collect();
    for snapshot in &expected {
        assert_eq!(
            (snapshot.source_frontier, snapshot.writer_epoch),
            (d("reset-frontier"), 2)
        );
    }
    drop(owner);
    let reopened = checked(TraceJournal::reopen_with_split_genesis(
        target.file("children"),
        target.witness(),
        source.spec.clone(),
        genesis.targets.clone(),
        genesis.identity(),
        /*max_records*/ 64,
    ));
    let actual: Vec<_> = genesis
        .targets
        .iter()
        .map(|child| checked(reopened.snapshot(&child.scope)))
        .collect();
    assert_eq!(actual, expected);
    assert_eq!(source.spec.writer_epoch, 1);
    assert_eq!(source.model.0, 4);
}
