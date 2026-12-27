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
    let (step, base, file, witness) = components(path, fixture, observation, "agent.product");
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
        for (peer, temporal) in peers {
            let receipt = run.step(&encoder, &mut device, peer.clone(), || 11)?;
            let snapshot = run.snapshot(&peer.scope)?;
            let checkpoint = snapshot
                .checkpoint
                .ok_or(CellExecutionError::InvalidInput)?;
            assert_eq!(
                matches!(&checkpoint, CellMixedCheckpointV1::Temporal(_)),
                temporal
            );
            assert_eq!(checkpoint.digest(), receipt.checkpoint_after);
            if temporal {
                assert!(matches!(
                    checkpoint.into_sparse_checkpoint(),
                    Err(CellExecutionError::IncompatibleBundle)
                ));
            }
        }
    }
    let scorer = DecisionScorer(Scorer(capture, CanonicalRiskRuleV1::HighOnlySlowPath));
    let clock = || 11;
    let stage = if layout == Layout::SingletonEntry {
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
            Layout::Normal => unreachable!(),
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
