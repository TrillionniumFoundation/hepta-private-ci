use super::*;
use codex_hepta_learning_ledger::RunStartObjectiveDispositionV1;

#[test]
fn durable_deadline_rejects_expiry_without_rounding_up_or_overflow() {
    let mut record = crate::objective_runtime::test_run_start_record(
        "run.deadline",
        /*sequence*/ 1,
        RunStartObjectiveDispositionV1::Compiled,
    );
    for (now_ms, deadline_micros, expected) in [
        (10, 0, None),
        (10, 9_999, None),
        (10, 10_000, None),
        (10, 10_999, None),
        (10, 11_000, Some(11)),
        (10, 11_999, Some(11)),
        (u64::MAX, u64::MAX, None),
        (0, u64::MAX, Some(u64::MAX / 1_000)),
    ] {
        record.admission.deadline_unix_micros = deadline_micros;
        assert_eq!(
            require_live_objective_deadline(&record, now_ms).ok(),
            expected,
            "now={now_ms}, deadline={deadline_micros}"
        );
    }
}

#[test]
fn preparation_uses_the_earlier_budget_or_durable_deadline() {
    for (deadline_ms, expected) in [(101, 101), (105, 105), (110, 110), (111, 110)] {
        assert_eq!(
            PreparationDeadline::DurableObjective { deadline_ms }
                .cap(/*started_ms*/ 100, /*budget_micros*/ 10_000)
                .unwrap(),
            expected
        );
    }
    for deadline_ms in [0, 99, 100] {
        assert!(matches!(
            PreparationDeadline::DurableObjective { deadline_ms }
                .cap(/*started_ms*/ 100, /*budget_micros*/ 10_000),
            Err(AgentdIntelligenceProductError::TimedOut)
        ));
    }
    assert_eq!(
        PreparationDeadline::BudgetOnly
            .cap(/*started_ms*/ 100, /*budget_micros*/ 1_001)
            .unwrap(),
        102
    );
    assert!(matches!(
        PreparationDeadline::BudgetOnly.cap(u64::MAX, /*budget_micros*/ 1),
        Err(AgentdIntelligenceProductError::Clock)
    ));
    assert_eq!(
        PreparationDeadline::BudgetOnly
            .cap(/*started_ms*/ 0, u64::MAX)
            .unwrap(),
        u64::MAX.div_ceil(1_000)
    );
}
