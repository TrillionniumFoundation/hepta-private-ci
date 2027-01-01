//! Real two-partition journal warm clone and same-process drop/reopen controls.
use super::*;
use crate::cell_journal::tests::journal_bytes;
use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;

type Spec = CellJournalPartitionV1<Kernel>;

#[path = "cell_phase_belief_process_tests.rs"]
mod process;

fn source_spec(config: &Definition) -> Spec {
    Spec {
        scope: scope("run1"),
        definition: config.clone(),
        source_frontier: d("frontier"),
        writer_epoch: 1,
    }
}

fn child(name: &str, generation: u64, bytes: &[u8], clock: Digest32, parent: Digest32) -> Spec {
    let base = phase_definition(NUMERIC);
    let generation = checked(Generation::new(generation));
    let native = checked(PhaseBeliefConfigV1::parse_numeric(
        bytes,
        base.runtime.normalization_digest,
        generation,
        d("runtime"),
        clock,
    ));
    let mut runtime = base.runtime;
    runtime.config_id = id(&format!("config-{name}"));
    runtime.generation = generation;
    runtime.calibration.generation = generation;
    runtime.native_config_digest = native.digest();
    runtime.weights_digest = native.model_digest();
    runtime.head_digest = native.model_digest();
    let mut scope = scope("run1");
    scope.cell_id = id(name);
    let definition = CellDefinitionV1 {
        cell_id: scope.cell_id.clone(),
        bundle_digest: d(&format!("bundle-{name}")),
        state_schema_digest: base.state_schema_digest,
        runtime,
        native,
        candidates: base.candidates,
        max_input_bytes: base.max_input_bytes,
        max_queue_age_micros: base.max_queue_age_micros,
        max_resident_bytes: base.max_resident_bytes,
    };
    let (mut role, metrics) = super::super::roles::describe(&definition, CellRoleV1::Predictor);
    role.scope_digest = scope.digest();
    role.lineage_digest = parent;
    role.capability_profile.update_mode = CellUpdateModeV1::InferenceOnly;
    let definition = checked(definition.bind_role(CellFamilyV1::Prediction, &scope, role, metrics));
    Spec {
        scope,
        definition,
        source_frontier: d("frontier"),
        writer_epoch: 1,
    }
}

fn retained(fixture: &Fixture) -> (Vec<u8>, Vec<u8>) {
    (
        checked(std::fs::read(fixture.0.join(JOURNAL))),
        checked(std::fs::read(fixture.0.join("witness"))),
    )
}

// Read complete bytes through the current exclusive owner without reopening.
fn retained_owner(owner: &mut Journal) -> (Vec<u8>, Vec<u8>) {
    (
        journal_bytes(owner),
        checked(owner.witness.snapshot_bytes()),
    )
}

fn child_request(
    spec: &Spec,
    operation: &str,
    time: u64,
    observations: [u8; 2],
) -> CellStepInputV1 {
    let mut input = request(operation, time, observations);
    input.scope = spec.scope.clone();
    input.source_frontier = spec.source_frontier;
    input
}

