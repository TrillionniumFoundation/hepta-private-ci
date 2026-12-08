use crate::AgentRunCoordinator;
use crate::AgentRunError;
use crate::RuntimeComposition;
use codex_hepta_learning_ledger::RunStartObjectiveDispositionV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

fn owner() -> AgentRunCoordinator {
    AgentRunCoordinator::compose_runtime(RuntimeComposition {
        agent_id: "agent.record".to_string(),
        supervisor_generation: 2,
        agentd_generation: 2,
        configuration_digest: Digest32::of_bytes(b"config").to_string(),
        ports_digest: Digest32::of_bytes(b"ports").to_string(),
        max_active_runs: 1,
    })
    .expect("run owner")
}

#[test]
fn durable_run_start_authentication_drift_conflicts() {
    let mut owner = owner();
    let record = crate::objective_runtime::test_run_start_record(
        "run.record",
        /*sequence*/ 1,
        RunStartObjectiveDispositionV1::Compiled,
    );
    let first = owner
        .start_revalidated_run_start(/*now_ms*/ 1_000, &record)
        .expect("revalidated durable admission");
    let mut changed = record;
    changed.authentication.message_id = StableId::new("message.changed").expect("id");
    assert_eq!(
        owner.start_revalidated_run_start(/*now_ms*/ 1_001, &changed),
        Err(AgentRunError::Conflict),
    );
    assert_eq!(owner.run("run.record"), Some(first));
    assert_eq!(owner.active_run_count(), 1);
}

#[test]
fn durable_run_start_admission_drift_conflicts() {
    let mut owner = owner();
    let record = crate::objective_runtime::test_run_start_record(
        "run.record",
        /*sequence*/ 1,
        RunStartObjectiveDispositionV1::Compiled,
    );
    let first = owner
        .start_revalidated_run_start(/*now_ms*/ 1_000, &record)
        .expect("revalidated durable admission");
    let mut changed = record;
    changed.admission.profile_revision += 1;
    assert_eq!(
        owner.start_revalidated_run_start(/*now_ms*/ 1_001, &changed),
        Err(AgentRunError::Conflict),
    );
    assert_eq!(owner.run("run.record"), Some(first));
    assert_eq!(owner.active_run_count(), 1);
}
