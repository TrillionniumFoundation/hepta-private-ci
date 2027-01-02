use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_learning_ledger::RunStartObjectiveDispositionV1;
use codex_hepta_paths::HeptaFleetRoot;

use super::AgentdIntelligenceInvocationV1;
use crate::AgentdError;
use crate::AgentdIdentity;
use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_types::Digest32;

#[test]
fn unavailable_request_owner_does_not_contact_other_owners() {
    let temp = tempfile::tempdir().expect("temporary host fixture");
    let root = temp.path().canonicalize().expect("fixture absolute path");
    let fleet_root = root.join("fleet");
    let fleet = HeptaFleetRoot::parse(fleet_root.clone()).expect("fixture fleet");
    let agent_id = AgentId::parse("00000000-0000-4000-8000-000000000032").expect("fixture Agent");
    let layout = fleet.layout().agent(&agent_id);
    let identity = AgentdIdentity {
        agent_id,
        spawn_generation: 2,
        home_root: layout.home_root().to_owned(),
        run_root: layout.run_root().to_owned(),
        fleet_root,
        workspace: root.join("work"),
        control_socket: root.join("control.sock"),
        app_server_socket: root.join("app.sock"),
        resources: ResourceBudget::local_default(),
        layout,
    };
    let mut record = crate::objective_runtime::test_run_start_record(
        "run.owner.unavailable",
        /*sequence*/ 1,
        RunStartObjectiveDispositionV1::Compiled,
    );
    record.snapshot.generation = identity.spawn_generation + 1;
    record.snapshot.fence_digest =
        crate::state::objective_run_fence(&identity, record.snapshot.generation)
            .parse()
            .expect("fixture owner fence");
    let mut scope_bytes = b"hepta:agentd:signed-objective:v1\0".to_vec();
    scope_bytes.extend_from_slice(identity.agent_id.as_str().as_bytes());
    record.authentication.scope_digest = Digest32::of_bytes(&scope_bytes);
    let mut journal = codex_hepta_learning_ledger::DurableRunStartJournal::create(
        tempfile::tempfile().expect("request-owner fixture journal file"),
        Digest32::of_bytes(b"agentd.request-owner.publication-fixture"),
        1,
    )
    .expect("request-owner fixture journal");
    let publication = journal
        .append(Digest32::ZERO, record.clone())
        .expect("actual request-owner fixture publication");
    let published = crate::AgentdPublishedRunStartV1::from_fixture_publication(
        &identity,
        &record,
        &publication,
    )
    .expect("bound request-owner fixture publication");
    let provider = AgentdIntelligenceInvocationV1::authoritative_provider_with_product(
        |_, _| {
            Err(AgentdError::Invalid(
                "request owner unavailable".to_string(),
            ))
        },
        unexpected_owner,
        unexpected_owner,
        unexpected_owner,
        unexpected_owner,
        unexpected_owner,
        unexpected_owner,
        unexpected_owner,
    );
    assert!(matches!(
        provider.build(&published),
        Err(AgentdError::Invalid(reason)) if reason == "request owner unavailable"
    ));
}

fn unexpected_owner<T>(_: &AgentdIdentity, _: &RunStartRecordV1) -> Result<T, AgentdError> {
    panic!("an unavailable request owner must stop assembly");
}
