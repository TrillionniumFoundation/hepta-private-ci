use super::*;
use pretty_assertions::assert_eq;

fn open_population<K: CellKernelV1>(
    fixture: &Fixture,
    table: Vec<CellJournalPartitionV1<K>>,
) -> CellPopulationRunV1<FileAnchorWitnessStore, K> {
    checked(CellPopulationRunV1::open_with_kernel(
        fixture.file("population"),
        fixture.witness(),
        table,
        /*max_records*/ 64,
    ))
}

fn saved_bytes(fixture: &Fixture) -> (Vec<u8>, Vec<u8>) {
    (
        checked(std::fs::read(fixture.0.join("population"))),
        checked(std::fs::read(fixture.0.join("witness"))),
    )
}

#[test]
fn population_update_uses_frozen_mixed_definitions_without_adopting_candidates() {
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
    let mut run = open_population(&fixture, table.clone());
    for (time, observation) in [(10, 0), (20, 1)] {
        for (index, spec) in table.iter().enumerate() {
            checked(run.step(
                &encoders,
                &mut model,
                version_input(index, &spec.scope, time, observation),
                || time,
            ));
        }
    }
    let snapshots: Vec<_> = table
        .iter()
        .map(|spec| checked(run.snapshot(&spec.scope)))
        .collect();
    let versions = run.version_vector().to_vec();
    let before = saved_bytes(&fixture);
    for _ in 0..2 {
        for spec in &table {
            let request = update_request(spec);
            for outcome in [
                CellUpdateOutcomeV1::NoUpdate,
                CellUpdateOutcomeV1::Candidate(Box::new(candidate(&request))),
            ] {
                let mut learner = RecordingLearner {
                    requests: Vec::new(),
                    reply: Reply::Outcome(outcome.clone()),
                };
                assert_eq!(run.propose_update(&mut learner, &request), Ok(outcome));
                assert_eq!(learner.requests, vec![request.clone()]);
            }
        }
        let mut request = update_request(&table[0]);
        request.scope = table[1].scope.clone();
        let mut learner = RecordingLearner {
            requests: Vec::new(),
            reply: Reply::Outcome(CellUpdateOutcomeV1::NoUpdate),
        };
        assert_eq!(
            run.propose_update(&mut learner, &request),
            Err(CellExecutionError::IncompatibleBundle)
        );
        request.scope.cell_id = id("unadmitted-cell");
        assert_eq!(
            run.propose_update(&mut learner, &request),
            Err(CellExecutionError::ScopeMismatch)
        );
        assert!(learner.requests.is_empty());
        assert_eq!(saved_bytes(&fixture), before);
        assert_eq!(run.version_vector(), versions);
        assert_eq!(
            table
                .iter()
                .map(|spec| checked(run.snapshot(&spec.scope)))
                .collect::<Vec<_>>(),
            snapshots
        );
        drop(run);
        run = open_population(&fixture, table.clone());
    }
    assert_eq!((model.trace.calls, model.sparse.executions), (4, 2));
}

#[test]
fn population_role_update_mode_survives_cold_reopen() {
    for mode in [
        CellUpdateModeV1::InferenceOnly,
        CellUpdateModeV1::OutcomeProposal,
        CellUpdateModeV1::OnlineConstrained,
        CellUpdateModeV1::BatchCandidate,
    ] {
        let fixture = Fixture::new();
        let base = definition_v2();
        let (mut description, metrics) = super::super::super::super::super::roles::describe(
            &base,
            codex_hepta_types::CellRoleV1::Predictor,
        );
        description.capability_profile.update_mode = mode;
        let definition = checked(base.bind_role(
            CellFamilyV1::Prediction,
            &scope("run1"),
            description,
            metrics,
        ));
        let spec = CellJournalPartitionV1 {
            scope: scope("run1"),
            definition,
            source_frontier: d("frontier"),
            writer_epoch: 1,
        };
        let encoder = TraceEncoderV2(Cell::new(/*value*/ 0));
        let mut model = RecordedModel::default();
        let mut run = open_population(&fixture, vec![spec.clone()]);
        for (operation, time, observation) in [("initial", 10, 0), ("fraction", 20, 1)] {
            checked(run.step(
                &CellRoleEncoderV1(&encoder),
                &mut model,
                request(operation, time, observation),
                || time,
            ));
        }
        let snapshot = checked(run.snapshot(&spec.scope));
        let before = saved_bytes(&fixture);
        let request = update_request(&spec);
        for _ in 0..2 {
            let outcome = CellUpdateOutcomeV1::Candidate(Box::new(candidate(&request)));
            let mut learner = RecordingLearner {
                requests: Vec::new(),
                reply: Reply::Outcome(outcome.clone()),
            };
            if mode == CellUpdateModeV1::InferenceOnly {
                assert_eq!(
                    run.propose_update(&mut learner, &request),
                    Err(CellExecutionError::InvalidInput)
                );
                assert!(learner.requests.is_empty());
            } else {
                assert_eq!(run.propose_update(&mut learner, &request), Ok(outcome));
                assert_eq!(learner.requests, vec![request.clone()]);
            }
            assert_eq!(checked(run.snapshot(&spec.scope)), snapshot);
            assert_eq!(saved_bytes(&fixture), before);
            drop(run);
            run = open_population(&fixture, vec![spec.clone()]);
        }
        assert_eq!((model.calls, model.reads, encoder.0.get()), (2, 0, 2));
    }
}

