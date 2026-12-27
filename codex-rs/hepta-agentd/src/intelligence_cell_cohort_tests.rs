use super::*;
use codex_hepta_neuron::CellCheckpointV1;
use codex_hepta_neuron::CellMixedCheckpointV1;
use codex_hepta_neuron::CellMixedKernelV1;
use codex_hepta_neuron::TemporalTraceConfigV1;

struct CohortEncoder;

impl CellInputEncoderV1<CellMixedKernelV1> for CohortEncoder {
    fn encode(
        &self,
        input: &CellEncodingRequestV1<'_, CellMixedKernelV1>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        if input.checkpoint.is_some() {
            return Err(CellExecutionError::InvalidInput);
        }
        if input.encoder_digest == digest("channel-encoder") {
            let [representation, memory, prediction] = input.decision_channels_q24()?;
            // A conjunction in the controlled fixture exposes three separate
            // one-at-a-time interventions. The owner does not prescribe fusion.
            let signal = representation.min(memory).min(prediction);
            return Ok(CellEncodedInputV1 {
                encoder_digest: input.encoder_digest,
                feature_vector_q24: vec![signal, 0],
                consumed_bytes: input.observation.len(),
                truncated_bytes: 0,
            });
        }
        Encoder.encode(&CellEncodingRequestV1 {
            scope: input.scope,
            source_frontier: input.source_frontier,
            encoder_digest: input.encoder_digest,
            observation: input.observation,
            checkpoint: None,
        })
    }
}

fn mixed(
    base: CellDefinitionV1,
    trace: bool,
) -> Result<CellDefinitionV1<CellMixedKernelV1>, CellExecutionError> {
    if !trace {
        return Ok(base.into_mixed());
    }
    let mut config = base.into_mixed();
    let CellMixedKernelV1::Sparse(sparse) = &config.native else {
        panic!("fixture")
    };
    let temporal = TemporalTraceConfigV1 {
        generation: sparse.generation,
        model_digest: sparse.model_digest,
        normalization_digest: sparse.normalization_digest,
        width: sparse.width,
        time_constant_micros: 10,
    };
    config.native = CellMixedKernelV1::Temporal(temporal.clone());
    config.runtime.native_config_digest = temporal.digest()?;
    config.bundle_digest = digest("temporal-bundle");
    config.state_schema_digest = digest("temporal-schema");
    Ok(config)
}

#[derive(Clone, Copy, Eq, PartialEq)]
enum Layout {
    Normal,
    Linked([u8; 3]),
    VerifySources,
    SecondDecision,
    OtherGoal,
    TemporalDecision,
    SingletonEntry,
}

fn build(
    path: &Path,
    fixture: &Fixture,
    observation: u8,
    control: Arc<Mutex<ControlState>>,
    capture: Arc<Mutex<Vec<CellWitnessedCheckpointV1>>>,
    layout: Layout,
) -> Result<Box<dyn AgentdCellStageV1>, CellExecutionError> {
    let (mut step, base, file, witness) = components(path, fixture, observation, "agent.product");
    let mut rows = Vec::new();
    let mut peers = Vec::new();
    let specs = [
        (CellFamilyV1::Perception, CellRoleV1::Representation),
        (CellFamilyV1::Memory, CellRoleV1::MemoryRead),
        (CellFamilyV1::Prediction, CellRoleV1::Predictor),
        (CellFamilyV1::Control, CellRoleV1::Decision),
        (CellFamilyV1::Action, CellRoleV1::ActionProposal),
        (CellFamilyV1::Verification, CellRoleV1::Evaluator),
        (CellFamilyV1::Learning, CellRoleV1::Plasticity),
    ];
    for (i, (mut family, mut role)) in specs.into_iter().enumerate() {
        let mut task = step.clone();
        let mut member = base.clone();
        let trace = i == 1 || i == 2 || (i == 3 && layout == Layout::TemporalDecision);
        if matches!(layout, Layout::Linked(_) | Layout::VerifySources) && i == 3 {
            member.runtime.encoder_digest = digest("channel-encoder");
            step.observation.clear();
            task.observation.clear();
        }
        if let Layout::Linked(inputs) = layout
            && let Some(value) = inputs.get(i)
        {
            task.observation = vec![*value];
        }
        if i != 3 {
            task.scope.cell_id = id(&format!("peer-{i}"));
            member.cell_id = task.scope.cell_id.clone();
            task.operation_id = id("first");
            if i == 0 && layout == Layout::SecondDecision {
                family = CellFamilyV1::Control;
                role = CellRoleV1::Decision;
            }
            if i == 0 && layout == Layout::OtherGoal {
                task.objective_digest = digest("other-goal")
            }
            peers.push((task.clone(), trace));
        }
        rows.push(CellJournalPartitionV1 {
            scope: task.scope.clone(),
            definition: typed(mixed(member, trace)?, &task, family, role)?,
            source_frontier: task.source_frontier,
            writer_epoch: 1,
        });
    }
    let mut run =
        CellPopulationRunV1::open_with_kernel(file, witness, rows, /*max_records*/ 32)?;
    let encoder = CellRoleEncoderV1(&CohortEncoder);
    let mut device = Control(control);
    if layout == Layout::Normal {
        for (peer, temporal) in &peers {
            let receipt = run.step(&encoder, &mut device, peer.clone(), || 11)?;
            let snapshot = run.snapshot(&peer.scope)?;
            let checkpoint = snapshot
                .checkpoint
                .ok_or(CellExecutionError::InvalidInput)?;
            assert_eq!(
                matches!(&checkpoint, CellMixedCheckpointV1::Temporal(_)),
                *temporal
            );
            assert_eq!(checkpoint.digest(), receipt.checkpoint_after);
            if *temporal {
                assert!(matches!(
                    checkpoint.into_sparse_checkpoint(),
                    Err(CellExecutionError::IncompatibleBundle)
                ));
            }
        }
    }
    let scorer = DecisionScorer(Scorer(capture, CanonicalRiskRuleV1::HighOnlySlowPath));
    let clock = || 11;
    let stage = if matches!(layout, Layout::Linked(_) | Layout::VerifySources) {
        let [repr, mem, pred] = [&peers[0].0, &peers[1].0, &peers[2].0];
        let keys = [repr, mem, pred];
        for peer in keys {
            run.step(&encoder, &mut device, peer.clone(), clock)?;
        }
        if layout == Layout::VerifySources {
            check_sources(&run, &step, keys, &peers[4].0)?;
        }
        AgentdCellPopulationStageV1::from_witnessed_sources(
            run, encoder, device, clock, step, keys, scorer,
        )?
    } else if layout == Layout::SingletonEntry {
        AgentdCellPopulationStageV1::new(run, encoder, device, clock, step, scorer)?
    } else {
        AgentdCellPopulationStageV1::from_bound_population(
            run, encoder, device, clock, step, scorer,
        )?
    };
    Ok(Box::new(stage))
}

