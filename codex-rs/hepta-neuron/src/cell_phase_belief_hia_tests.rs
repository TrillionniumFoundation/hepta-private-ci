//! Actual static HIA through the existing typed owner, journal and witness.
//! Reopen is same-process/same-build; no device-effect or risk admission claim.
use super::*;
use crate::phase_belief_cell::native::test_calls::invocation_count;
use pretty_assertions::assert_eq;

#[path = "cell_phase_belief_hia_evidence.rs"]
mod evidence;

const START: u64 = (1_u64 << 63) + 17;
const NOW: &[u8] = include_bytes!("../fixtures/phase_forecast_now_v1.json");
const DELAYED: &[u8] = include_bytes!("../fixtures/phase_forecast_delayed_v1.json");

#[derive(Clone, Copy)]
enum Backend {
    Rust,
    Hia,
}
#[derive(Clone, Copy)]
enum Readout {
    Inherited,
    Forecast,
}

fn backend_spec(mut target: Spec, bytes: &[u8], backend: Backend, readout: Readout) -> Spec {
    let old = target.definition;
    let parse = match backend {
        Backend::Hia => PhaseBeliefConfigV1::parse_numeric_hia,
        Backend::Rust => PhaseBeliefConfigV1::parse_numeric,
    };
    let native = checked(parse(
        bytes,
        old.runtime.normalization_digest,
        old.runtime.generation,
        old.runtime.runtime_digest,
        d("clock-epoch"),
    ));
    let mut role = old.native.role().clone();
    let mut metrics = old.native.metric_profile().clone();
    if matches!(readout, Readout::Forecast) {
        let objective = native.forecast_objective_digest();
        metrics.objective_digest = objective;
        role.objective_digest = objective;
        role.capability_profile.objective_digest = objective;
        role.capability_profile.evaluation_profile_digest = checked(metrics.content_digest());
    }
    let mut runtime = old.runtime;
    runtime.head_digest = native.model_digest();
    runtime.weights_digest = native.model_digest();
    runtime.native_config_digest = native.digest();
    let bare = CellDefinitionV1 {
        cell_id: old.cell_id,
        bundle_digest: old.bundle_digest,
        state_schema_digest: old.state_schema_digest,
        runtime,
        native,
        candidates: old.candidates,
        max_input_bytes: old.max_input_bytes,
        max_queue_age_micros: old.max_queue_age_micros,
        max_resident_bytes: old.max_resident_bytes,
    };
    target.definition =
        checked(bare.bind_role(CellFamilyV1::Prediction, &target.scope, role, metrics));
    target
}

