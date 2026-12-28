use super::*;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("test id")
}

fn digest(seed: u8) -> Digest32 {
    Digest32::from_array([seed; 32])
}

fn policy() -> CellSplitProposalPolicyV1 {
    CellSplitProposalPolicyV1::new(CellSplitProposalPolicyInputV1 {
        policy_id: id("policy.cell-split"),
        proposer_id: id("proposer.cell-split"),
        evaluator_id: id("evaluator.cell-split"),
        organ_id: id("organ.retrieval"),
        utility_regression_threshold_q24: 100,
        task_coverage_gap_ppm: 10_000,
        latency_pressure_micros: 900,
        resident_pressure_bytes: 90_000,
        child_count: 3,
        child_id_prefix: id("cell.child"),
        parent_disposition: CellParentDispositionV1::KeepShadow,
        base_mode: CellBundleModeV1::SharedImmutable,
        organ_adapter_mode: CellBundleModeV1::SharedImmutable,
        cell_adapter_mode: CellBundleModeV1::CloneMutable,
        head_mode: CellBundleModeV1::CloneMutable,
        recurrent_transform: CellStateTransformKindV1::Partition,
        eligibility_transform: CellStateTransformKindV1::Partition,
        optimizer_transform: CellStateTransformKindV1::Reset,
        cache_policy: CellCachePolicyV1::Revalidate,
        in_flight_policy: CellInFlightPolicyV1::Drain,
        training_steps_per_child: 20,
        evaluation_steps_per_child: 30,
        resident_bytes_per_child: 100,
        checkpoint_bytes_per_child: 120,
        communication_bytes_per_child: 50,
        migration_bytes_per_child: 40,
    })
    .expect("policy")
}

fn telemetry() -> CellSplitTelemetryObservationV1 {
    CellSplitTelemetryObservationV1 {
        parent_cell_id: id("cell.parent"),
        parent_generation: Generation::new(/*value*/ 7).expect("generation"),
        parent_bundle_digest: digest(/*seed*/ 1),
        baseline_utility_q24: 1_000,
        observed_utility_q24: 800,
        observed_task_coverage_ppm: 500_000,
        target_task_coverage_ppm: 700_000,
        p95_latency_micros: 500,
        resident_bytes: 50_000,
        communication_bytes: 100,
        training_steps: 2,
        migration_bytes: 3,
        evidence_digest: digest(/*seed*/ 2),
        observation_sequence: 4,
        observed_at_micros: 99,
    }
}

fn context() -> CellSplitPlannerContextV1 {
    CellSplitPlannerContextV1 {
        parent_scope_digest: digest(/*seed*/ 10),
        parent_definition_digest: digest(/*seed*/ 11),
        parent_input_port_digest: digest(/*seed*/ 12),
        parent_output_port_digest: digest(/*seed*/ 13),
        circuit_route_digest: digest(/*seed*/ 14),
        abi_digest: digest(/*seed*/ 15),
        base_digest: digest(/*seed*/ 16),
        organ_adapter_digest: digest(/*seed*/ 17),
        state_schema_digest: digest(/*seed*/ 18),
        compatibility_digest: digest(/*seed*/ 19),
        no_change_baseline_id: id("baseline.no-change"),
        evaluation_id: id("evaluation.cell-split"),
        rollback_predecessor_digest: digest(/*seed*/ 20),
    }
}

#[test]
fn telemetry_signal_is_deterministic_and_uses_utility_priority() {
    let policy = policy();
    let telemetry = telemetry();
    let first = cell_split_signal_from_telemetry_v1(&telemetry, &policy).expect("signal");
    let second = cell_split_signal_from_telemetry_v1(&telemetry, &policy).expect("signal");
    assert_eq!(first, second);
    assert_eq!(first.trigger, CellSplitProposalTriggerV1::UtilityRegression);
    assert_eq!(first.policy_digest, policy.policy_digest());
    assert_eq!(first.trigger_evidence_digest, telemetry.content_digest());
}

#[test]
fn telemetry_signal_rejects_no_trigger_and_bad_coverage() {
    let policy = policy();
    let mut observation = telemetry();
    observation.baseline_utility_q24 = observation.observed_utility_q24;
    observation.target_task_coverage_ppm = observation.observed_task_coverage_ppm;
    observation.p95_latency_micros = 1;
    observation.resident_bytes = 1;
    assert_eq!(
        cell_split_signal_from_telemetry_v1(&observation, &policy),
        Err(CellSplitPlannerErrorV1::NoTrigger)
    );
    observation.target_task_coverage_ppm = MAX_COVERAGE_PPM_V1 + 1;
    assert_eq!(
        cell_split_signal_from_telemetry_v1(&observation, &policy),
        Err(CellSplitPlannerErrorV1::InvalidTelemetry)
    );
}

