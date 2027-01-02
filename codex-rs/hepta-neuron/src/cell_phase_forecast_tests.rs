//! Functional typed-owner qualification, not device admission or measured risk.
use super::*;
use pretty_assertions::assert_eq;

const NOW: &[u8] = include_bytes!("../fixtures/phase_forecast_now_v1.json");
const DELAYED: &[u8] = include_bytes!("../fixtures/phase_forecast_delayed_v1.json");
const START: u64 = (1_u64 << 63) + 17;

fn with_objective(mut target: Spec, objective: Digest32) -> Spec {
    let old = target.definition;
    let native = old.native.kernel().clone();
    let mut role = old.native.role().clone();
    let mut metrics = old.native.metric_profile().clone();
    metrics.objective_digest = objective;
    role.objective_digest = objective;
    role.capability_profile.objective_digest = objective;
    role.capability_profile.evaluation_profile_digest = checked(metrics.content_digest());
    let definition = CellDefinitionV1 {
        cell_id: old.cell_id,
        bundle_digest: old.bundle_digest,
        state_schema_digest: old.state_schema_digest,
        runtime: old.runtime,
        native,
        candidates: old.candidates,
        max_input_bytes: old.max_input_bytes,
        max_queue_age_micros: old.max_queue_age_micros,
        max_resident_bytes: old.max_resident_bytes,
    };
    target.definition =
        checked(definition.bind_role(CellFamilyV1::Prediction, &target.scope, role, metrics));
    target
}

fn forecast_target(target: Spec) -> Spec {
    let objective = target
        .definition
        .native
        .kernel()
        .forecast_objective_digest();
    with_objective(target, objective)
}

fn forecast_request(target: &Spec, operation: &str, time: u64) -> CellStepInputV1 {
    let mut input = child_request(target, operation, time, [1, 1]);
    input.objective_digest = target.definition.native.role().objective_digest;
    input
}

// The ordinary decision pipeline executes the kernel. A second read-only call
// on that exact tick captures its numerical signal and must reproduce the full
// proposed checkpoint. It performs no second encoder/model/owner operation.
fn traced_commit(
    owner: &mut Journal,
    target: &Spec,
    encoder: &Encoder,
    transport: &mut Transport,
    input: CellStepInputV1,
) -> (CellDecisionReceiptV1, CellKernelSignalV1) {
    let now = input.monotonic_micros;
    let adapter = CellRoleEncoderV1(encoder);
    let prepared = checked(prepare_cell_step(
        &target.definition,
        owner,
        &adapter,
        input,
        now,
    ));
    let inferred = checked(infer_cell(prepared, owner, transport, now + 1));
    let proposal = checked(decide_cell(inferred, now + 2));
    let (checkpoint, signal) = checked(
        target
            .definition
            .native
            .step(&proposal.tick, proposal.snapshot.checkpoint.as_ref()),
    );
    assert_eq!(checkpoint, proposal.checkpoint);
    let receipt = checked(commit_cell_step(owner, proposal, now + 3));
    println!(
        "PHASE_FORECAST_SIGNAL {}",
        serde_json::json!({
        "cell": target.scope.cell_id.as_str(), "operation": receipt.operation_id.as_str(),
        "q24": signal.activation_q24, "posterior_bits": checkpoint.probability_bits(),
        "time": checkpoint.monotonic_micros(), "sequence": checkpoint.sequence(),
        "selected": receipt.selected_candidate.as_str(),
        "checkpoint": checkpoint.digest().to_string(),
        "objective": target.definition.native.role().objective_digest.to_string(),
        "trace_kind": "same-tick read-only numerical re-evaluation"})
    );
    (receipt, signal)
}

