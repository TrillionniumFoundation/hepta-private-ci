use super::*;
use codex_protocol::protocol::ThreadGoal;
use pretty_assertions::assert_eq;

#[tokio::test]
async fn zero_progress_update_returns_and_emits_the_same_goal() -> anyhow::Result<()> {
    let runtime = test_runtime().await?;
    let thread_id = test_thread_id()?;
    seed_thread_metadata(runtime.as_ref(), thread_id).await?;
    let harness = GoalExtensionHarness::new(runtime.clone(), thread_id).await?;
    let tools = harness.tools();
    tool_by_name(&tools, "create_goal")
        .handle(tool_call(
            "create_goal",
            "create-zero",
            json!({ "objective": "zero usage" }),
        ))
        .await?;
    let before = runtime
        .thread_goals()
        .get_thread_goal(thread_id)
        .await?
        .expect("created goal exists");
    harness.sink.clear();

    // No turn was started, so there is no accounting snapshot to supply an ID.
    let invocation = tool_call(
        "update_goal",
        "complete-zero",
        json!({ "status": "complete" }),
    );
    let output = tool_by_name(&tools, "update_goal")
        .handle(invocation.clone())
        .await?;
    let after = runtime
        .thread_goals()
        .get_thread_goal(thread_id)
        .await?
        .expect("completed goal exists");
    assert_eq!(
        after,
        codex_state::ThreadGoal {
            status: codex_state::ThreadGoalStatus::Complete,
            updated_at: after.updated_at,
            ..before
        }
    );
    let goal = protocol_goal(&after);
    assert_eq!(
        output.code_mode_result(&invocation.payload),
        json!({ "goal": goal, "remainingTokens": null, "completionBudgetReport": null })
    );
    assert_eq!(
        recorded_goals(&harness),
        vec![("complete-zero".to_string(), None, goal)]
    );
    Ok(())
}

#[tokio::test]
async fn terminal_tool_update_keeps_the_accounted_goal_and_budget_status() -> anyhow::Result<()> {
    let runtime = test_runtime().await?;
    let thread_id = test_thread_id()?;
    seed_thread_metadata(runtime.as_ref(), thread_id).await?;
    let harness = GoalExtensionHarness::new(runtime.clone(), thread_id).await?;
    harness.start_turn("turn-1", &TokenUsage::default()).await;
    let tools = harness.tools();
    tool_by_name(&tools, "create_goal")
        .handle(tool_call(
            "create_goal",
            "create-budget",
            json!({
                "objective": "budgeted goal", "token_budget": 20
            }),
        ))
        .await?;
    let before = runtime
        .thread_goals()
        .get_thread_goal(thread_id)
        .await?
        .expect("created goal exists");
    harness.sink.clear();
    harness
        .record_token_usage("turn-1", &token_usage(23, 0, 0, 0, 23))
        .await;

    let invocation = tool_call(
        "update_goal",
        "block-budget",
        json!({ "status": "blocked" }),
    );
    let output = tool_by_name(&tools, "update_goal")
        .handle(invocation.clone())
        .await?;
    let after = runtime
        .thread_goals()
        .get_thread_goal(thread_id)
        .await?
        .expect("budget-limited goal exists");
    assert_eq!(
        after,
        codex_state::ThreadGoal {
            status: codex_state::ThreadGoalStatus::BudgetLimited,
            tokens_used: 23,
            time_used_seconds: after.time_used_seconds,
            updated_at: after.updated_at,
            ..before
        }
    );
    let goal = protocol_goal(&after);
    assert_eq!(
        output.code_mode_result(&invocation.payload),
        json!({ "goal": goal.clone(), "remainingTokens": 0, "completionBudgetReport": null })
    );
    let events = recorded_goals(&harness);
    assert_eq!(events.len(), 2);
    let mut accounted_goal = goal.clone();
    accounted_goal.updated_at = events[0].2.updated_at;
    assert_eq!(
        events,
        vec![
            (
                "block-budget".to_string(),
                Some("turn-1".to_string()),
                accounted_goal
            ),
            ("block-budget".to_string(), Some("turn-1".to_string()), goal),
        ]
    );
    harness.stop_turn("turn-1").await;
    assert_eq!(
        runtime.thread_goals().get_thread_goal(thread_id).await?,
        Some(after)
    );
    Ok(())
}