#[test]
fn phase_clone_preserves_full_state_and_replays_independent_children() {
    let fixture = Fixture::new();
    let children_fixture = Fixture::new();
    let definition = phase_definition(NUMERIC);
    let encoder = Encoder(Cell::new(/*value*/ 0));
    let mut transport = Transport::default();
    let mut parent = checked(open(&fixture, definition.clone()));
    let start = (1_u64 << 63) + 17;
    commit(
        &mut parent,
        &definition,
        &encoder,
        &mut transport,
        request("parent-one", start, [2, 1]),
    );
    let source_receipt = commit(
        &mut parent,
        &definition,
        &encoder,
        &mut transport,
        request("parent-two", start + 400_000, [1, 0]),
    );
    let source = source_spec(&definition);
    let saved_parent = checked(parent.snapshot(&source.scope));
    let p = saved_parent
        .checkpoint
        .as_ref()
        .unwrap_or_else(|| panic!("missing parent"));
    let targets = vec![
        child("left", 2, NUMERIC, d("clock-epoch"), p.digest()),
        child("right", 2, NUMERIC, d("clock-epoch"), p.digest()),
    ];
    let original = retained_owner(&mut parent);
    let genesis = checked(parent.prepare_phase_clone_genesis(
        &source.scope,
        &source_receipt.operation_id,
        source_receipt.semantic_request_digest,
        id("clone"),
        targets.clone(),
    ));
    let identity = genesis.identity();
    assert_eq!(retained_owner(&mut parent), original);
    assert_eq!(checked(parent.snapshot(&source.scope)), saved_parent);
    let mut owner = checked(Journal::open_with_phase_clone_genesis(
        children_fixture.file(JOURNAL),
        children_fixture.witness(),
        genesis,
        /*max_records*/ 64,
    ));
    let receipt = checked(owner.phase_clone_genesis_receipt());
    assert_eq!(
        (
            receipt.source_checkpoint_digest,
            receipt.source_operation_id.clone(),
            receipt.source_request_digest
        ),
        (
            p.digest(),
            source_receipt.operation_id,
            source_receipt.semantic_request_digest
        )
    );
    let mut initial = Vec::new();
    for target in &targets {
        let snapshot = checked(owner.snapshot(&target.scope));
        let state = snapshot
            .checkpoint
            .as_ref()
            .unwrap_or_else(|| panic!("missing child"));
        assert_eq!(
            (
                state.probability_bits(),
                state.monotonic_micros(),
                state.sequence()
            ),
            (p.probability_bits(), p.monotonic_micros(), p.sequence())
        );
        assert_ne!(state.digest(), p.digest());
        initial.push(snapshot);
    }
    assert_ne!(initial[0].checkpoint, initial[1].checkpoint);
    let saved_bytes = retained_owner(&mut owner);
    drop(owner);
    let mut owner = checked(Journal::reopen_with_phase_clone_genesis(
        children_fixture.file(JOURNAL),
        children_fixture.witness(),
        source.clone(),
        targets.clone(),
        identity,
        /*max_records*/ 64,
    ));
    assert_eq!(checked(owner.phase_clone_genesis_receipt()), receipt);
    assert_eq!(
        targets
            .iter()
            .map(|target| checked(owner.snapshot(&target.scope)))
            .collect::<Vec<_>>(),
        initial
    );
    assert_eq!(retained_owner(&mut owner), saved_bytes);
    let left_input = child_request(&targets[0], "left-step", start + 900_000, [2, 2]);
    let left_receipt = commit(
        &mut owner,
        &targets[0].definition,
        &encoder,
        &mut transport,
        left_input.clone(),
    );
    assert_eq!(checked(owner.snapshot(&targets[1].scope)), initial[1]);
    let right_input = child_request(&targets[1], "right-step", start + 900_000, [0, 0]);
    commit(
        &mut owner,
        &targets[1].definition,
        &encoder,
        &mut transport,
        right_input,
    );
    let saved = targets
        .iter()
        .map(|target| checked(owner.snapshot(&target.scope)))
        .collect::<Vec<_>>();
    assert_ne!(
        saved[0]
            .checkpoint
            .as_ref()
            .map(PhaseBeliefCheckpointV1::probability_bits),
        saved[1]
            .checkpoint
            .as_ref()
            .map(PhaseBeliefCheckpointV1::probability_bits)
    );
    let saved_bytes = retained_owner(&mut owner);
    drop(owner);
    let mut owner = checked(Journal::reopen_with_phase_clone_genesis(
        children_fixture.file(JOURNAL),
        children_fixture.witness(),
        source.clone(),
        targets.clone(),
        identity,
        /*max_records*/ 64,
    ));
    assert_eq!(
        targets
            .iter()
            .map(|target| checked(owner.snapshot(&target.scope)))
            .collect::<Vec<_>>(),
        saved
    );
    assert_eq!(checked(owner.phase_clone_genesis_receipt()), receipt);
    assert_eq!(retained_owner(&mut owner), saved_bytes);
    let counts = (encoder.0.get(), transport.calls);
    let replay = checked(enter_cell_step(
        &targets[0].definition,
        &owner,
        &CellRoleEncoderV1(&encoder),
        left_input,
        start + 1_000_000,
    ));
    let CellStepEntryV1::Replayed(replayed) = replay else {
        panic!("child redispatched")
    };
    assert_eq!(*replayed, left_receipt);
    assert_eq!((encoder.0.get(), transport.calls), counts);
    assert_eq!(retained_owner(&mut parent), original);
    assert_eq!(checked(parent.snapshot(&source.scope)), saved_parent);
    // This is a shadow clone: the original remains writable in its own scope.
    commit(
        &mut parent,
        &definition,
        &encoder,
        &mut transport,
        request("parent-after-clone", start + 1_100_000, [1, 1]),
    );
    assert_eq!(
        targets
            .iter()
            .map(|target| checked(owner.snapshot(&target.scope)))
            .collect::<Vec<_>>(),
        saved
    );
}

