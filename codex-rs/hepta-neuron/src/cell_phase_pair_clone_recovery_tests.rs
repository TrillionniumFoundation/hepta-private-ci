//! Retained identity/witness recovery and full nested payload rejection.
use super::*;
use crate::cell_journal_codec::Reader;
use pretty_assertions::assert_eq;

#[test]
fn phase_pair_clone_cold_restore_rejects_wrong_bindings_and_witness_without_writes() {
    let fixture = Fixture::new();
    let children_fixture = Fixture::new();
    let source = source_spec();
    let encoder = Encoder(Cell::new(/*value*/ 0));
    let mut transport = Transport::default();
    let mut parent = open_parent(&fixture, &source);
    let source_receipt = commit(
        &mut parent,
        &source,
        &encoder,
        &mut transport,
        request("source", START, [2, 0], Goal::Slow),
    );
    let snapshot = checked(parent.snapshot(&source.scope));
    let checkpoint = snapshot
        .checkpoint
        .as_ref()
        .unwrap_or_else(|| panic!("missing source"))
        .digest();
    let targets = vec![
        child(&source, "left", checkpoint),
        child(&source, "right", checkpoint),
    ];
    let genesis = checked(parent.prepare_phase_pair_clone_genesis(
        &source.scope,
        &source_receipt.operation_id,
        source_receipt.semantic_request_digest,
        id("clone"),
        targets.clone(),
    ));
    let identity = genesis.identity();
    let owner = checked(Journal::open_with_phase_pair_clone_genesis(
        children_fixture.file(JOURNAL),
        children_fixture.witness(),
        genesis,
        /*max_records*/ 64,
    ));
    let receipt = checked(owner.phase_pair_clone_genesis_receipt());
    let saved = targets
        .iter()
        .map(|target| checked(owner.snapshot(&target.scope)))
        .collect::<Vec<_>>();
    drop(owner);
    let before = retained(&children_fixture);
    let mut wrong_source = source.clone();
    wrong_source.source_frontier = d("wrong-source-frontier");
    let mut wrong_target = targets.clone();
    wrong_target[1].writer_epoch += 1;
    for (label, supplied_source, supplied_targets, supplied_identity) in [
        ("source", wrong_source, targets.clone(), identity),
        ("target", source.clone(), wrong_target, identity),
        (
            "identity",
            source.clone(),
            targets.clone(),
            d("wrong-genesis"),
        ),
    ] {
        assert!(
            Journal::reopen_with_phase_pair_clone_genesis(
                children_fixture.file(JOURNAL),
                children_fixture.witness(),
                supplied_source,
                supplied_targets,
                supplied_identity,
                /*max_records*/ 64,
            )
            .is_err(),
            "{label}"
        );
        assert_eq!(retained(&children_fixture), before, "{label}");
    }
    // A witness copied from another real owner cannot authenticate this journal.
    let mismatch = Fixture::new();
    checked(std::fs::write(mismatch.0.join(JOURNAL), &before.0));
    checked(std::fs::write(
        mismatch.0.join("witness"),
        &retained_owner(&mut parent).1,
    ));
    let mismatch_before = retained(&mismatch);
    assert!(
        Journal::reopen_with_phase_pair_clone_genesis(
            mismatch.file(JOURNAL),
            mismatch.witness(),
            source.clone(),
            targets.clone(),
            identity,
            /*max_records*/ 64,
        )
        .is_err()
    );
    assert_eq!(retained(&mismatch), mismatch_before);
    // The acknowledged genesis must be present in full; no tail repair is legal.
    let truncated = Fixture::new();
    checked(std::fs::write(
        truncated.0.join(JOURNAL),
        &before.0[..before.0.len() - 1],
    ));
    checked(std::fs::write(truncated.0.join("witness"), &before.1));
    let truncated_before = retained(&truncated);
    assert!(
        Journal::reopen_with_phase_pair_clone_genesis(
            truncated.file(JOURNAL),
            truncated.witness(),
            source.clone(),
            targets.clone(),
            identity,
            /*max_records*/ 64,
        )
        .is_err()
    );
    assert_eq!(retained(&truncated), truncated_before);
    let owner = checked(Journal::reopen_with_phase_pair_clone_genesis(
        children_fixture.file(JOURNAL),
        children_fixture.witness(),
        source,
        targets.clone(),
        identity,
        /*max_records*/ 64,
    ));
    assert_eq!(checked(owner.phase_pair_clone_genesis_receipt()), receipt);
    assert_eq!(
        targets
            .iter()
            .map(|target| checked(owner.snapshot(&target.scope)))
            .collect::<Vec<_>>(),
        saved
    );
    assert_eq!(retained(&children_fixture), before);
    assert_eq!((encoder.0.get(), transport.calls), (1, 1));
    save_evidence(
        "clone-cold-refusals",
        &[
            ("source", &fixture),
            ("children", &children_fixture),
            ("wrong-witness", &mismatch),
            ("truncated", &truncated),
        ],
        &format!("receipt={receipt:?}\nsnapshots={saved:?}\n"),
    );
}