#[test]
fn phase_forecast_differentiates_targets_and_recovers_exact_state() {
    let parent_files = Fixture::new();
    let child_files = Fixture::new();
    let definition = phase_definition(NUMERIC);
    let source = source_spec(&definition);
    let encoder = Encoder(Cell::new(/*value*/ 0));
    let mut transport = Transport::default();
    let mut parent = checked(open(&parent_files, definition.clone()));
    let origin = commit(
        &mut parent,
        &definition,
        &encoder,
        &mut transport,
        request("origin", START, [2, 2]),
    );
    let parent_snapshot = checked(parent.snapshot(&source.scope));
    let p = parent_snapshot
        .checkpoint
        .as_ref()
        .unwrap_or_else(|| panic!("parent missing"));
    let targets = vec![
        forecast_target(child("now", 2, NOW, d("clock-epoch"), p.digest())),
        forecast_target(child("delayed", 2, DELAYED, d("clock-epoch"), p.digest())),
    ];
    let parent_bytes = retained_owner(&mut parent);
    assert!(matches!(
        parent.prepare_phase_clone_genesis(
            &source.scope,
            &origin.operation_id,
            origin.semantic_request_digest,
            id("not-a-clone"),
            targets.clone()
        ),
        Err(CellExecutionError::IncompatibleBundle)
    ));
    let genesis = checked(parent.prepare_phase_forecast_genesis(
        &source.scope,
        &origin.operation_id,
        origin.semantic_request_digest,
        id("forecast"),
        targets.clone(),
    ));
    let identity = genesis.identity();
    assert_eq!(checked(parent.snapshot(&source.scope)), parent_snapshot);
    assert_eq!(retained_owner(&mut parent), parent_bytes);
    let mut owner = checked(Journal::open_with_phase_forecast_genesis(
        child_files.file(JOURNAL),
        child_files.witness(),
        genesis,
        /*max_records*/ 64,
    ));
    let lineage = checked(owner.phase_forecast_genesis_receipt());
    assert_eq!(
        (lineage.horizons_micros, lineage.objective_digests),
        (
            [0, 1_600_000],
            [
                targets[0].definition.native.role().objective_digest,
                targets[1].definition.native.role().objective_digest
            ]
        )
    );
    assert_eq!(
        (
            lineage.lineage.genesis_digest,
            lineage.lineage.source_checkpoint_digest
        ),
        (identity, p.digest())
    );
    assert!(matches!(
        owner.phase_clone_genesis_receipt(),
        Err(CellExecutionError::OperationConflict)
    ));
    let initial = targets
        .iter()
        .map(|t| checked(owner.snapshot(&t.scope)))
        .collect::<Vec<_>>();
    for (index, state) in initial.iter().enumerate() {
        let checkpoint = state
            .checkpoint
            .as_ref()
            .unwrap_or_else(|| panic!("child missing"));
        assert_eq!(
            (
                checkpoint.probability_bits(),
                checkpoint.monotonic_micros(),
                checkpoint.sequence()
            ),
            (p.probability_bits(), p.monotonic_micros(), p.sequence())
        );
        assert_eq!(
            state.definition_digest,
            checked(targets[index].definition.semantic_digest())
        );
        assert_eq!(
            checkpoint.digest(),
            lineage.lineage.child_checkpoint_digests[index]
        );
    }
    let requests = [
        forecast_request(&targets[0], "now-step", START + 1),
        forecast_request(&targets[1], "delayed-step", START + 1),
    ];
    let (near, near_signal) = traced_commit(
        &mut owner,
        &targets[0],
        &encoder,
        &mut transport,
        requests[0].clone(),
    );
    assert_eq!(checked(owner.snapshot(&targets[1].scope)), initial[1]);
    let (far, far_signal) = traced_commit(
        &mut owner,
        &targets[1],
        &encoder,
        &mut transport,
        requests[1].clone(),
    );
    assert_eq!(
        (
            near.selected_candidate.clone(),
            far.selected_candidate.clone()
        ),
        (id("a"), id("b"))
    );
    assert_eq!(
        (near.authority, far.authority),
        (AuthorityPosture::DENY_ALL, AuthorityPosture::DENY_ALL)
    );
    let saved = targets
        .iter()
        .map(|t| checked(owner.snapshot(&t.scope)))
        .collect::<Vec<_>>();
    let states = saved
        .iter()
        .map(|s| {
            s.checkpoint
                .as_ref()
                .unwrap_or_else(|| panic!("posterior missing"))
        })
        .collect::<Vec<_>>();
    assert_eq!(
        (
            states[0].probability_bits(),
            states[0].monotonic_micros(),
            states[0].sequence()
        ),
        (
            states[1].probability_bits(),
            states[1].monotonic_micros(),
            states[1].sequence()
        )
    );
    let p4 = states[0].probabilities();
    let x = 2.0_f64;
    let w0 = (1.0 + (-x).exp() * (x.cos() + x.sin())) / 2.0;
    let w1 = (1.0 + (-x).exp() * (x.cos() - x.sin())) / 2.0;
    let expected = [
        p4[0] + p4[1],
        p4[0] * w0 + p4[1] * w1 + p4[2] * (1.0 - w0) + p4[3] * (1.0 - w1),
    ];
    for (signal, probability) in [near_signal, far_signal].iter().zip(expected) {
        let q24 = (probability * Q as f64).round() as i64;
        assert!((signal.activation_q24[0] - q24).abs() <= 1);
        assert_eq!(signal.activation_q24[0] + signal.activation_q24[1], Q);
    }
    let retained_children = retained_owner(&mut owner);
    drop(owner);
    commit(
        &mut parent,
        &definition,
        &encoder,
        &mut transport,
        request("parent-after-genesis", START + 1_000_000, [1, 1]),
    );
    let advanced_parent = checked(parent.snapshot(&source.scope));
    let advanced_bytes = retained_owner(&mut parent);
    assert!(matches!(
        parent.prepare_phase_forecast_genesis(
            &source.scope,
            &origin.operation_id,
            origin.semantic_request_digest,
            id("stale"),
            targets.clone()
        ),
        Err(CellExecutionError::CommitConflict)
    ));
    assert_eq!(checked(parent.snapshot(&source.scope)), advanced_parent);
    assert_eq!(retained_owner(&mut parent), advanced_bytes);
    let mut owner = checked(Journal::reopen_with_phase_forecast_genesis(
        child_files.file(JOURNAL),
        child_files.witness(),
        source,
        targets.clone(),
        identity,
        /*max_records*/ 64,
    ));
    assert_eq!(checked(owner.phase_forecast_genesis_receipt()), lineage);
    assert_eq!(
        targets
            .iter()
            .map(|t| checked(owner.snapshot(&t.scope)))
            .collect::<Vec<_>>(),
        saved
    );
    assert_eq!(retained_owner(&mut owner), retained_children);
    let calls = (encoder.0.get(), transport.calls);
    for ((target, input), original) in targets.iter().zip(requests).zip([near, far]) {
        let replay = checked(enter_cell_step(
            &target.definition,
            &owner,
            &CellRoleEncoderV1(&encoder),
            input,
            START + 1_000_010,
        ));
        let CellStepEntryV1::Replayed(replayed) = replay else {
            panic!("dispatch on retry")
        };
        assert_eq!(*replayed, original);
    }
    assert_eq!((encoder.0.get(), transport.calls), calls);
    assert_eq!(
        targets
            .iter()
            .map(|t| checked(owner.snapshot(&t.scope)))
            .collect::<Vec<_>>(),
        saved
    );
    assert_eq!(retained_owner(&mut owner), retained_children);
}