#[test]
fn phase_clone_rejects_incompatible_children_and_retained_source_without_mutation() {
    let fixture = Fixture::new();
    let children_fixture = Fixture::new();
    let definition = phase_definition(NUMERIC);
    let encoder = Encoder(Cell::new(/*value*/ 0));
    let mut transport = Transport::default();
    let mut parent = checked(open(&fixture, definition.clone()));
    let receipt = commit(
        &mut parent,
        &definition,
        &encoder,
        &mut transport,
        request("source", /*time*/ 10, [2, 0]),
    );
    let source = source_spec(&definition);
    let snapshot = checked(parent.snapshot(&source.scope));
    let checkpoint = snapshot
        .checkpoint
        .as_ref()
        .unwrap_or_else(|| panic!("missing parent"))
        .digest();
    let left = child("left", 2, NUMERIC, d("clock-epoch"), checkpoint);
    let mut numeric: serde_json::Value = checked(serde_json::from_slice(NUMERIC));
    numeric["rate_bits"] = serde_json::json!(2.0_f32.to_bits());
    let changed = checked(serde_json::to_vec(&numeric));
    let invalid = [
        child("right", 2, &changed, d("clock-epoch"), checkpoint),
        child("right", 1, NUMERIC, d("clock-epoch"), checkpoint),
        child("right", 2, NUMERIC, d("other-clock"), checkpoint),
        child(
            "right",
            2,
            NUMERIC,
            d("clock-epoch"),
            d("unwitnessed-parent"),
        ),
    ];
    let before = retained_owner(&mut parent);
    for right in invalid {
        assert!(
            parent
                .prepare_phase_clone_genesis(
                    &source.scope,
                    &receipt.operation_id,
                    receipt.semantic_request_digest,
                    id("clone"),
                    vec![left.clone(), right]
                )
                .is_err()
        );
        assert_eq!(
            (
                retained_owner(&mut parent),
                checked(parent.snapshot(&source.scope))
            ),
            (before.clone(), snapshot.clone())
        );
    }
    let targets = vec![
        left,
        child("right", 2, NUMERIC, d("clock-epoch"), checkpoint),
    ];
    let genesis = checked(parent.prepare_phase_clone_genesis(
        &source.scope,
        &receipt.operation_id,
        receipt.semantic_request_digest,
        id("clone"),
        targets.clone(),
    ));
    let identity = genesis.identity();
    let owner = checked(Journal::open_with_phase_clone_genesis(
        children_fixture.file(JOURNAL),
        children_fixture.witness(),
        genesis,
        /*max_records*/ 64,
    ));
    let saved = targets
        .iter()
        .map(|target| checked(owner.snapshot(&target.scope)))
        .collect::<Vec<_>>();
    drop(owner);
    let before = retained(&children_fixture);
    let mut wrong_frontier = source.clone();
    wrong_frontier.source_frontier = d("wrong-source-frontier");
    let mut wrong_weights = source.clone();
    wrong_weights.definition = phase_definition(&changed);
    for wrong in [wrong_frontier, wrong_weights] {
        assert!(
            Journal::reopen_with_phase_clone_genesis(
                children_fixture.file(JOURNAL),
                children_fixture.witness(),
                wrong,
                targets.clone(),
                identity,
                /*max_records*/ 64
            )
            .is_err()
        );
        assert_eq!(retained(&children_fixture), before);
    }
    let owner = checked(Journal::reopen_with_phase_clone_genesis(
        children_fixture.file(JOURNAL),
        children_fixture.witness(),
        source,
        targets.clone(),
        identity,
        /*max_records*/ 64,
    ));
    assert_eq!(
        targets
            .iter()
            .map(|target| checked(owner.snapshot(&target.scope)))
            .collect::<Vec<_>>(),
        saved
    );
}