#[test]
fn phase_pair_clone_rejects_trailing_and_mismatched_nested_program_without_writes() {
    let fixture = Fixture::new();
    let source = source_spec();
    let encoder = Encoder(Cell::new(/*value*/ 0));
    let mut transport = Transport::default();
    let mut parent = open_parent(&fixture, &source);
    commit(
        &mut parent,
        &source,
        &encoder,
        &mut transport,
        request("first", START, [2, 1], Goal::Fast),
    );
    let receipt = commit(
        &mut parent,
        &source,
        &encoder,
        &mut transport,
        request("source", START + 400_000, [1, 0], Goal::Slow),
    );
    let snapshot = checked(parent.snapshot(&source.scope));
    let checkpoint = snapshot
        .checkpoint
        .as_ref()
        .unwrap_or_else(|| panic!("missing source"));
    let targets = vec![
        child(&source, "left", checkpoint.digest()),
        child(&source, "right", checkpoint.digest()),
    ];
    let genesis = checked(parent.prepare_phase_pair_clone_genesis(
        &source.scope,
        &receipt.operation_id,
        receipt.semantic_request_digest,
        id("clone"),
        targets,
    ));
    let program = checked(ProgramCellConfigV1::parse_numeric(
        SELECTOR,
        source.definition.runtime.normalization_digest,
        source.definition.runtime.generation,
    ));
    let mut tick = CellKernelTickV1 {
        scope_digest: source.scope.digest(),
        objective_digest: source.definition.native.role().objective_digest,
        body_digest: source.definition.bundle_digest,
        ndu_digest: d("ndu"),
        input_digest: d("input"),
        sequence: 1,
        monotonic_micros: checkpoint.monotonic_micros(),
        drive_q24: vec![0, 0, Q],
        prediction_q24: vec![0; 3],
    };
    let (wrong_sequence, _) = checked(program.step(&tick, None));
    tick.sequence = 2;
    tick.monotonic_micros += 1;
    let (wrong_time, _) = checked(program.step(&tick, Some(&wrong_sequence)));
    // Fixed two-target tail: count then (scope, definition, frontier, epoch).
    let end = genesis.payload.len() - (8 + 2 * (3 * 32 + 8));
    let start = end - wrong_sequence.bounded_encoded_bytes();
    let mut read = Reader(&genesis.payload[start..end]);
    let original = checked(ProgramCellCheckpointV1::decode_clone_source(
        &mut read, &program,
    ));
    checked(read.finish());
    assert_eq!(
        (
            original.sequence(),
            original.monotonic_micros(),
            original.state_bits()
        ),
        (
            checkpoint.sequence(),
            checkpoint.monotonic_micros(),
            checkpoint.program_state_bits()
        )
    );
    let mut cases = Vec::new();
    for (label, replacement) in [
        ("inner-sequence", wrong_sequence),
        ("inner-time", wrong_time),
    ] {
        let mut encoded = Vec::new();
        replacement.encode_clone_source(&mut encoded);
        assert_eq!(encoded.len(), end - start);
        // Each inner checkpoint is produced by the real Program transition and
        // self-consistent; it is incompatible with this witnessed outer Pair.
        let mut read = Reader(&encoded);
        assert_eq!(
            checked(ProgramCellCheckpointV1::decode_clone_source(
                &mut read, &program
            )),
            replacement
        );
        checked(read.finish());
        let mut bad = genesis.clone();
        bad.payload[start..end].copy_from_slice(&encoded);
        cases.push((label, bad));
    }
    let mut trailing = genesis.clone();
    trailing.payload.push(0);
    cases.push(("trailing", trailing));
    let mut truncated = genesis.clone();
    truncated.payload.pop();
    cases.push(("truncated", truncated));
    let parent_before = retained_owner(&mut parent);
    let mut rejected = Vec::new();
    for (label, bad) in cases {
        let target_fixture = Fixture::new();
        let file = target_fixture.file(JOURNAL);
        let witness = target_fixture.witness();
        let before = retained(&target_fixture);
        assert!(
            Journal::open_with_phase_pair_clone_genesis(
                file, witness, bad, /*max_records*/ 64
            )
            .is_err(),
            "{label}"
        );
        assert_eq!(retained(&target_fixture), before, "{label}");
        assert_eq!(
            (
                retained_owner(&mut parent),
                checked(parent.snapshot(&source.scope))
            ),
            (parent_before.clone(), snapshot.clone())
        );
        rejected.push(label);
    }
    assert_eq!((encoder.0.get(), transport.calls), (2, 2));
    save_evidence(
        "clone-nested-refusals",
        &[("source", &fixture)],
        &format!("rejected={rejected:?}\nsource={snapshot:?}\nreceipt={receipt:?}\n"),
    );
}
