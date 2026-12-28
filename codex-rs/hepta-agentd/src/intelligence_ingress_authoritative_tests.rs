use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_learning_ledger::RunStartObjectiveDispositionV1;
use codex_hepta_paths::HeptaFleetRoot;

use super::*;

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
    let record = crate::objective_runtime::test_run_start_record(
        "run.owner.unavailable",
        /*sequence*/ 1,
        RunStartObjectiveDispositionV1::Compiled,
    );
    let provider = AgentdIntelligenceInvocationV1::authoritative_provider(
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
        provider.build(&identity, &record),
        Err(AgentdError::Invalid(reason)) if reason == "request owner unavailable"
    ));
    assert!(matches!(
        provider.build_product_qualified(&identity, &record),
        Err(AgentdError::Invalid(reason))
            if reason == "agentd.intelligence.product_qualification_required"
    ));
    assert!(matches!(
        provider.build_physical_product_qualified(&identity, &record),
        Err(AgentdError::Invalid(reason))
            if reason == "agentd.intelligence.physical_prompt_required"
    ));
}

fn unexpected_owner<T>(_: &AgentdIdentity, _: &RunStartRecordV1) -> Result<T, AgentdError> {
    panic!("an unavailable request owner must stop assembly");
}
