//! One permit and one elapsed budget across provider and preparation phases.

use super::*;

#[tokio::test(flavor = "current_thread")]
async fn published_invocation_budget_counts_provider_time_and_retains_one_permit() {
    let root = tempfile::tempdir().expect("private authority root");
    let runner = crate::intelligence_authority_test_support::fixture_runner(
        root.path().join("authority.json"),
        authority_verifier(),
    )
    .expect("original bounded runner");
    let mut record = crate::objective_runtime::test_run_start_record(
        "run.provider.budget",
        1,
        codex_hepta_learning_ledger::RunStartObjectiveDispositionV1::Compiled,
    );
    let deadline_ms = wall_clock_ms().expect("clock") + 10_000;
    record.authentication.expires_at_ms = deadline_ms;
    record.admission.deadline_unix_micros = deadline_ms * 1_000;
    let budget =
        AgentdInvocationBudgetV1::reserve(&runner, &record).expect("one original worker slot");
    let deadline = budget.deadline;
    assert_eq!(
        runner.worker_slots.available_permits(),
        MAX_CANONICAL_OWNER_WORKERS - 1
    );
    let retained_capacity = std::sync::Arc::clone(&budget.permit);
    let budget = runner
        .run_reserved_owner_work_until(deadline.into_std(), retained_capacity, move || Ok(budget))
        .await
        .expect("provider phase retains its permit");
    assert_eq!(
        runner.worker_slots.available_permits(),
        MAX_CANONICAL_OWNER_WORKERS - 1
    );
    tokio::time::sleep(Duration::from_millis(20)).await;
    let result = budget.constrain(/*total_micros*/ 1_000);
    assert!(matches!(
        result,
        Err(AgentdIntelligenceProductError::TimedOut)
    ));
    assert_eq!(
        runner.worker_slots.available_permits(),
        MAX_CANONICAL_OWNER_WORKERS
    );
}

#[test]
fn expired_published_objective_never_reserves_a_provider_worker() {
    let root = tempfile::tempdir().expect("private authority root");
    let runner = crate::intelligence_authority_test_support::fixture_runner(
        root.path().join("authority.json"),
        authority_verifier(),
    )
    .expect("original bounded runner");
    let mut record = crate::objective_runtime::test_run_start_record(
        "run.provider.expired",
        1,
        codex_hepta_learning_ledger::RunStartObjectiveDispositionV1::Compiled,
    );
    record.authentication.expires_at_ms = wall_clock_ms().expect("clock") - 1;
    record.admission.deadline_unix_micros = u64::MAX;
    let result = AgentdInvocationBudgetV1::reserve(&runner, &record);
    assert!(matches!(
        result,
        Err(AgentdIntelligenceProductError::TimedOut)
    ));
    assert_eq!(
        runner.worker_slots.available_permits(),
        MAX_CANONICAL_OWNER_WORKERS
    );
}
