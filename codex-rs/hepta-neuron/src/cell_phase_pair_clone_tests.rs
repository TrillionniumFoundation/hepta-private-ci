//! Real owner/witness shadow clones. Inherited frontiers are one shared past,
//! not additional completed actions, resource use, or execution budgets.
use super::*;
use crate::cell_journal::tests::journal_bytes;
use codex_hepta_types::CellRoleV1;
use codex_hepta_types::CellUpdateModeV1;
use pretty_assertions::assert_eq;

type Kernel = CellRoleKernelV1<PhasePairProgramConfigV1>;
type Spec = CellJournalPartitionV1<Kernel>;
type Journal = CellOwnerJournalV1<FileAnchorWitnessStore, Kernel>;

#[path = "cell_phase_pair_clone_rejection_tests.rs"]
mod rejection;

#[path = "cell_phase_pair_clone_recovery_tests.rs"]
mod recovery;

#[path = "cell_phase_pair_clone_value_tests.rs"]
mod value;

#[path = "cell_population_pair_clone_tests.rs"]
mod population;

fn source_spec() -> Spec {
    let definition = pair_definition(NUMERIC);
    let (mut role, metrics) = super::super::roles::describe(&definition, CellRoleV1::Predictor);
    role.capability_profile.update_mode = CellUpdateModeV1::InferenceOnly;
    Spec {
        scope: scope("run1"),
        definition: checked(definition.bind_role(
            CellFamilyV1::Prediction,
            &scope("run1"),
            role,
            metrics,
        )),
        source_frontier: d("frontier"),
        writer_epoch: 1,
    }
}

fn open_parent(fixture: &Fixture, source: &Spec) -> Journal {
    checked(Journal::open(
        fixture.file(JOURNAL),
        fixture.witness(),
        vec![source.clone()],
        /*max_records*/ 64,
    ))
}

fn target_with(
    source: &Spec,
    name: &str,
    generation: u64,
    native: PhasePairProgramConfigV1,
    parent: Digest32,
) -> Spec {
    let base = &source.definition;
    let mut runtime = base.runtime.clone();
    runtime.config_id = id(&format!("config-{name}"));
    runtime.generation = checked(Generation::new(generation));
    runtime.calibration.generation = runtime.generation;
    runtime.native_config_digest = native.digest();
    runtime.weights_digest = native.model_digest();
    runtime.head_digest = native.model_digest();
    let mut scope = source.scope.clone();
    scope.cell_id = id(name);
    let definition = CellDefinitionV1 {
        cell_id: scope.cell_id.clone(),
        bundle_digest: d(&format!("bundle-{name}")),
        state_schema_digest: base.state_schema_digest,
        runtime,
        native,
        candidates: base.candidates.clone(),
        max_input_bytes: base.max_input_bytes,
        max_queue_age_micros: base.max_queue_age_micros,
        max_resident_bytes: base.max_resident_bytes,
    };
    let mut role = base.native.role().clone();
    role.cell_id = scope.cell_id.clone();
    role.scope_digest = scope.digest();
    role.generation = definition.runtime.generation;
    role.parameter_bundle_digest = definition.bundle_digest;
    role.lineage_digest = parent;
    let definition = checked(definition.bind_role(
        base.native.family(),
        &scope,
        role,
        base.native.metric_profile().clone(),
    ));
    Spec {
        scope,
        definition,
        source_frontier: source.source_frontier,
        writer_epoch: source.writer_epoch,
    }
}

fn child(source: &Spec, name: &str, parent: Digest32) -> Spec {
    let native = checked(PhasePairProgramConfigV1::parse_numeric(
        NUMERIC,
        SELECTOR,
        source.definition.runtime.normalization_digest,
        checked(Generation::new(/*value*/ 2)),
        source.definition.runtime.runtime_digest,
        d("pair-clock"),
    ));
    target_with(source, name, /*generation*/ 2, native, parent)
}

fn retained_owner(owner: &mut Journal) -> (Vec<u8>, Vec<u8>) {
    (
        journal_bytes(owner),
        checked(owner.witness.snapshot_bytes()),
    )
}