pub(in crate::intelligence_product::tests) fn decision(
    path: &Path,
    fixture: &Fixture,
    observation: u8,
    control: Arc<Mutex<ControlState>>,
    capture: Arc<Mutex<Vec<CellWitnessedCheckpointV1>>>,
) -> Box<dyn AgentdCellStageV1> {
    match build(path, fixture, observation, control, capture, Layout::Normal) {
        Ok(value) => value,
        Err(e) => panic!("cohort admission failed: {e:?}"),
    }
}

#[test]
fn mixed_stage_rejects_other_goals_multiple_decisions_and_nonsparse_controls_before_dispatch()
-> Result<(), Box<dyn std::error::Error>> {
    let control = Arc::new(Mutex::new(ControlState::default()));
    let capture = Arc::new(Mutex::new(Vec::new()));
    for layout in [
        Layout::OtherGoal,
        Layout::SecondDecision,
        Layout::TemporalDecision,
        Layout::SingletonEntry,
    ] {
        let home = tempfile::tempdir()?;
        let result = build(
            home.path(),
            &fixture(),
            /*observation*/ 3,
            Arc::clone(&control),
            Arc::clone(&capture),
            layout,
        );
        match layout {
            Layout::OtherGoal | Layout::SecondDecision => {
                assert!(matches!(result, Err(CellExecutionError::InvalidDefinition)))
            }
            Layout::TemporalDecision => assert!(matches!(
                result,
                Err(CellExecutionError::IncompatibleBundle)
            )),
            Layout::SingletonEntry => {
                assert!(matches!(result, Err(CellExecutionError::ScopeMismatch)))
            }
            Layout::Normal | Layout::Linked(_) | Layout::VerifySources => unreachable!(),
        }
    }
    let stats = control.lock().map_err(|_| "control")?;
    assert_eq!((stats.executions, stats.reads), (0, 0));
    assert!(capture.lock().map_err(|_| "capture")?.is_empty());
    Ok(())
}

#[test]
fn mixed_cohort_reopens_all_seven_without_reissuing_and_projects_only_the_control()
-> Result<(), Box<dyn std::error::Error>> {
    let home = tempfile::tempdir()?;
    let control = Arc::new(Mutex::new(ControlState::default()));
    let capture = Arc::new(Mutex::new(Vec::new()));
    for _ in 0..2 {
        let value = fixture();
        let mut cell = decision(
            home.path(),
            &value,
            /*observation*/ 3,
            Arc::clone(&control),
            Arc::clone(&capture),
        );
        let input = neural_input(&value);
        cell.complete(&input, value.inputs.intuition_request)
            .map_err(|_| "Cell completion")?;
    }
    let snapshots = capture.lock().map_err(|_| "capture")?;
    assert_eq!(snapshots.len(), 2);
    assert_eq!(snapshots[0], snapshots[1]);
    assert_eq!(
        snapshots[0].receipt.scope.cell_id,
        definition(&fixture()).cell_id
    );
    let stats = control.lock().map_err(|_| "control")?;
    assert_eq!((stats.executions, stats.reads), (7, 0));
    Ok(())
}

