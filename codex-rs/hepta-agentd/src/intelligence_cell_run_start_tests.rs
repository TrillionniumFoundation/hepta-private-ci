//! Original Cell-specific RunStart case, alongside the unchanged Current case.
use super::*;

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn canonical_runner_uses_the_durable_running_generation_and_fence() {
    use codex_hepta_contracts::AgentId;
    use codex_hepta_fleet::ResourceBudget;
    use codex_hepta_paths::HeptaFleetRoot;

    let mut owners = owner_bindings();
    let evaluator = owners
        .iter_mut()
        .find(|owner| owner.owner_id.as_str() == "learning.eval")
        .expect("evaluation owner");
    evaluator.key_digest = crate::intelligence_product::evaluation_tests::fixture_evaluator_key_digest();
    evaluator.key_epoch = 1;
    let mut fixture = fixture_with_owners(owners);
    let eval_binding = AgentdEvaluationBindingV1 {
        run_id: fixture.request.run_id.clone(),
        objective_digest: fixture.request.snapshot.objective_digest(),
        snapshot_digest: fixture.request.snapshot.digest(),
        context_receipt_digest: compile(fixture.inputs.context_request.clone())
            .expect("actual context compiler")
            .context_digest,
        candidate_set_digest: codex_hepta_intelligence::build_legal_candidates(
            fixture.request.legal_candidates.clone(),
        )
        .expect("actual legal candidates")
        .candidate_set_digest,
        selected_candidate_id: fixture.inputs.evaluation_request.candidate_id.clone(),
    };
    let (evaluation_trust, signed_evaluation) =
        crate::intelligence_product::evaluation_tests::evidence_fixture(&eval_binding, wall_clock_ms().expect("clock"));
    fixture.inputs.signed_evaluation = Some(signed_evaluation);
    let tmp = authority_test_directory().expect("temporary authority root");
    let root = tmp.path().canonicalize().expect("absolute path");
    let fleet = HeptaFleetRoot::parse(root.join("fleet")).expect("fleet");
    let agent_id = AgentId::parse("00000000-0000-4000-8000-000000000032").expect("test agent");
    let layout = fleet.layout().agent(&agent_id);
    let running = fixture.request.snapshot.body_generation().get();
    let identity = crate::AgentdIdentity {
        agent_id,
        spawn_generation: running.checked_sub(1).expect("spawn predecessor"),
        home_root: layout.home_root().to_owned(),
        run_root: layout.run_root().to_owned(),
        fleet_root: root.join("fleet"),
        workspace: root.join("work"),
        control_socket: root.join("control.sock"),
        app_server_socket: root.join("app.sock"),
        resources: ResourceBudget::local_default(),
        layout,
    };
    let mut record = run_record(&fixture, "agent.product");
    record.snapshot.objective_digest = fixture.request.snapshot.objective_digest();
    record.snapshot.authority_epoch = fixture.request.snapshot.authority_epoch();
    record.snapshot.generation = running;
    let fence = crate::state::objective_run_fence(&identity, running);
    record.snapshot.fence_digest = Digest32::from_str(&fence).expect("durable fence");
    record.admission.deadline_unix_micros = (wall_clock_ms().expect("clock") + 60_000) * 1000;
    record.authentication.expires_at_ms = record.admission.deadline_unix_micros / 1000;

    let authority = root.join("authority.json");
    write_authority_file(
        &authority,
        &fixture.owners,
        fixture.request.snapshot.revocation_frontier_digest(),
    );
    let cell = cell::support::stage(
        &root,
        &fixture,
        /*observation*/ 3,
        std::sync::Arc::new(std::sync::Mutex::new(cell::support::ControlState::default())),
        std::sync::Arc::new(std::sync::Mutex::new(Vec::new())),
    );
    let invocation = crate::AgentdIntelligenceInvocationV1 {
        request: fixture.request,
        inputs: fixture.inputs,
        intuition_product: None,
    };
    invocation
        .validate(&identity, &record)
        .expect("matching Running generation");
    let mut shifted = record.clone();
    shifted.snapshot.generation = identity.spawn_generation;
    assert!(invocation.validate(&identity, &shifted).is_err());
    shifted.snapshot.generation = running;
    shifted.snapshot.fence_digest = digest("foreign process fence");
    assert!(invocation.validate(&identity, &shifted).is_err());
    let runner = fixture_runner(authority, authority_verifier())
        .expect("registered seven-owner runner")
        .with_evaluation_trust(evaluation_trust)
        .expect("activated independent evaluator trust");
    let completed = runner
        .prepare_cell_for_run_start(
            &record,
            invocation.request,
            invocation.inputs,
            cell.scope().clone(),
            cell,
            /*selected_evaluation*/ None,
        )
        .await
        .expect("owner preparation");
    let AgentdIntelligenceProductOutcomeV1::Ready(prepared) = completed.outcome else {
        panic!("expected ready fixture");
    };
    assert_eq!(prepared.run_snapshot().generation, running);
    assert_eq!(prepared.context_attachment().generation, running);
    assert_eq!(prepared.run_snapshot().fence_digest, fence);
    assert_eq!(prepared.context_attachment().fence_digest, fence);
}