#[test]
fn phase_clone_requires_current_committed_source_and_refuses_pending_parent() {
    let fixture = Fixture::new();
    let definition = phase_definition(NUMERIC);
    let encoder = Encoder(Cell::new(/*value*/ 0));
    let mut transport = Transport::default();
    let mut parent = checked(open(&fixture, definition.clone()));
    let old = commit(
        &mut parent,
        &definition,
        &encoder,
        &mut transport,
        request("old", /*time*/ 10, [2, 1]),
    );
    let current = commit(
        &mut parent,
        &definition,
        &encoder,
        &mut transport,
        request("current", /*time*/ 100_010, [1, 0]),
    );
    let snapshot = checked(parent.snapshot(&scope("run1")));
    let checkpoint = snapshot
        .checkpoint
        .as_ref()
        .unwrap_or_else(|| panic!("missing parent"))
        .digest();
    let targets = vec![
        child("left", 2, NUMERIC, d("clock-epoch"), checkpoint),
        child("right", 2, NUMERIC, d("clock-epoch"), checkpoint),
    ];
    let before = retained_owner(&mut parent);
    for (operation, digest) in [
        (&old.operation_id, old.semantic_request_digest),
        (&current.operation_id, d("wrong-request")),
    ] {
        assert!(
            parent
                .prepare_phase_clone_genesis(
                    &scope("run1"),
                    operation,
                    digest,
                    id("clone"),
                    targets.clone()
                )
                .is_err()
        );
        assert_eq!(
            (
                retained_owner(&mut parent),
                checked(parent.snapshot(&scope("run1")))
            ),
            (before.clone(), snapshot.clone())
        );
    }
    let prepared = checked(prepare_cell_step(
        &definition,
        &parent,
        &CellRoleEncoderV1(&encoder),
        request("pending", /*time*/ 200_010, [1, 1]),
        /*now_micros*/ 200_010,
    ));
    let admission = checked(crate::cell_inference::admission_for_step(
        &prepared, /*now_micros*/ 200_011,
    ));
    checked(parent.admit_inference(admission));
    let pending = checked(parent.pending_inference(&scope("run1")));
    let before = retained_owner(&mut parent);
    assert_eq!(
        parent.prepare_phase_clone_genesis(
            &scope("run1"),
            &current.operation_id,
            current.semantic_request_digest,
            id("clone"),
            targets
        ),
        Err(CellExecutionError::InferencePending)
    );
    assert_eq!(
        (
            retained_owner(&mut parent),
            checked(parent.snapshot(&scope("run1"))),
            checked(parent.pending_inference(&scope("run1")))
        ),
        (before, snapshot, pending)
    );
    assert_eq!(transport.calls, 2);
}

#[path = "cell_phase_belief_parent_process_tests.rs"]
mod process_tests;

#[path = "cell_phase_forecast_tests.rs"]
mod forecast;

#[cfg(feature = "hia-native")]
#[path = "cell_phase_belief_hia_tests.rs"]
mod hia_native;