#[tokio::test]
async fn clear_then_new_goal_keeps_old_receipts_bound_to_the_old_goal() -> anyhow::Result<()> {
    let runtime = test_runtime().await?;
    let thread_id = test_thread_id()?;
    seed_thread_metadata(runtime.as_ref(), thread_id).await?;
    let harness = GoalExtensionHarness::new(runtime.clone(), thread_id).await?;
    harness.start_turn("turn-1", &TokenUsage::default()).await;
    let tools = harness.tools();
    tool_by_name(&tools, "create_goal")
        .handle(tool_call(
            "create_goal",
            "create-old",
            json!({ "objective": "old goal" }),
        ))
        .await?;
    let old = runtime
        .thread_goals()
        .get_thread_goal(thread_id)
        .await?
        .expect("old goal exists");
    assert!(
        harness
            .goal_service
            .clear_thread_goal(runtime.as_ref(), thread_id)
            .await?
    );
    let set = harness
        .goal_service
        .set_thread_goal(
            runtime.as_ref(),
            GoalSetRequest {
                thread_id,
                objective: GoalObjectiveUpdate::Set("replacement goal"),
                status: Some(ThreadGoalStatus::Active),
                token_budget: GoalTokenBudgetUpdate::Set(Some(100)),
                max_goal_token_budget: None,
            },
        )
        .await?;
    set.apply_runtime_effects(harness.goal_service.as_ref())
        .await;
    let replacement = runtime
        .thread_goals()
        .get_thread_goal(thread_id)
        .await?
        .expect("replacement exists");
    assert_ne!(replacement.goal_id, old.goal_id);

    // An already completed old clear must not clear the replacement's accounting.
    harness
        .runtime_handle()
        .apply_external_goal_clear(old.clone())
        .await
        .map_err(anyhow::Error::msg)?;
    assert_eq!(
        runtime
            .thread_goals()
            .update_thread_goal(
                thread_id,
                codex_state::GoalUpdate {
                    objective: None,
                    status: Some(codex_state::ThreadGoalStatus::Complete),
                    token_budget: None,
                    expected_goal_id: Some(old.goal_id.clone()),
                },
            )
            .await?,
        None
    );
    let unchanged = runtime
        .thread_goals()
        .account_thread_goal_usage(
            thread_id,
            0,
            7,
            codex_state::GoalAccountingMode::ActiveOnly,
            Some(old.goal_id.as_str()),
        )
        .await?;
    let codex_state::GoalAccountingOutcome::Unchanged(unchanged) = unchanged else {
        panic!("a previous goal's usage must not be charged to its replacement");
    };
    assert_eq!(unchanged, Some(replacement.clone()));
    harness.sink.clear();

    harness
        .record_token_usage("turn-1", &token_usage(23, 0, 0, 0, 23))
        .await;
    harness
        .notify_tool_finish("turn-1", "replacement-progress", "shell")
        .await;
    let accounted = runtime
        .thread_goals()
        .get_thread_goal(thread_id)
        .await?
        .expect("replacement remains active");
    assert_eq!(
        accounted,
        codex_state::ThreadGoal {
            tokens_used: 23,
            time_used_seconds: accounted.time_used_seconds,
            updated_at: accounted.updated_at,
            ..replacement
        }
    );
    assert_eq!(
        recorded_goals(&harness),
        vec![(
            "replacement-progress".to_string(),
            Some("turn-1".to_string()),
            protocol_goal(&accounted),
        )]
    );
    Ok(())
}

fn protocol_goal(goal: &codex_state::ThreadGoal) -> ThreadGoal {
    ThreadGoal {
        thread_id: goal.thread_id,
        objective: goal.objective.clone(),
        status: protocol_status(goal.status),
        token_budget: goal.token_budget,
        tokens_used: goal.tokens_used,
        time_used_seconds: goal.time_used_seconds,
        created_at: goal.created_at.timestamp(),
        updated_at: goal.updated_at.timestamp(),
    }
}

fn recorded_goals(harness: &GoalExtensionHarness) -> Vec<(String, Option<String>, ThreadGoal)> {
    harness
        .sink
        .events()
        .iter()
        .filter_map(|event| match &event.msg {
            EventMsg::ThreadGoalUpdated(updated) => Some((
                event.id.clone(),
                updated.turn_id.clone(),
                updated.goal.clone(),
            )),
            _ => None,
        })
        .collect()
}
