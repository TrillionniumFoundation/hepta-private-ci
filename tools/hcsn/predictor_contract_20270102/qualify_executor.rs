//! Exercise the existing qualification executor with real WorldModel output.
//! The supplied state bytes and cell definition are explicit test fixtures.
//! No durable owner, journal write, native count posterior or business outcome
//! is claimed by this receipt-boundary regression.

use codex_hepta_bellman_operator::fit_transition_model;
use codex_hepta_bellman_operator::predict_transition;
use codex_hepta_bellman_operator::WorldModelPredictionV1;
use codex_hepta_bellman_operator::WorldModelSampleV1;
use codex_hepta_cell_roles::CellAdapterContextV1;
use codex_hepta_cell_roles::LearnedRoleRuntimeInputV1;
use codex_hepta_cell_roles::PredictorAdapterV1;
use codex_hepta_learning_artifacts::AdapterRoleQualificationExecutorV1;
use codex_hepta_learning_artifacts::RoleQualificationExecutorErrorV1;
use codex_hepta_learning_artifacts::RoleQualificationStepExecutorV1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::CellCapabilityProfileV1;
use codex_hepta_types::CellDefinitionV2;
use codex_hepta_types::CellPersistenceClassV1;
use codex_hepta_types::CellRoleV1;
use codex_hepta_types::CellStepStatusV1;
use codex_hepta_types::CellUpdateModeV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("stable fixture identity")
}

fn digest(seed: u8) -> Digest32 {
    Digest32::of_bytes(&[seed])
}

fn fixture_definition() -> CellDefinitionV2 {
    let owner_module = id(PredictorAdapterV1::OWNER_MODULE);
    let profile = CellCapabilityProfileV1 {
        role: CellRoleV1::Predictor,
        observation_schema_digest: digest(/*seed*/ 1),
        output_schema_digest: digest(/*seed*/ 2),
        state_schema_digest: digest(/*seed*/ 3),
        input_port_digest: digest(/*seed*/ 4),
        output_port_digest: digest(/*seed*/ 5),
        termination_port_digest: digest(/*seed*/ 6),
        owner_module: owner_module.clone(),
        persistence_class: CellPersistenceClassV1::Checkpointed,
        update_mode: CellUpdateModeV1::InferenceOnly,
        fallback_role: Some(CellRoleV1::Evaluator),
        objective_digest: digest(/*seed*/ 7),
        resource_budget_digest: digest(/*seed*/ 8),
        evaluation_profile_digest: digest(/*seed*/ 9),
        authority: AuthorityPosture::DENY_ALL,
    };
    CellDefinitionV2 {
        cell_id: id("cell.predictor.contract.executor"),
        generation: Generation::new(/*value*/ 3).expect("generation"),
        scope_digest: digest(/*seed*/ 10),
        lineage_digest: digest(/*seed*/ 11),
        role: profile.role,
        capability_profile: profile.clone(),
        parameter_bundle_digest: digest(/*seed*/ 12),
        state_schema_digest: profile.state_schema_digest,
        port_abi_digest: digest(/*seed*/ 13),
        owner_module,
        objective_digest: profile.objective_digest,
        fallback_role: profile.fallback_role,
        evidence_owner: id("observer.predictor.fixture"),
        authority: AuthorityPosture::DENY_ALL,
    }
}

fn fixture_context(definition: &CellDefinitionV2) -> CellAdapterContextV1 {
    CellAdapterContextV1 {
        cell_id: definition.cell_id.clone(),
        generation: definition.generation,
        scope_digest: definition.scope_digest,
        role: definition.role,
        capability_digest: definition.capability_digest().expect("capability"),
        input_frontier_digest: digest(/*seed*/ 14),
        state_predecessor_digest: digest(/*seed*/ 15),
        resource_receipt_digest: digest(/*seed*/ 16),
        evidence_digest: digest(/*seed*/ 17),
    }
}

fn original_prediction() -> WorldModelPredictionV1 {
    let samples = [
        ("sample.a", "state.a", -FixedQ32::ONE.raw(), 20),
        ("sample.b", "state.b", 0, 21),
        ("sample.c", "state.b", FixedQ32::ONE.raw(), 22),
    ]
    .into_iter()
    .map(
        |(sample_id, next_state_id, outcome, evidence)| WorldModelSampleV1 {
            sample_id: id(sample_id),
            state_id: id("state.before"),
            action_id: id("action.inspect"),
            next_state_id: id(next_state_id),
            outcome: FixedQ32::from_raw(outcome),
            evidence_digest: digest(evidence),
        },
    )
    .collect();
    let model = fit_transition_model(id("world.model"), digest(/*seed*/ 23), samples)
        .expect("original fit_transition_model");
    predict_transition(&model, &id("state.before"), &id("action.inspect"))
        .expect("original predict_transition")
}