#[test]
fn phase_forecast_same_horizon_changes_identity_not_computation() {
    let parent_files = Fixture::new();
    let child_files = Fixture::new();
    let definition = phase_definition(NUMERIC);
    let source = source_spec(&definition);
    let encoder = Encoder(Cell::new(/*value*/ 0));
    let mut transport = Transport::default();
    let mut parent = checked(open(&parent_files, definition.clone()));
    let origin = commit(
        &mut parent,
        &definition,
        &encoder,
        &mut transport,
        request("origin", START, [2, 2]),
    );
    let targets = vec![
        forecast_target(child(
            "label-one",
            2,
            NOW,
            d("clock-epoch"),
            origin.checkpoint_after,
        )),
        forecast_target(child(
            "label-two",
            2,
            NOW,
            d("clock-epoch"),
            origin.checkpoint_after,
        )),
    ];
    let genesis = checked(parent.prepare_phase_forecast_genesis(
        &source.scope,
        &origin.operation_id,
        origin.semantic_request_digest,
        id("same-horizon"),
        targets.clone(),
    ));
    let mut owner = checked(Journal::open_with_phase_forecast_genesis(
        child_files.file(JOURNAL),
        child_files.witness(),
        genesis,
        /*max_records*/ 64,
    ));
    let mut outputs = Vec::new();
    let mut snapshots = Vec::new();
    for target in &targets {
        outputs.push(traced_commit(
            &mut owner,
            target,
            &encoder,
            &mut transport,
            forecast_request(target, "same-input", START + 1),
        ));
        snapshots.push(checked(owner.snapshot(&target.scope)));
    }
    assert_eq!(outputs[0].1, outputs[1].1);
    assert_eq!(
        (&outputs[0].0.selected_candidate, &outputs[0].0.policy),
        (&outputs[1].0.selected_candidate, &outputs[1].0.policy)
    );
    assert_ne!(outputs[0].0.scope, outputs[1].0.scope);
    assert_ne!(outputs[0].0.checkpoint_after, outputs[1].0.checkpoint_after);
    let latent = snapshots
        .iter()
        .map(|s| {
            let p = s
                .checkpoint
                .as_ref()
                .unwrap_or_else(|| panic!("missing child"));
            (*p.probability_bits(), p.monotonic_micros(), p.sequence())
        })
        .collect::<Vec<_>>();
    assert_eq!(latent[0], latent[1]);
}

