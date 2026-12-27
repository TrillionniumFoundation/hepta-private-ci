use super::*;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::CellCapabilityProfileV1;
use codex_hepta_types::CellDefinitionV2;
use codex_hepta_types::CellPersistenceClassV1;
use codex_hepta_types::CellRoleMetricProfileV1;
use codex_hepta_types::CellRoleV1;
use codex_hepta_types::CellUpdateModeV1;

struct DecisionScorer(Scorer);

impl AgentdCellScoringPortV1 for DecisionScorer {
    fn score_committed(
        &mut self,
        features: &AgentdCommittedCellFeaturesV1,
        template: CalibratedDecisionRequestV1,
    ) -> Result<AgentdCellScoredPolicyV1, codex_hepta_intelligence::CanonicalPortFailureV1> {
        assert_eq!(
            features.role(),
            Some((CellFamilyV1::Control, CellRoleV1::Decision))
        );
        self.0.score_committed(features, template)
    }
}

fn bound(
    path: &Path,
    fixture: &Fixture,
    observation: u8,
    control: Arc<Mutex<ControlState>>,
    capture: Arc<Mutex<Vec<CellWitnessedCheckpointV1>>>,
    role: CellRoleV1,
) -> Result<Box<dyn AgentdCellStageV1>, CellExecutionError> {
    let (step, base, file, witness) = components(path, fixture, observation, "agent.product");
    let definition = typed(base, &step, CellFamilyV1::Control, role)?;
    let run = CellPopulationRunV1::open_with_kernel(
        file,
        witness,
        vec![CellJournalPartitionV1 {
            scope: step.scope.clone(),
            definition,
            source_frontier: step.source_frontier,
            writer_epoch: 1,
        }],
        /*max_records*/ 32,
    )?;
    let clock = Arc::clone(&control);
    let stage = AgentdCellPopulationStageV1::new(
        run,
        CellRoleEncoderV1(&Encoder),
        Control(control),
        move || {
            clock
                .lock()
                .map_or(0, |value| value.now_micros.unwrap_or(11))
        },
        step,
        DecisionScorer(Scorer(capture, CanonicalRiskRuleV1::HighOnlySlowPath)),
    )?;
    Ok(Box::new(stage))
}

pub(in crate::intelligence_product::tests) fn decision(
    path: &Path,
    fixture: &Fixture,
    observation: u8,
    control: Arc<Mutex<ControlState>>,
    capture: Arc<Mutex<Vec<CellWitnessedCheckpointV1>>>,
) -> Box<dyn AgentdCellStageV1> {
    match bound(
        path,
        fixture,
        observation,
        control,
        capture,
        CellRoleV1::Decision,
    ) {
        Ok(stage) => stage,
        Err(e) => panic!("decision stage failed: {e:?}"),
    }
}

#[test]
fn planning_and_routing_cannot_enter_the_canonical_decision_slot()
-> Result<(), Box<dyn std::error::Error>> {
    let control = Arc::new(Mutex::new(ControlState::default()));
    let captured = Arc::new(Mutex::new(Vec::new()));
    for role in [
        CellRoleV1::Planner,
        CellRoleV1::Value,
        CellRoleV1::Router,
        CellRoleV1::Communication,
    ] {
        let dir = tempfile::tempdir()?;
        let result = bound(
            dir.path(),
            &fixture(),
            /*observation*/ 3,
            Arc::clone(&control),
            Arc::clone(&captured),
            role,
        );
        assert!(matches!(result, Err(CellExecutionError::InvalidDefinition)));
    }
    let state = control.lock().map_err(|_| "control")?;
    assert_eq!((state.executions, state.reads), (0, 0));
    assert!(captured.lock().map_err(|_| "capture")?.is_empty());
    Ok(())
}

#[test]
fn typed_cold_stage_observes_the_same_effective_definition_and_does_not_dispatch_twice()
-> Result<(), Box<dyn std::error::Error>> {
    let directory = tempfile::tempdir()?;
    let control = Arc::new(Mutex::new(ControlState::default()));
    let captured = Arc::new(Mutex::new(Vec::new()));
    for _ in 0..2 {
        let value = fixture();
        let mut cell = decision(
            directory.path(),
            &value,
            /*observation*/ 3,
            Arc::clone(&control),
            Arc::clone(&captured),
        );
        let input = neural_input(&value);
        cell.complete(&input, value.inputs.intuition_request)
            .map_err(|_| "Cell completion")?;
    }
    let records = captured.lock().map_err(|_| "capture")?;
    assert_eq!(records.len(), 2);
    assert_eq!(records[0], records[1]);
    assert_ne!(
        records[0].partition_snapshot.definition_digest,
        definition(&fixture()).semantic_digest()?
    );
    let state = control.lock().map_err(|_| "control")?;
    assert_eq!((state.executions, state.reads), (1, 0));
    Ok(())
}

fn typed<K: CellKernelV1>(
    base: CellDefinitionV1<K>,
    step: &CellStepInputV1,
    family: CellFamilyV1,
    role: CellRoleV1,
) -> Result<CellDefinitionV1<CellRoleKernelV1<K>>, CellExecutionError> {
    let profile = CellRoleMetricProfileV1::standard_for_role(
        role,
        step.objective_digest,
        digest("no-change"),
        digest("acceptance"),
        digest("future"),
    );
    let capability_profile = CellCapabilityProfileV1 {
        role,
        observation_schema_digest: if base.runtime.encoder_digest == digest("channel-encoder") {
            codex_hepta_neuron::CellMixedKernelV1::decision_channel_schema_digest()
        } else {
            digest("observations")
        },
        output_schema_digest: digest("outputs"),
        state_schema_digest: base.state_schema_digest,
        input_port_digest: digest("input-port"),
        output_port_digest: digest("output-port"),
        termination_port_digest: digest("terminal"),
        owner_module: id("proposal"),
        persistence_class: CellPersistenceClassV1::Checkpointed,
        update_mode: CellUpdateModeV1::InferenceOnly,
        fallback_role: None,
        objective_digest: step.objective_digest,
        resource_budget_digest: digest("resource"),
        evaluation_profile_digest: profile
            .content_digest()
            .map_err(|_| CellExecutionError::InvalidDefinition)?,
        authority: AuthorityPosture::DENY_ALL,
    };
    let desc = CellDefinitionV2 {
        cell_id: base.cell_id.clone(),
        generation: base.runtime.generation,
        scope_digest: step.scope.digest(),
        lineage_digest: digest("lineage"),
        role,
        owner_module: capability_profile.owner_module.clone(),
        capability_profile,
        parameter_bundle_digest: base.bundle_digest,
        state_schema_digest: base.state_schema_digest,
        port_abi_digest: digest("scoring"),
        objective_digest: step.objective_digest,
        fallback_role: None,
        evidence_owner: id("learning.eval"),
        authority: AuthorityPosture::DENY_ALL,
    };
    base.bind_role(family, &step.scope, desc, profile)
}

#[path = "intelligence_cell_cohort_tests.rs"]
pub(in crate::intelligence_product::tests) mod cohort;