fn check_sources(
    run: &CellPopulationRunV1<FileAnchorWitnessStore, CellRoleKernelV1<CellMixedKernelV1>>,
    step: &CellStepInputV1,
    keys: [&CellStepInputV1; 3],
    evaluator: &CellStepInputV1,
) -> Result<(), CellExecutionError> {
    let [repr, mem, pred] = keys;
    let invalid = |keys| run.bind_decision_sources(step.clone(), keys).is_err();
    assert!(invalid([mem, repr, pred]));
    assert!(invalid([repr, mem, mem]));
    assert!(invalid([repr, mem, evaluator]));
    let mut changed = mem.clone();
    changed.observation[0] ^= 1;
    assert!(invalid([repr, &changed, pred]));
    let mut other = mem.clone();
    other.operation_id = id("missing");
    assert!(invalid([repr, &other, pred]));
    let mut later = mem.clone();
    later.monotonic_micros += 1;
    assert!(invalid([repr, &later, pred]));
    let mut cross = mem.clone();
    cross.ndu_snapshot_digest = digest("another-objective-state");
    assert!(invalid([repr, &cross, pred]));
    let mut raw = step.clone();
    raw.observation = vec![3];
    assert!(matches!(
        run.bind_decision_sources(raw, keys),
        Err(CellExecutionError::InvalidInput)
    ));
    let mut expired = step.clone();
    expired.deadline_micros += 1;
    assert!(matches!(
        run.bind_decision_sources(expired, keys),
        Err(CellExecutionError::DeadlineExceeded)
    ));
    let mut advanced = step.clone();
    advanced.source_frontier = digest("moved");
    assert!(matches!(
        run.bind_decision_sources(advanced, keys),
        Err(CellExecutionError::StaleSource)
    ));
    let frame = run.bind_decision_sources(step.clone(), keys)?.observation;
    let decode = |data: &[u8]| {
        CellEncodingRequestV1::<CellMixedKernelV1> {
            scope: &step.scope,
            source_frontier: step.source_frontier,
            encoder_digest: digest("channel-encoder"),
            observation: data,
            checkpoint: None,
        }
        .decision_channels_q24()
    };
    assert_eq!(decode(&frame)?, [3 * Q24 / 4; 3]);
    assert!(decode(&frame[..frame.len() - 1]).is_err());
    let mut altered = frame.clone();
    altered[0] ^= 1;
    assert!(decode(&altered).is_err());
    let mut unbound = frame.clone();
    unbound[4..36].fill(0);
    assert!(decode(&unbound).is_err());
    let mut overflow = frame;
    overflow[36..44].copy_from_slice(&i64::MAX.to_be_bytes());
    assert!(decode(&overflow).is_err());
    Ok(())
}

pub(in crate::intelligence_product::tests) fn linked(
    path: &Path,
    fixture: &Fixture,
    inputs: [u8; 3],
    control: Arc<Mutex<ControlState>>,
    capture: Arc<Mutex<Vec<CellWitnessedCheckpointV1>>>,
) -> Box<dyn AgentdCellStageV1> {
    // Fixed placeholder irrespective of intervention. Only the owner can
    // construct the decision frame. No label or expected action is passed.
    match build(
        path,
        fixture,
        /*observation*/ 0,
        control,
        capture,
        Layout::Linked(inputs),
    ) {
        Ok(c) => c,
        Err(e) => panic!("linked decision: {e:?}"),
    }
}

#[test]
fn linked_decision_rejects_invalid_keys_and_rebuilds_the_frame_after_reopen()
-> Result<(), Box<dyn std::error::Error>> {
    let home = tempfile::tempdir()?;
    let control = Arc::new(Mutex::new(ControlState::default()));
    let capture = Arc::new(Mutex::new(Vec::new()));
    for _ in 0..2 {
        let value = fixture();
        let mut cell = build(
            home.path(),
            &value,
            /*observation*/ 3,
            Arc::clone(&control),
            Arc::clone(&capture),
            Layout::VerifySources,
        )?;
        cell.complete(&neural_input(&value), value.inputs.intuition_request)
            .map_err(|_| "Cell completion")?;
    }
    let snapshots = capture.lock().map_err(|_| "capture")?;
    assert_eq!(snapshots.len(), 2);
    assert_eq!(snapshots[0], snapshots[1]);
    assert_eq!(snapshots[0].receipt.cost.consumed_input_bytes, 60);
    let stats = control.lock().map_err(|_| "control")?;
    assert_eq!((stats.executions, stats.reads), (4, 0));
    Ok(())
}