#[test]
fn phase_forecast_rejects_mismatches_without_mutating_history() {
    let parent_files = Fixture::new();
    let child_files = Fixture::new();
    let definition = phase_definition(NUMERIC);
    let source = source_spec(&definition);
    let encoder = Encoder(Cell::new(/*value*/ 0));
    let mut transport = Transport::default();
    let mut parent = checked(open(&parent_files, definition.clone()));
    let origin = commit(
        &mut parent,
        &definition,
        &encoder,
        &mut transport,
        request("origin", START, [2, 2]),
    );
    let targets = vec![
        forecast_target(child(
            "now",
            2,
            NOW,
            d("clock-epoch"),
            origin.checkpoint_after,
        )),
        forecast_target(child(
            "delayed",
            2,
            DELAYED,
            d("clock-epoch"),
            origin.checkpoint_after,
        )),
    ];
    let before = checked(parent.snapshot(&source.scope));
    let files = retained_owner(&mut parent);
    let mut rate: serde_json::Value = checked(serde_json::from_slice(DELAYED));
    rate["rate_bits"] = serde_json::json!(2.5_f32.to_bits());
    let rate = checked(serde_json::to_vec(&rate));
    let mut emission: serde_json::Value = checked(serde_json::from_slice(DELAYED));
    emission["emission_bits"][1] = emission["emission_bits"][0].clone();
    let emission = checked(serde_json::to_vec(&emission));
    let bad = vec![
        forecast_target(child(
            "bad-rate",
            2,
            &rate,
            d("clock-epoch"),
            origin.checkpoint_after,
        )),
        forecast_target(child(
            "bad-emission",
            2,
            &emission,
            d("clock-epoch"),
            origin.checkpoint_after,
        )),
        forecast_target(child(
            "bad-generation",
            3,
            DELAYED,
            d("clock-epoch"),
            origin.checkpoint_after,
        )),
        forecast_target(child(
            "bad-clock",
            2,
            DELAYED,
            d("other-clock"),
            origin.checkpoint_after,
        )),
        with_objective(targets[1].clone(), d("noncanonical-objective")),
    ];
    for bad_target in bad {
        assert!(matches!(
            parent.prepare_phase_forecast_genesis(
                &source.scope,
                &origin.operation_id,
                origin.semantic_request_digest,
                id("rejected"),
                vec![targets[0].clone(), bad_target]
            ),
            Err(CellExecutionError::IncompatibleBundle)
        ));
        assert_eq!(checked(parent.snapshot(&source.scope)), before);
        assert_eq!(retained_owner(&mut parent), files);
    }
    assert!(
        parent
            .prepare_phase_forecast_genesis(
                &source.scope,
                &origin.operation_id,
                d("wrong-source-request"),
                id("rejected-source"),
                targets.clone()
            )
            .is_err()
    );
    assert_eq!(checked(parent.snapshot(&source.scope)), before);
    assert_eq!(retained_owner(&mut parent), files);
    let genesis = checked(parent.prepare_phase_forecast_genesis(
        &source.scope,
        &origin.operation_id,
        origin.semantic_request_digest,
        id("good"),
        targets.clone(),
    ));
    let identity = genesis.identity();
    let mut owner = checked(Journal::open_with_phase_forecast_genesis(
        child_files.file(JOURNAL),
        child_files.witness(),
        genesis,
        /*max_records*/ 64,
    ));
    let saved = targets
        .iter()
        .map(|t| checked(owner.snapshot(&t.scope)))
        .collect::<Vec<_>>();
    let bytes = retained_owner(&mut owner);
    drop(owner);
    let mut wrong_horizon = targets.clone();
    wrong_horizon[1] = forecast_target(child(
        "delayed",
        2,
        NOW,
        d("clock-epoch"),
        origin.checkpoint_after,
    ));
    for (candidate_targets, candidate_identity) in [
        (wrong_horizon, identity),
        (targets.clone(), d("wrong-identity")),
    ] {
        assert!(
            Journal::reopen_with_phase_forecast_genesis(
                child_files.file(JOURNAL),
                child_files.witness(),
                source.clone(),
                candidate_targets,
                candidate_identity,
                /*max_records*/ 64
            )
            .is_err()
        );
        assert_eq!(retained(&child_files), bytes);
    }
    let mut owner = checked(Journal::reopen_with_phase_forecast_genesis(
        child_files.file(JOURNAL),
        child_files.witness(),
        source,
        targets.clone(),
        identity,
        /*max_records*/ 64,
    ));
    assert_eq!(
        targets
            .iter()
            .map(|t| checked(owner.snapshot(&t.scope)))
            .collect::<Vec<_>>(),
        saved
    );
    assert_eq!(retained_owner(&mut owner), bytes);
}

