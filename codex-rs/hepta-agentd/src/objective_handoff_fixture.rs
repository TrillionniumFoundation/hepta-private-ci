//! Synthetic owner fixture: actual objective publication and seven-owner
//! preparation/admission, but no AuthBus socket or qualified production policy.
use super::*;
use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_intelligence::ObjectiveRunBindingsV1;
use codex_hepta_intelligence::compile_and_publish_objective_run_v1;
use codex_hepta_learning_ledger::DurableRunStartJournal;
use codex_hepta_learning_ledger::RunStartAppendReceipt;
use codex_hepta_learning_ledger::RunStartObjectiveDispositionV1;
use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_paths::HeptaFleetRoot;

pub(crate) async fn synthetic_handoff_fixture() -> (
    tempfile::TempDir,
    crate::AgentdIdentity,
    RunStartRecordV1,
    RunStartAppendReceipt,
    AgentdIntelligenceAdmittedOutcomeV1,
) {
    let (value, trust) = signed::signed_fixture();
    let directory = tempfile::tempdir().expect("directory");
    let root = directory.path().canonicalize().expect("absolute root");
    let agent_id = AgentId::parse("00000000-0000-4000-8000-000000000041").expect("agent");
    let layout = HeptaFleetRoot::parse(root.join("fleet"))
        .expect("fleet")
        .layout()
        .agent(&agent_id);
    let identity = crate::AgentdIdentity {
        agent_id,
        spawn_generation: 2,
        home_root: layout.home_root().to_owned(),
        run_root: layout.run_root().to_owned(),
        fleet_root: root.join("fleet"),
        workspace: root.join("work"),
        control_socket: root.join("control.sock"),
        app_server_socket: root.join("app.sock"),
        resources: ResourceBudget::local_default(),
        layout,
    };
    let authority = root.join("authority.json");
    write_authority_file(
        &authority,
        &value.owners,
        value.request.snapshot.revocation_frontier_digest(),
    );
    let runner = AgentdIntelligenceProductRunnerV1::new(authority, authority_verifier())
        .expect("runner")
        .with_evaluation_trust(trust)
        .expect("evaluator trust");
    // The compatibility runner uses this frozen coordinator generation/fence.
    // This fixture is not the separate AuthBus/Fleet-generation admission proof.
    let mut fence = b"hepta:agentd:objective-fence:v1\0".to_vec();
    fence.extend_from_slice(identity.agent_id.as_str().as_bytes());
    fence.extend_from_slice(&3_u64.to_be_bytes());
    fence.extend_from_slice(&3_u64.to_be_bytes());
    let template = crate::objective_runtime::test_run_start_record(
        value.request.run_id.as_str(),
        /*sequence*/ 1,
        RunStartObjectiveDispositionV1::Compiled,
    );
    let file = std::fs::OpenOptions::new()
        .create_new(true)
        .read(true)
        .write(true)
        .open(root.join("run-start.journal"))
        .expect("new journal");
    let mut journal =
        DurableRunStartJournal::create(file, digest("journal"), /*max_records*/ 4)
            .expect("journal");
    let publication = compile_and_publish_objective_run_v1(
        &value.inputs.objective_envelope,
        &value.inputs.objective_profile,
        &value.inputs.objective_context,
        ObjectiveRunBindingsV1 {
            authentication: template.authentication,
            run_id: value.request.run_id.clone(),
            runtime_body_digest: template.runtime_body_digest,
            preference_state_digest: template.snapshot.preference_state_digest,
            model_tuple_digest: template.snapshot.model_tuple_digest,
            prompt_registry_digest: template.snapshot.prompt_registry_digest,
            artifact_set_digest: template.snapshot.artifact_set_digest,
            authority_epoch: value.request.snapshot.authority_epoch(),
            generation: 3,
            fence_digest: Digest32::of_bytes(&fence),
            expected_run_start_head: Digest32::ZERO,
        },
        &mut journal,
    )
    .expect("actual compiler and durable publication");
    let record = journal
        .get(&value.request.run_id)
        .expect("readback")
        .expect("published record")
        .clone();
    let mut coordinator = AgentRunCoordinator::compose_runtime(RuntimeComposition {
        agent_id: identity.agent_id.to_string(),
        supervisor_generation: 3,
        agentd_generation: 3,
        configuration_digest: digest("configuration").to_string(),
        ports_digest: digest("ports").to_string(),
        max_active_runs: 1,
    })
    .expect("coordinator");
    let admitted = runner
        .prepare_and_admit(&mut coordinator, value.request, value.inputs)
        .await
        .expect("actual owner preparation and context admission");
    let AgentdIntelligenceAdmittedOutcomeV1::Ready { prepared, .. } = &admitted else {
        panic!("ready fixture");
    };
    assert_eq!(
        prepared.run_snapshot().fence_digest,
        record.snapshot.fence_digest.to_string()
    );
    (
        directory,
        identity,
        record,
        publication.publication,
        admitted,
    )
}
