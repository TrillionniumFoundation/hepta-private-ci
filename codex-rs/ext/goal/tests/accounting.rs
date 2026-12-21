#![allow(dead_code)]

#[path = "../src/accounting.rs"]
mod accounting;

use accounting::GoalAccountingState;
use codex_protocol::config_types::ModeKind;
use codex_protocol::protocol::TokenUsage;
use pretty_assertions::assert_eq;

#[test]
fn goal_accounting_uses_turn_start_baseline_for_exact_deltas() {
    let state = GoalAccountingState::default();
    state.start_turn(
        "turn-1",
        ModeKind::Default,
        &token_usage(
            /*input_tokens*/ 100, /*cached_input_tokens*/ 10, /*output_tokens*/ 30,
            /*reasoning_output_tokens*/ 5, /*total_tokens*/ 135,
        ),
    );

    let recorded = state
        .record_token_usage(
            "turn-1",
            &token_usage(
                /*input_tokens*/ 120, /*cached_input_tokens*/ 14,
                /*output_tokens*/ 42, /*reasoning_output_tokens*/ 8,
                /*total_tokens*/ 162,
            ),
        )
        .expect("token delta should be recorded");

    assert_eq!(28, recorded.turn_delta);
    assert_eq!(28, recorded.thread_unflushed_delta);
}

#[test]
fn goal_accounting_ignores_plan_mode_turns() {
    let state = GoalAccountingState::default();
    state.start_turn("turn-1", ModeKind::Plan, &TokenUsage::default());

    let recorded = state.record_token_usage(
        "turn-1",
        &token_usage(
            /*input_tokens*/ 20, /*cached_input_tokens*/ 5, /*output_tokens*/ 8,
            /*reasoning_output_tokens*/ 2, /*total_tokens*/ 30,
        ),
    );

    assert_eq!(None, recorded);
}

fn token_usage(
    input_tokens: i64,
    cached_input_tokens: i64,
    output_tokens: i64,
    reasoning_output_tokens: i64,
    total_tokens: i64,
) -> TokenUsage {
    TokenUsage {
        input_tokens,
        cached_input_tokens,
        cache_write_input_tokens: 0,
        output_tokens,
        reasoning_output_tokens,
        total_tokens,
        codex_rollout_budget_units: None,
    }
}

#[test]
fn previous_goal_receipts_preserve_replacement_token_baseline() {
    for status in [
        codex_state::ThreadGoalStatus::Active,
        codex_state::ThreadGoalStatus::Complete,
    ] {
        let state = GoalAccountingState::default();
        state.start_turn("turn-1", ModeKind::Default, &TokenUsage::default());
        state.mark_turn_goal_active("turn-1", "previous");
        assert_eq!(
            state
                .record_token_usage("turn-1", &token_usage(10, 0, 0, 0, 10))
                .map(|delta| delta.turn_delta),
            Some(10)
        );
        let previous = state
            .progress_snapshot("turn-1")
            .expect("previous usage exists");

        assert_eq!(
            state.mark_current_turn_goal_active("replacement"),
            Some("turn-1".to_string())
        );
        let current = token_usage(30, 0, 0, 0, 30);
        assert_eq!(
            state
                .record_token_usage("turn-1", &current)
                .map(|delta| delta.turn_delta),
            Some(20)
        );
        state.mark_progress_accounted_for_status(
            "turn-1",
            &previous,
            status,
            accounting::BudgetLimitedGoalDisposition::ClearActive,
        );

        let pending = state
            .progress_snapshot("turn-1")
            .expect("replacement usage remains");
        assert_eq!(
            (
                pending.expected_goal_id,
                pending.current_token_usage,
                pending.token_delta
            ),
            ("replacement".to_string(), current, 20)
        );
        assert!(state.turn_is_current_active_goal("turn-1"));
    }
}

#[test]
fn previous_goal_cleanup_preserves_replacement_budget_report() {
    let state = GoalAccountingState::default();
    state.mark_idle_goal_active("replacement");
    assert!(state.mark_budget_limit_reported_if_new("replacement"));
    let previous = accounting::IdleGoalProgressSnapshot {
        expected_goal_id: "previous".to_string(),
        time_delta_seconds: 1,
    };

    state.mark_idle_progress_accounted_for_status(
        &previous,
        codex_state::ThreadGoalStatus::Complete,
        accounting::BudgetLimitedGoalDisposition::ClearActive,
    );
    assert!(!state.mark_budget_limit_reported_if_new("replacement"));
    state.clear_active_goal_if_matches("previous");
    assert!(!state.mark_budget_limit_reported_if_new("replacement"));

    state.clear_active_goal_if_matches("replacement");
    assert!(state.mark_budget_limit_reported_if_new("replacement"));
}