#[test]
fn phase_forecast_rechecks_absolute_horizon_before_creating_children() {
    let files = Fixture::new();
    let definition = phase_definition(NUMERIC);
    let source = source_spec(&definition);
    let encoder = Encoder(Cell::new(/*value*/ 0));
    let mut transport = Transport::default();
    let mut parent = checked(open(&files, definition.clone()));
    let time = u64::MAX - 1_000_000;
    let origin = commit(
        &mut parent,
        &definition,
        &encoder,
        &mut transport,
        request("near-u64-end", time, [2, 2]),
    );
    let before = checked(parent.snapshot(&source.scope));
    let bytes = retained_owner(&mut parent);
    let targets = vec![
        forecast_target(child(
            "now",
            2,
            NOW,
            d("clock-epoch"),
            origin.checkpoint_after,
        )),
        forecast_target(child(
            "overflow",
            2,
            DELAYED,
            d("clock-epoch"),
            origin.checkpoint_after,
        )),
    ];
    assert!(matches!(
        parent.prepare_phase_forecast_genesis(
            &source.scope,
            &origin.operation_id,
            origin.semantic_request_digest,
            id("cannot-forecast"),
            targets
        ),
        Err(CellExecutionError::StateTransitionRejected)
    ));
    assert_eq!(checked(parent.snapshot(&source.scope)), before);
    assert_eq!(retained_owner(&mut parent), bytes);
}