fn branch_request(
    spec: &Spec,
    operation: &str,
    time: u64,
    observations: [u8; 2],
    goal: Goal,
) -> CellStepInputV1 {
    let mut value = request(operation, time, observations, goal);
    value.scope = spec.scope.clone();
    value.source_frontier = spec.source_frontier;
    value
}

fn commit(
    owner: &mut Journal,
    spec: &Spec,
    encoder: &Encoder,
    transport: &mut Transport,
    input: CellStepInputV1,
) -> CellDecisionReceiptV1 {
    let now = input.monotonic_micros;
    let prepared = checked(prepare_cell_step(
        &spec.definition,
        owner,
        &CellRoleEncoderV1(encoder),
        input,
        now,
    ));
    let inferred = checked(infer_cell(prepared, owner, transport, now + 1));
    let proposal = checked(decide_cell(inferred, now + 2));
    checked(commit_cell_step(owner, proposal, now + 3))
}

#[test]
fn phase_pair_clone_preserves_joint_program_and_independent_next_ticks() {
    let fixture = Fixture::new();
    let children_fixture = Fixture::new();
    let source = source_spec();
    let encoder = Encoder(Cell::new(/*value*/ 0));
    let mut transport = Transport::default();
    let mut parent = open_parent(&fixture, &source);
    commit(
        &mut parent,
        &source,
        &encoder,
        &mut transport,
        request("parent-one", START, [2, 1], Goal::Fast),
    );
    let source_receipt = commit(
        &mut parent,
        &source,
        &encoder,
        &mut transport,
        request("parent-two", START + 400_000, [1, 0], Goal::Slow),
    );
    let saved_parent = checked(parent.snapshot(&source.scope));
    let p = saved_parent
        .checkpoint
        .as_ref()
        .unwrap_or_else(|| panic!("missing parent"));
    assert_eq!(
        (p.sequence(), p.monotonic_micros(), p.program_state_bits()),
        (2, START + 400_000, &[1][..])
    );
    assert!(
        p.probability_bits()
            .windows(2)
            .any(|pair| pair[0] != pair[1])
    );
    assert!(p.probability_bits().iter().any(|&bits| {
        let probability = f64::from_bits(bits);
        probability * Q as f64 != (probability * Q as f64).round()
    }));
    let targets = vec![
        child(&source, "left", p.digest()),
        child(&source, "right", p.digest()),
    ];
    let original = retained_owner(&mut parent);
    let genesis = checked(parent.prepare_phase_pair_clone_genesis(
        &source.scope,
        &source_receipt.operation_id,
        source_receipt.semantic_request_digest,
        id("clone"),
        targets.clone(),
    ));
    let identity = genesis.identity();
    assert_eq!((encoder.0.get(), transport.calls), (2, 2));
    assert_eq!(retained_owner(&mut parent), original);
    assert_eq!(checked(parent.snapshot(&source.scope)), saved_parent);
    let mut owner = checked(Journal::open_with_phase_pair_clone_genesis(
        children_fixture.file(JOURNAL),
        children_fixture.witness(),
        genesis,
        /*max_records*/ 64,
    ));
    let receipt = checked(owner.phase_pair_clone_genesis_receipt());
    assert_eq!(
        (
            receipt.source_checkpoint_digest,
            &receipt.source_operation_id,
            receipt.source_request_digest
        ),
        (
            p.digest(),
            &source_receipt.operation_id,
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
                state.program_state_bits(),
                state.monotonic_micros(),
                state.sequence()
            ),
            (
                p.probability_bits(),
                p.program_state_bits(),
                p.monotonic_micros(),
                p.sequence()
            )
        );
        assert_ne!(state.digest(), p.digest());
        assert_eq!(
            checked(owner.lookup(
                &target.scope,
                &source_receipt.operation_id,
                source_receipt.semantic_request_digest
            )),
            None
        );
        initial.push(snapshot);
    }
    assert_ne!(initial[0].checkpoint, initial[1].checkpoint);
    assert_eq!(
        receipt.child_checkpoint_digests,
        initial
            .iter()
            .map(|snapshot| snapshot
                .checkpoint
                .as_ref()
                .unwrap_or_else(|| panic!("missing child"))
                .digest())
            .collect::<Vec<_>>()
    );
    let initial_bytes = retained_owner(&mut owner);
    drop(owner);
    let mut owner = checked(Journal::reopen_with_phase_pair_clone_genesis(
        children_fixture.file(JOURNAL),
        children_fixture.witness(),
        source.clone(),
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
        initial
    );
    assert_eq!(retained_owner(&mut owner), initial_bytes);
    assert_eq!((encoder.0.get(), transport.calls), (2, 2));
    let left_input = branch_request(
        &targets[0],
        "left-step",
        START + 900_000,
        [2, 2],
        Goal::Fast,
    );
    let left_receipt = commit(
        &mut owner,
        &targets[0],
        &encoder,
        &mut transport,
        left_input.clone(),
    );
    assert_eq!(checked(owner.snapshot(&targets[1].scope)), initial[1]);
    let right_receipt = commit(
        &mut owner,
        &targets[1],
        &encoder,
        &mut transport,
        branch_request(
            &targets[1],
            "right-step",
            START + 900_000,
            [2, 2],
            Goal::Keep,
        ),
    );
    let saved = targets
        .iter()
        .map(|target| checked(owner.snapshot(&target.scope)))
        .collect::<Vec<_>>();
    let left = saved[0]
        .checkpoint
        .as_ref()
        .unwrap_or_else(|| panic!("missing left"));
    let right = saved[1]
        .checkpoint
        .as_ref()
        .unwrap_or_else(|| panic!("missing right"));
    assert_eq!(left.probability_bits(), right.probability_bits());
    assert_eq!(
        (left.program_state_bits(), right.program_state_bits()),
        (&[0][..], &[1][..])
    );
    assert_eq!(
        (
            left.sequence(),
            right.sequence(),
            left.monotonic_micros(),
            right.monotonic_micros()
        ),
        (3, 3, START + 900_000, START + 900_000)
    );
    assert_eq!(retained_owner(&mut parent), original);
    assert_eq!(checked(parent.snapshot(&source.scope)), saved_parent);
    // The source remains writable, with its original immutable model and task.
    let parent_receipt = commit(
        &mut parent,
        &source,
        &encoder,
        &mut transport,
        request("parent-after-clone", START + 900_000, [2, 2], Goal::Keep),
    );
    let parent_final = checked(parent.snapshot(&source.scope));
    let continued = parent_final
        .checkpoint
        .as_ref()
        .unwrap_or_else(|| panic!("missing continued parent"));
    assert_eq!(
        (
            continued.probability_bits(),
            continued.program_state_bits(),
            continued.sequence(),
            continued.monotonic_micros()
        ),
        (
            right.probability_bits(),
            right.program_state_bits(),
            right.sequence(),
            right.monotonic_micros()
        )
    );
    assert_ne!(continued.digest(), right.digest());
    assert_eq!(
        targets
            .iter()
            .map(|target| checked(owner.snapshot(&target.scope)))
            .collect::<Vec<_>>(),
        saved
    );
    assert_eq!((encoder.0.get(), transport.calls), (5, 5));
    let saved_bytes = retained_owner(&mut owner);
    drop(owner);
    let owner = checked(Journal::reopen_with_phase_pair_clone_genesis(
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
    assert_eq!(checked(owner.phase_pair_clone_genesis_receipt()), receipt);
    assert_eq!(retained(&children_fixture), saved_bytes);
    let replay = checked(enter_cell_step(
        &targets[0].definition,
        &owner,
        &CellRoleEncoderV1(&encoder),
        left_input,
        START + 1_000_000,
    ));
    let CellStepEntryV1::Replayed(replayed) = replay else {
        panic!("child redispatched")
    };
    assert_eq!(*replayed, left_receipt);
    assert_eq!((encoder.0.get(), transport.calls), (5, 5));
    let model = source.definition.native.kernel().model_digest();
    assert!(
        targets
            .iter()
            .all(|target| target.definition.native.kernel().model_digest() == model)
    );
    save_evidence(
        "clone-independent-frontiers",
        &[("source", &fixture), ("children", &children_fixture)],
        &format!(
            "initial={initial:?}\nfinal={saved:?}\nparent={parent_final:?}\ngenesis={receipt:?}\nreceipts={:?}\nencoder_calls=5\ntransport_calls=5\n",
            (
                &source_receipt,
                &left_receipt,
                &right_receipt,
                &parent_receipt
            )
        ),
    );
}