#[test]
fn phase_hia_journal_recovery_dedup_and_backend_rejection_use_real_calls() {
    let restarted = Fixture::new();
    let continuous = Fixture::new();
    let rust_files = Fixture::new();
    let rust = phase_definition(NUMERIC);
    let source = backend_spec(
        source_spec(&rust),
        NUMERIC,
        Backend::Hia,
        Readout::Inherited,
    );
    let definition = &source.definition;
    let encoder = Encoder(Cell::new(/*value*/ 0));
    let mut transport = Transport::default();
    let mut owner = checked(open(&restarted, definition.clone()));
    let mut control = checked(open(&continuous, definition.clone()));
    let first = request("first", START, [2, 1]);
    let second = request("second", START + 1, [1, 0]);
    let before = invocation_count();
    let receipt = commit(
        &mut owner,
        definition,
        &encoder,
        &mut transport,
        first.clone(),
    );
    assert_eq!(invocation_count() - before, 2);
    let control_first = commit(
        &mut control,
        definition,
        &encoder,
        &mut transport,
        first.clone(),
    );
    assert_eq!(control_first, receipt);
    let second_receipt = commit(
        &mut owner,
        definition,
        &encoder,
        &mut transport,
        second.clone(),
    );
    let control_second = commit(&mut control, definition, &encoder, &mut transport, second);
    assert_eq!(second_receipt, control_second);
    assert_eq!(invocation_count() - before, 8);
    let snapshot = checked(owner.snapshot(&source.scope));
    let bytes = retained_owner(&mut owner);
    drop(owner);
    let before_reopen = invocation_count();
    assert!(open(&restarted, rust.clone()).is_err());
    assert_eq!(invocation_count(), before_reopen);
    assert_eq!(retained(&restarted), bytes);
    let mut owner = checked(open(&restarted, definition.clone()));
    assert_eq!(invocation_count() - before_reopen, 2);
    assert_eq!(checked(owner.snapshot(&source.scope)), snapshot);
    assert_eq!(retained_owner(&mut owner), bytes);
    let before_dedup = invocation_count();
    let encoder_calls = encoder.0.get();
    let replay = checked(enter_cell_step(
        definition,
        &owner,
        &CellRoleEncoderV1(&encoder),
        first,
        START + 100,
    ));
    let CellStepEntryV1::Replayed(replay) = replay else {
        panic!("committed HIA operation was redispatched")
    };
    assert_eq!(*replay, receipt);
    assert_eq!(invocation_count(), before_dedup);
    assert_eq!(encoder.0.get(), encoder_calls);
    assert_eq!(retained_owner(&mut owner), bytes);
    let third = request("third", START + 400_001, [2, 0]);
    let third_receipt = commit(
        &mut owner,
        definition,
        &encoder,
        &mut transport,
        third.clone(),
    );
    let control_third = commit(&mut control, definition, &encoder, &mut transport, third);
    assert_eq!(third_receipt, control_third);
    assert_eq!(invocation_count() - before_dedup, 4);
    assert_eq!(
        checked(owner.snapshot(&source.scope)),
        checked(control.snapshot(&source.scope))
    );
    let mut legacy = checked(open(&rust_files, rust.clone()));
    let legacy_receipt = commit(
        &mut legacy,
        &rust,
        &encoder,
        &mut transport,
        request("legacy", START, [2, 1]),
    );
    let legacy_snapshot = checked(legacy.snapshot(&source.scope));
    let legacy_bytes = retained_owner(&mut legacy);
    drop(legacy);
    let before_rejection = invocation_count();
    assert!(open(&rust_files, definition.clone()).is_err());
    assert_eq!(invocation_count(), before_rejection);
    assert_eq!(retained(&rust_files), legacy_bytes);
    println!(
        "HIA_PHASE_OWNER ordinary_phase_numerical_calls=2 replay_frame_phase_numerical_calls=1 dedup_phase_calls=0 backend_rejection_phase_calls=0 first_time={START} same_process_reopen=true"
    );
    let observations = format!(
        "before_reopen={snapshot:#?}\nsource_final={:#?}\ncontrol_final={:#?}\nsource_receipts={:#?}\ncontrol_receipts={:#?}\nlegacy_snapshot={legacy_snapshot:#?}\nlegacy_receipt={legacy_receipt:#?}\n",
        checked(owner.snapshot(&source.scope)),
        checked(control.snapshot(&source.scope)),
        [receipt, second_receipt, third_receipt],
        [control_first, control_second, control_third],
    );
    evidence::save(
        "ordinary-owner",
        &mut [
            ("source", evidence::Capture::Owner(&mut owner)),
            ("control", evidence::Capture::Owner(&mut control)),
            ("legacy-rust", evidence::Capture::Closed(&rust_files)),
        ],
        &observations,
    );
}