#[test]
fn governed_planner_replays_to_a_valid_complete_plan() {
    let policy = policy();
    let telemetry = telemetry();
    let signal = cell_split_signal_from_telemetry_v1(&telemetry, &policy).expect("signal");
    let first = CellSplitGovernedPlannerV1::synthesize(&signal, &policy, &context(), &telemetry)
        .expect("plan");
    let second = CellSplitGovernedPlannerV1::synthesize(&signal, &policy, &context(), &telemetry)
        .expect("plan");
    assert_eq!(first, second);
    assert_eq!(first.children.len(), 3);
    assert_eq!(first.predecessor_generation.get(), 7);
    assert_eq!(first.successor_generation.get(), 8);
    assert_eq!(first.children[0].child_cell_id, id("cell.child.01"));
    assert_eq!(first.children[2].child_cell_id, id("cell.child.03"));
    assert_eq!(
        first.inheritance.children[0].base_digest,
        digest(/*seed*/ 16)
    );
    assert_ne!(
        first.inheritance.children[0].cell_adapter_digest,
        first.inheritance.children[1].cell_adapter_digest
    );
    assert!(first.evaluation.evaluation_receipt_digest.is_zero());
    assert!(first.validate_plan().is_ok());
}

#[test]
fn planner_rejects_tampered_policy_and_telemetry_binding() {
    let policy = policy();
    let telemetry = telemetry();
    let signal = cell_split_signal_from_telemetry_v1(&telemetry, &policy).expect("signal");
    let mut other = telemetry.clone();
    other.observation_sequence += 1;
    assert_eq!(
        CellSplitGovernedPlannerV1::synthesize(&signal, &policy, &context(), &other),
        Err(CellSplitPlannerErrorV1::Binding("signal policy/telemetry"))
    );
    let mut tampered_policy = policy;
    tampered_policy.child_count = 4;
    assert_eq!(
        CellSplitGovernedPlannerV1::synthesize(&signal, &tampered_policy, &context(), &telemetry),
        Err(CellSplitPlannerErrorV1::PolicyDigest)
    );
}

struct Source {
    observation: CellSplitTelemetryObservationV1,
}

impl CellSplitTelemetrySourceV1 for Source {
    type Error = &'static str;

    fn observe(
        &mut self,
        _parent_cell_id: &StableId,
    ) -> Result<CellSplitTelemetryObservationV1, Self::Error> {
        Ok(self.observation.clone())
    }
}

#[test]
fn telemetry_source_adapter_binds_parent() {
    let policy = policy();
    let mut source = Source {
        observation: telemetry(),
    };
    let signal =
        collect_cell_split_signal_v1(&mut source, &id("cell.parent"), &policy).expect("signal");
    assert_eq!(signal.parent_cell_id, id("cell.parent"));
    assert_eq!(
        collect_cell_split_signal_v1(&mut source, &id("cell.other"), &policy),
        Err(CellSplitPlannerErrorV1::Binding("telemetry parent"))
    );
}

#[test]
fn copy_plans_preserve_the_admitted_state_schema() {
    let mut policy = policy();
    policy.recurrent_transform = CellStateTransformKindV1::Copy;
    policy.eligibility_transform = CellStateTransformKindV1::Copy;
    policy.optimizer_transform = CellStateTransformKindV1::Copy;
    policy.policy_digest = policy.compute_digest();
    let telemetry = telemetry();
    let context = context();
    let signal = cell_split_signal_from_telemetry_v1(&telemetry, &policy).expect("signal");
    let split = CellSplitGovernedPlannerV1::synthesize(&signal, &policy, &context, &telemetry)
        .expect("copy plan");
    split.validate_plan().expect("current strict plan contract");
    for transform in [
        &split.state.recurrent,
        &split.state.eligibility,
        &split.state.optimizer,
    ] {
        assert_eq!(transform.source_schema_digest, context.state_schema_digest);
        assert_eq!(transform.target_schema_digest, context.state_schema_digest);
        assert_eq!(transform.mapping_digest, Digest32::ZERO);
    }
    let mut invalid = split;
    invalid.state.recurrent.target_schema_digest = digest(/*seed*/ 240);
    assert!(invalid.validate_plan().is_err());
}
