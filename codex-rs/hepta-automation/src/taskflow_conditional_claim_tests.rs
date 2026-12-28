//! Conditional recovery claims share the existing transaction and clock checks.

use super::*;
use pretty_assertions::assert_eq;

async fn unclaimed_store() -> (
    tempfile::TempDir,
    AutomationStore,
    TaskFlowFence,
    TaskFlowRun,
) {
    let directory = tempfile::tempdir().expect("temporary owner root");
    let root = directory.path().canonicalize().expect("canonical root");
    let agent = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").expect("agent");
    let store = AutomationStore::open_root(root, agent.clone())
        .await
        .expect("store");
    let fence = TaskFlowFence::new(
        agent,
        "conditional-owner",
        /*owner_epoch*/ 1,
        /*generation*/ 1,
        "conditional-fence-1",
    )
    .expect("fence");
    let definition = TaskFlowDefinition::new(
        "conditional-claim",
        /*version*/ 1,
        "work",
        vec![
            TaskFlowNodeSpec::new("work", TaskFlowNodeKind::Activity),
            TaskFlowNodeSpec::new("success", TaskFlowNodeKind::TerminalSuccess),
            TaskFlowNodeSpec::new("failure", TaskFlowNodeKind::TerminalFailure),
        ],
        vec![
            TaskFlowEdgeSpec::new("work", "success"),
            TaskFlowEdgeSpec::new("work", "failure"),
        ],
        Vec::new(),
        Sha256Digest::for_bytes(b"conditional-claim-policy"),
    )
    .expect("definition");
    store
        .register_taskflow_definition(&definition, &fence, /*registered_at_ms*/ 10)
        .await
        .expect("register");
    let run = store
        .create_taskflow_run(
            "conditional-run",
            &definition.workflow_id,
            definition.version,
            definition.definition_digest(),
            "conditional-thread",
            /*created_at_ms*/ 10,
        )
        .await
        .expect("create");
    (directory, store, fence, run)
}

#[tokio::test]
async fn conditional_claim_rejects_a_snapshot_changed_by_a_real_claim_without_appending() {
    let (_directory, store, fence, before) = unclaimed_store().await;
    let claimed = store
        .claim_taskflow_run(
            &before.run_id,
            &fence,
            /*now_ms*/ 20,
            /*lease_duration_ms*/ 100,
        )
        .await
        .expect("concurrent ordinary claim");
    let count: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM taskflow_events WHERE owner_agent_id = ? AND run_id = ?",
    )
    .bind(store.taskflow_owner_agent_id().as_str())
    .bind(&before.run_id)
    .fetch_one(store.taskflow_pool())
    .await
    .expect("event count");
    assert_eq!(
        store
            .claim_taskflow_run_if_unchanged(
                &before, &fence, /*now_ms*/ 21, /*lease_duration_ms*/ 100,
            )
            .await,
        Err(TaskFlowError::StaleFence),
    );
    assert_eq!(
        store
            .taskflow_run(&before.run_id)
            .await
            .expect("verified run"),
        Some(claimed)
    );
    assert_eq!(
        sqlx::query_scalar::<_, i64>(
            "SELECT COUNT(*) FROM taskflow_events WHERE owner_agent_id = ? AND run_id = ?",
        )
        .bind(store.taskflow_owner_agent_id().as_str())
        .bind(&before.run_id)
        .fetch_one(store.taskflow_pool())
        .await
        .expect("event count after refusal"),
        count,
    );
    store.close().await;
}

#[tokio::test]
async fn conditional_claim_preserves_expired_takeover_and_exact_live_replay() {
    let (_directory, store, first, before) = unclaimed_store().await;
    let previous = store
        .claim_taskflow_run(
            &before.run_id,
            &first,
            /*now_ms*/ 20,
            /*lease_duration_ms*/ 10,
        )
        .await
        .expect("original lease");
    let next = TaskFlowFence::new(
        first.owner_agent_id.clone(),
        "conditional-owner",
        /*owner_epoch*/ 2,
        /*generation*/ 2,
        "conditional-fence-2",
    )
    .expect("next fence");
    let claimed = store
        .claim_taskflow_run_if_unchanged(
            &previous, &next, /*now_ms*/ 30, /*lease_duration_ms*/ 100,
        )
        .await
        .expect("exact expired snapshot");
    assert_eq!(claimed.revision, previous.revision + 1);
    assert_eq!(claimed.generation, Some(2));
    assert_eq!(claimed.lease_expires_at_ms, Some(130));
    let count: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM taskflow_events WHERE owner_agent_id = ? AND run_id = ?",
    )
    .bind(store.taskflow_owner_agent_id().as_str())
    .bind(&before.run_id)
    .fetch_one(store.taskflow_pool())
    .await
    .expect("event count");
    assert_eq!(
        store
            .claim_taskflow_run_if_unchanged(
                &previous, &next, /*now_ms*/ 31, /*lease_duration_ms*/ 100,
            )
            .await,
        Err(TaskFlowError::StaleFence),
    );
    assert_eq!(
        store
            .claim_taskflow_run_if_unchanged(
                &claimed, &next, /*now_ms*/ 31, /*lease_duration_ms*/ 100,
            )
            .await
            .expect("exact live replay"),
        claimed,
    );
    assert_eq!(
        sqlx::query_scalar::<_, i64>(
            "SELECT COUNT(*) FROM taskflow_events WHERE owner_agent_id = ? AND run_id = ?",
        )
        .bind(store.taskflow_owner_agent_id().as_str())
        .bind(&before.run_id)
        .fetch_one(store.taskflow_pool())
        .await
        .expect("unchanged event count"),
        count,
    );
    store.close().await;
}
