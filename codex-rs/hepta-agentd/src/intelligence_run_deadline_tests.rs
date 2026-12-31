use super::*;
use codex_hepta_learning_ledger::RunStartObjectiveDispositionV1;

fn durable_identity() -> RunPreparationIdentityV1 {
    let record = crate::objective_runtime::test_run_start_record(
        "run.deadline",
        /*sequence*/ 1,
        RunStartObjectiveDispositionV1::Compiled,
    );
    RunPreparationIdentityV1::Durable(
        crate::run_start_projection::project_run_start(&record).expect("durable projection"),
    )
}

#[test]
fn durable_timeout_is_capped_by_both_original_deadline_and_owner_budget() {
    let identity = durable_identity();
    let original = Duration::from_secs(70);
    let initial = identity
        .timeout_at(original, /*now_ms*/ 90_000)
        .expect("live");
    assert_eq!(initial, Duration::from_secs(10));
    let after_setup = identity
        .timeout_at(initial, /*now_ms*/ 99_999)
        .expect("live");
    assert_eq!(after_setup, Duration::from_millis(1));
    assert_eq!(
        identity
            .timeout_at(Duration::from_micros(40), /*now_ms*/ 99_999)
            .expect("live"),
        Duration::from_micros(40)
    );
}

#[test]
fn durable_deadline_is_rechecked_after_owner_completion_at_the_original_boundary() {
    let identity = durable_identity();
    assert!(identity.require_deadline_at(/*now_ms*/ 99_999).is_ok());
    for now_ms in [100_000, 100_001, u64::MAX] {
        assert!(matches!(
            identity.require_deadline_at(now_ms),
            Err(AgentdIntelligenceProductError::TimedOut)
        ));
        assert!(matches!(
            identity.timeout_at(Duration::from_secs(70), now_ms),
            Err(AgentdIntelligenceProductError::TimedOut)
        ));
    }
}