#[test]
fn phase_hia_clone_and_forecast_keep_backend_identity_and_replay() {
    let parent_files = Fixture::new();
    let clone_files = Fixture::new();
    let forecast_files = Fixture::new();
    let source = backend_spec(
        source_spec(&phase_definition(NUMERIC)),
        NUMERIC,
        Backend::Hia,
        Readout::Inherited,
    );
    let encoder = Encoder(Cell::new(/*value*/ 0));
    let mut transport = Transport::default();
    let mut parent = checked(open(&parent_files, source.definition.clone()));
    let origin = commit(
        &mut parent,
        &source.definition,
        &encoder,
        &mut transport,
        request("origin", START, [2, 2]),
    );
    let source_state = checked(parent.snapshot(&source.scope));
    let state = source_state
        .checkpoint
        .as_ref()
        .unwrap_or_else(|| panic!("missing source"));
    let bytes = retained_owner(&mut parent);
    let original_targets = vec![
        child(
            "clone-left",
            /*generation*/ 2,
            NUMERIC,
            d("clock-epoch"),
            state.digest(),
        ),
        child(
            "clone-right",
            /*generation*/ 2,
            NUMERIC,
            d("clock-epoch"),
            state.digest(),
        ),
    ];
    let before = invocation_count();
    assert!(
        parent
            .prepare_phase_clone_genesis(
                &source.scope,
                &origin.operation_id,
                origin.semantic_request_digest,
                id("wrong-backend"),
                original_targets.clone()
            )
            .is_err()
    );
    assert_eq!(retained_owner(&mut parent), bytes);
    assert_eq!(checked(parent.snapshot(&source.scope)), source_state);
    assert_eq!(invocation_count(), before);
    let targets: Vec<_> = original_targets
        .into_iter()
        .map(|target| backend_spec(target, NUMERIC, Backend::Hia, Readout::Inherited))
        .collect();
    let clone = checked(parent.prepare_phase_clone_genesis(
        &source.scope,
        &origin.operation_id,
        origin.semantic_request_digest,
        id("clone"),
        targets.clone(),
    ));
    let clone_identity = clone.identity();
    let mut clones = checked(Journal::open_with_phase_clone_genesis(
        clone_files.file(JOURNAL),
        clone_files.witness(),
        clone,
        /*max_records*/ 64,
    ));
    assert_eq!(invocation_count(), before);
    let clone_lineage = checked(clones.phase_clone_genesis_receipt());
    for target in &targets {
        let snapshot = checked(clones.snapshot(&target.scope));
        let checkpoint = snapshot
            .checkpoint
            .as_ref()
            .unwrap_or_else(|| panic!("missing clone"));
        assert_eq!(
            (
                checkpoint.probability_bits(),
                checkpoint.monotonic_micros(),
                checkpoint.sequence()
            ),
            (
                state.probability_bits(),
                state.monotonic_micros(),
                state.sequence()
            )
        );
    }
    let left_input = child_request(&targets[0], "clone-step", START + 1, [0, 1]);
    let clone_receipt = commit(
        &mut clones,
        &targets[0].definition,
        &encoder,
        &mut transport,
        left_input.clone(),
    );
    assert_eq!(invocation_count() - before, 2);
    let clone_snapshots: Vec<_> = targets
        .iter()
        .map(|t| checked(clones.snapshot(&t.scope)))
        .collect();
    let clone_bytes = retained_owner(&mut clones);
    drop(clones);
    let before = invocation_count();
    let wrong_targets = targets
        .iter()
        .cloned()
        .map(|target| backend_spec(target, NUMERIC, Backend::Rust, Readout::Inherited))
        .collect();
    assert!(
        Journal::reopen_with_phase_clone_genesis(
            clone_files.file(JOURNAL),
            clone_files.witness(),
            source.clone(),
            wrong_targets,
            clone_identity,
            /*max_records*/ 64
        )
        .is_err()
    );
    assert_eq!(invocation_count(), before);
    assert_eq!(retained(&clone_files), clone_bytes);
    let mut clones = checked(Journal::reopen_with_phase_clone_genesis(
        clone_files.file(JOURNAL),
        clone_files.witness(),
        source.clone(),
        targets.clone(),
        clone_identity,
        /*max_records*/ 64,
    ));
    assert_eq!(invocation_count() - before, 1);
    assert_eq!(checked(clones.phase_clone_genesis_receipt()), clone_lineage);
    assert_eq!(
        targets
            .iter()
            .map(|t| checked(clones.snapshot(&t.scope)))
            .collect::<Vec<_>>(),
        clone_snapshots
    );
    assert_eq!(retained_owner(&mut clones), clone_bytes);
    let replay = checked(enter_cell_step(
        &targets[0].definition,
        &clones,
        &CellRoleEncoderV1(&encoder),
        left_input,
        START + 90,
    ));
    let CellStepEntryV1::Replayed(replay) = replay else {
        panic!("clone dedup failed")
    };
    assert_eq!(*replay, clone_receipt);
    assert_eq!(invocation_count() - before, 1);

    let make_targets = |backend| {
        vec![
            backend_spec(
                child(
                    "now",
                    /*generation*/ 2,
                    NOW,
                    d("clock-epoch"),
                    state.digest(),
                ),
                NOW,
                backend,
                Readout::Forecast,
            ),
            backend_spec(
                child(
                    "delayed",
                    /*generation*/ 2,
                    DELAYED,
                    d("clock-epoch"),
                    state.digest(),
                ),
                DELAYED,
                backend,
                Readout::Forecast,
            ),
        ]
    };
    let before = invocation_count();
    assert!(
        parent
            .prepare_phase_forecast_genesis(
                &source.scope,
                &origin.operation_id,
                origin.semantic_request_digest,
                id("wrong-forecast-backend"),
                make_targets(Backend::Rust)
            )
            .is_err()
    );
    assert_eq!(retained_owner(&mut parent), bytes);
    assert_eq!(checked(parent.snapshot(&source.scope)), source_state);
    assert_eq!(invocation_count(), before);
    let forecast_targets = make_targets(Backend::Hia);
    let genesis = checked(parent.prepare_phase_forecast_genesis(
        &source.scope,
        &origin.operation_id,
        origin.semantic_request_digest,
        id("forecast"),
        forecast_targets.clone(),
    ));
    let forecast_identity = genesis.identity();
    let mut owner = checked(Journal::open_with_phase_forecast_genesis(
        forecast_files.file(JOURNAL),
        forecast_files.witness(),
        genesis,
        /*max_records*/ 64,
    ));
    let forecast_lineage = checked(owner.phase_forecast_genesis_receipt());
    assert_eq!(forecast_lineage.horizons_micros, [0, 1_600_000]);
    assert_eq!(invocation_count(), before);
    let mut receipts = Vec::new();
    let mut requests = Vec::new();
    for target in &forecast_targets {
        let mut input = child_request(target, "forecast-step", START + 1, [1, 1]);
        input.objective_digest = target.definition.native.role().objective_digest;
        receipts.push(commit(
            &mut owner,
            &target.definition,
            &encoder,
            &mut transport,
            input.clone(),
        ));
        requests.push(input);
    }
    assert_eq!(invocation_count() - before, 4);
    assert_eq!(
        (
            &receipts[0].selected_candidate,
            &receipts[1].selected_candidate
        ),
        (&id("a"), &id("b"))
    );
    let snapshots: Vec<_> = forecast_targets
        .iter()
        .map(|t| checked(owner.snapshot(&t.scope)))
        .collect();
    let forecast_bytes = retained_owner(&mut owner);
    drop(owner);
    let before = invocation_count();
    assert!(
        Journal::reopen_with_phase_forecast_genesis(
            forecast_files.file(JOURNAL),
            forecast_files.witness(),
            source.clone(),
            make_targets(Backend::Rust),
            forecast_identity,
            /*max_records*/ 64
        )
        .is_err()
    );
    assert_eq!(invocation_count(), before);
    assert_eq!(retained(&forecast_files), forecast_bytes);
    let mut owner = checked(Journal::reopen_with_phase_forecast_genesis(
        forecast_files.file(JOURNAL),
        forecast_files.witness(),
        source.clone(),
        forecast_targets.clone(),
        forecast_identity,
        /*max_records*/ 64,
    ));
    assert_eq!(invocation_count() - before, 2);
    assert_eq!(
        checked(owner.phase_forecast_genesis_receipt()),
        forecast_lineage
    );
    assert_eq!(
        forecast_targets
            .iter()
            .map(|t| checked(owner.snapshot(&t.scope)))
            .collect::<Vec<_>>(),
        snapshots
    );
    assert_eq!(retained_owner(&mut owner), forecast_bytes);
    for ((target, input), receipt) in forecast_targets.iter().zip(requests).zip(&receipts) {
        let replay = checked(enter_cell_step(
            &target.definition,
            &owner,
            &CellRoleEncoderV1(&encoder),
            input,
            START + 90,
        ));
        let CellStepEntryV1::Replayed(replay) = replay else {
            panic!("forecast dedup failed")
        };
        assert_eq!(&*replay, receipt);
    }
    assert_eq!(invocation_count() - before, 2);
    assert_eq!(retained_owner(&mut parent), bytes);
    let rust_parent_files = Fixture::new();
    let rust_forecast_files = Fixture::new();
    let rust_source = source_spec(&phase_definition(NUMERIC));
    let mut rust_parent = checked(open(&rust_parent_files, rust_source.definition.clone()));
    let rust_origin = commit(
        &mut rust_parent,
        &rust_source.definition,
        &encoder,
        &mut transport,
        request("origin", START, [2, 2]),
    );
    let rust_snapshot = checked(rust_parent.snapshot(&rust_source.scope));
    let rust_state = rust_snapshot
        .checkpoint
        .as_ref()
        .unwrap_or_else(|| panic!("missing Rust source"));
    let rust_targets = vec![
        backend_spec(
            child(
                "now",
                /*generation*/ 2,
                NOW,
                d("clock-epoch"),
                rust_state.digest(),
            ),
            NOW,
            Backend::Rust,
            Readout::Forecast,
        ),
        backend_spec(
            child(
                "delayed",
                /*generation*/ 2,
                DELAYED,
                d("clock-epoch"),
                rust_state.digest(),
            ),
            DELAYED,
            Backend::Rust,
            Readout::Forecast,
        ),
    ];
    let rust_genesis = checked(rust_parent.prepare_phase_forecast_genesis(
        &rust_source.scope,
        &rust_origin.operation_id,
        rust_origin.semantic_request_digest,
        id("forecast"),
        rust_targets,
    ));
    let mut rust_owner = checked(Journal::open_with_phase_forecast_genesis(
        rust_forecast_files.file(JOURNAL),
        rust_forecast_files.witness(),
        rust_genesis,
        /*max_records*/ 64,
    ));
    assert_ne!(
        checked(rust_owner.phase_forecast_genesis_receipt()).filter_digest,
        forecast_lineage.filter_digest
    );
    assert_eq!(invocation_count() - before, 2);
    println!(
        "HIA_PHASE_CLONE_FORECAST full_state_replay=true horizon_zero_selected=a horizon_1600000_selected=b cross_backend_rejected=true filter_backend_separated=true"
    );
    let observations = format!(
        "source={source_state:#?}\norigin={origin:#?}\nclone_lineage={clone_lineage:#?}\nclone_snapshots={clone_snapshots:#?}\nclone_receipt={clone_receipt:#?}\nforecast_lineage={forecast_lineage:#?}\nforecast_snapshots={snapshots:#?}\nforecast_receipts={receipts:#?}\nrust_source={rust_snapshot:#?}\nrust_origin={rust_origin:#?}\nrust_forecast_lineage={:#?}\nrust_forecast_snapshots={:#?}\n",
        checked(rust_owner.phase_forecast_genesis_receipt()),
        ["now", "delayed"].map(|name| {
            let mut scope = scope("run1");
            scope.cell_id = id(name);
            checked(rust_owner.snapshot(&scope))
        }),
    );
    evidence::save(
        "clone-forecast",
        &mut [
            ("source", evidence::Capture::Owner(&mut parent)),
            ("clones", evidence::Capture::Owner(&mut clones)),
            ("forecasts", evidence::Capture::Owner(&mut owner)),
            ("rust-source", evidence::Capture::Owner(&mut rust_parent)),
            ("rust-forecasts", evidence::Capture::Owner(&mut rust_owner)),
        ],
        &observations,
    );
}