fn main() {
    let mode = std::env::args().nth(1).expect("baseline or patched mode");
    assert!(mode == "baseline" || mode == "patched");
    let definition = fixture_definition();
    let context = fixture_context(&definition);
    let fixture_state = b"explicit-supplied-state-fixture";
    let prediction = original_prediction();
    let projection = PredictorAdapterV1::adapt(&context, &prediction).expect("valid projection");
    let mut executor = AdapterRoleQualificationExecutorV1::new(
        LearnedRoleRuntimeInputV1::Predictor(prediction.clone()),
        context.clone(),
        fixture_state.to_vec(),
    )
    .expect("existing executor");
    let valid = executor
        .execute_step(
            &definition,
            context.input_frontier_digest,
            context.state_predecessor_digest,
        )
        .expect("valid executor receipt");
    let mut expected_receipt = projection.receipt;
    expected_receipt.state_successor_digest = Digest32::of_bytes(fixture_state);
    assert_eq!(valid.step, expected_receipt);
    assert_eq!(valid.state_bytes, fixture_state);
    assert_eq!(valid.step.status, CellStepStatusV1::Accepted);
    assert_eq!(valid.step.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(
        executor.execute_step(
            &definition,
            context.input_frontier_digest,
            context.state_predecessor_digest,
        ),
        Err(RoleQualificationExecutorErrorV1::Unavailable)
    );

    let mut cases = Vec::new();
    let mut value = prediction.clone();
    value.synthetic = false;
    cases.push(("synthetic_marker", value));
    let mut value = prediction.clone();
    value.mean_outcome = FixedQ32::from_raw(FixedQ32::ONE.raw() + 1);
    cases.push(("outcome_above_domain", value));
    let mut value = prediction.clone();
    value.mean_outcome = FixedQ32::from_raw(-FixedQ32::ONE.raw() - 1);
    cases.push(("outcome_below_domain", value));
    let mut value = prediction.clone();
    value.branches[0].count = 0;
    cases.push(("zero_count", value));
    let mut value = prediction.clone();
    value.branches[1].next_state_id = value.branches[0].next_state_id.clone();
    cases.push(("duplicate_next_state", value));
    let mut value = prediction.clone();
    value.branches[0].probability = ProbabilityQ32::ZERO;
    cases.push(("missing_probability_mass", value));
    let mut value = prediction;
    value.branches[0].probability = ProbabilityQ32::ONE;
    cases.push(("excess_probability_mass", value));

    let mut accepted = 0;
    let mut results = Vec::new();
    for (name, changed) in cases {
        let mut executor = AdapterRoleQualificationExecutorV1::new(
            LearnedRoleRuntimeInputV1::Predictor(changed),
            context.clone(),
            fixture_state.to_vec(),
        )
        .expect("same existing executor");
        let output = executor.execute_step(
            &definition,
            context.input_frontier_digest,
            context.state_predecessor_digest,
        );
        if mode == "baseline" {
            let output = output.expect("preimage admitted this invalid prediction");
            assert_eq!(output.step.status, CellStepStatusV1::Accepted);
            assert_eq!(output.step.authority, AuthorityPosture::DENY_ALL);
            assert_eq!(output.state_bytes, fixture_state);
            assert_eq!(
                output.step.state_successor_digest,
                Digest32::of_bytes(fixture_state)
            );
            accepted += 1;
        } else {
            assert_eq!(output, Err(RoleQualificationExecutorErrorV1::Unavailable));
        }
        results.push(format!("\"{name}\""));
    }
    println!(
        "{{\"schema\":\"hepta.b4.predictor-executor-regression.v1\",\"mode\":\"{mode}\",\"valid_accepted\":1,\"consumed_executor_rejected\":1,\"invalid_cases\":[{}],\"invalid_accepted\":{accepted},\"invalid_rejected\":{},\"durable_owner_writes\":0,\"business_outcomes\":0}}",
        results.join(","),
        7 - accepted
    );
}