#[test]
fn population_parent_fence_blocks_updates_after_restart() {
    let fixture = Fixture::new();
    let parent = CellJournalPartitionV1 {
        scope: scope("run1"),
        definition: definition_v2(),
        source_frontier: d("frontier"),
        writer_epoch: 1,
    };
    let encoder = TraceEncoderV2(Cell::new(/*value*/ 0));
    let mut model = RecordedModel::default();
    let mut run = open_population(&fixture, vec![parent.clone()]);
    let input = request("parent-original", /*time*/ 10, /*observation*/ 1);
    let receipt = checked(run.step(&encoder, &mut model, input.clone(), || 10));
    let children = ["child-a", "child-b"]
        .into_iter()
        .enumerate()
        .map(|(index, cell)| {
            let mut partition = parent.clone();
            let definition = &mut partition.definition;
            partition.scope.cell_id = id(cell);
            definition.cell_id = id(cell);
            definition.bundle_digest = d(cell);
            definition.native.generation = checked(Generation::new(/*value*/ 2));
            definition.native.width = 1;
            definition.runtime.generation = definition.native.generation;
            definition.runtime.calibration.generation = definition.native.generation;
            definition.runtime.state_width = 1;
            definition.runtime.input_feature_dimension = 1;
            definition.runtime.native_config_digest = checked(definition.native.digest());
            definition
                .candidates
                .retain(|entry| entry.kind == CellCandidateKindV1::Abstain);
            definition.candidates[0].activation_index = 0;
            CellTemporalSplitChildV1 {
                partition,
                indices: vec![index],
            }
        })
        .collect::<Vec<_>>();
    let genesis = checked(run.prepare_split_genesis(
        &parent.scope,
        &input.operation_id,
        receipt.semantic_request_digest,
        id("population-freeze"),
        children.clone(),
    ));
    checked(run.fence_split_genesis(CellTemporalSplitFenceRequestV1 {
        scope: parent.scope.clone(),
        source_operation_id: input.operation_id,
        source_request_digest: receipt.semantic_request_digest,
        migration_operation_id: id("population-freeze"),
        children,
        expected_genesis_digest: genesis.identity(),
    }));
    let snapshot = checked(run.snapshot(&parent.scope));
    let before = saved_bytes(&fixture);
    for _ in 0..2 {
        let mut learner = RecordingLearner {
            requests: Vec::new(),
            reply: Reply::Outcome(CellUpdateOutcomeV1::NoUpdate),
        };
        assert_eq!(
            run.propose_update(&mut learner, &update_request(&parent)),
            Err(CellExecutionError::PartitionFenced)
        );
        assert!(learner.requests.is_empty());
        assert_eq!(checked(run.snapshot(&parent.scope)), snapshot);
        assert_eq!(saved_bytes(&fixture), before);
        drop(run);
        run = open_population(&fixture, vec![parent.clone()]);
    }
}

#[test]
fn population_updates_follow_the_live_frontier_after_reset_and_restart() {
    let fixture = Fixture::new();
    let spec = CellJournalPartitionV1 {
        scope: scope("run1"),
        definition: definition_v2(),
        source_frontier: d("frontier"),
        writer_epoch: 1,
    };
    let mut run = open_population(&fixture, vec![spec.clone()]);
    let versions = run.version_vector().to_vec();
    let encoder = TraceEncoderV2(Cell::new(/*value*/ 0));
    let mut model = RecordedModel::default();
    checked(run.step(
        &encoder,
        &mut model,
        request("before-reset", /*time*/ 10, /*observation*/ 1),
        || 10,
    ));
    checked(run.reset_at_frontier(&spec.scope, d("new-frontier"), /*writer_epoch*/ 2));
    let snapshot = checked(run.snapshot(&spec.scope));
    let before = saved_bytes(&fixture);
    for _ in 0..2 {
        let mut request = update_request(&spec);
        let mut learner = RecordingLearner {
            requests: Vec::new(),
            reply: Reply::Outcome(CellUpdateOutcomeV1::NoUpdate),
        };
        assert_eq!(
            run.propose_update(&mut learner, &request),
            Err(CellExecutionError::StaleSource)
        );
        assert!(learner.requests.is_empty());
        request.source_frontier = snapshot.source_frontier;
        let outcome = CellUpdateOutcomeV1::Candidate(Box::new(candidate(&request)));
        learner.reply = Reply::Outcome(outcome.clone());
        assert_eq!(run.propose_update(&mut learner, &request), Ok(outcome));
        assert_eq!(learner.requests, vec![request]);
        assert_eq!(run.version_vector(), versions);
        assert_eq!(checked(run.snapshot(&spec.scope)), snapshot);
        assert_eq!(saved_bytes(&fixture), before);
        drop(run);
        run = open_population(&fixture, vec![spec.clone()]);
    }
    assert_eq!((model.calls, encoder.0.get()), (1, 1));
}
