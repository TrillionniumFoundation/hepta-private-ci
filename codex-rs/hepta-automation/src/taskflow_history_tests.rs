//! Normal public-API history pagination over one owned temporary database.

use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use pretty_assertions::assert_eq;

use crate::AutomationStore;
use crate::TaskFlowCommand;
use crate::TaskFlowCommandStatus;
use crate::TaskFlowDefinition;
use crate::TaskFlowEdgeSpec;
use crate::TaskFlowError;
use crate::TaskFlowEventRun;
use crate::TaskFlowFence;
use crate::TaskFlowNodeKind;
use crate::TaskFlowNodeSpec;
use crate::TaskFlowRunState;
use crate::TaskFlowTransition;

#[tokio::test]
async fn paged_history_keeps_one_verified_snapshot() {
    let directory = tempfile::tempdir().expect("temporary database root");
    let root = directory.path().canonicalize().expect("canonical root");
    let agent = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").expect("agent");
    let store = AutomationStore::open_root(root, agent.clone())
        .await
        .expect("open store");
    let fence = TaskFlowFence::new(
        agent.clone(),
        "history-owner",
        /*owner_epoch*/ 1,
        /*generation*/ 1,
        "history-fence",
    )
    .expect("normal fence");
    let definition = TaskFlowDefinition::new(
        "history-pagination",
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
        Sha256Digest::for_bytes(b"history-pagination-policy"),
    )
    .expect("normal workflow");
    store
        .register_taskflow_definition(&definition, &fence, /*registered_at_ms*/ 10)
        .await
        .expect("register workflow");
    let run_id = "history-pagination-run";
    store
        .create_taskflow_run(
            run_id,
            &definition.workflow_id,
            definition.version,
            definition.definition_digest(),
            "history-thread",
            /*created_at_ms*/ 10,
        )
        .await
        .expect("create run");
    let claimed = store
        .claim_taskflow_run(
            run_id, &fence, /*now_ms*/ 20, /*lease_duration_ms*/ 10_000,
        )
        .await
        .expect("claim run");
    let start = TaskFlowCommand::new(
        run_id,
        "history-start",
        fence.clone(),
        claimed.revision,
        TaskFlowTransition::Start,
        /*now_ms*/ 21,
    )
    .expect("start command");
    let started = store.apply_taskflow_command(&start).await.expect("start");
    assert_eq!(started.status, TaskFlowCommandStatus::Applied);
    assert_eq!(started.state, TaskFlowRunState::Running);
    let mut revision = started.revision;
    for cycle in 0..130_u64 {
        let token = format!("history-token-{cycle}");
        let now_ms = 22 + cycle * 2;
        let wait = TaskFlowCommand::new(
            run_id,
            format!("history-wait-{cycle}"),
            fence.clone(),
            revision,
            TaskFlowTransition::Wait {
                token: token.clone(),
                resume_node: None,
            },
            now_ms,
        )
        .expect("normal wait command");
        let waiting = store.apply_taskflow_command(&wait).await.expect("wait");
        assert_eq!(waiting.status, TaskFlowCommandStatus::Applied);
        assert_eq!(waiting.state, TaskFlowRunState::Waiting);
        let resume = TaskFlowCommand::new(
            run_id,
            format!("history-resume-{cycle}"),
            fence.clone(),
            waiting.revision,
            TaskFlowTransition::Resume { token },
            now_ms + 1,
        )
        .expect("normal resume command");
        let resumed = store.apply_taskflow_command(&resume).await.expect("resume");
        assert_eq!(resumed.status, TaskFlowCommandStatus::Applied);
        assert_eq!(resumed.state, TaskFlowRunState::Running);
        revision = resumed.revision;
    }

    let projection = store
        .taskflow_run(run_id)
        .await
        .expect("verified run")
        .expect("run exists");
    assert_eq!(projection.revision, revision);
    let first = store
        .taskflow_event_page(run_id, /*cursor*/ None)
        .await
        .expect("first verified page");
    assert_eq!(first.run, TaskFlowEventRun::from(&projection));
    assert!(first.run.matches_verified_snapshot(&projection));
    let mut different_lease = projection.clone();
    different_lease.lease_expires_at_ms = Some(1);
    assert!(!first.run.matches_verified_snapshot(&different_lease));
    assert_eq!(first.events.len(), 256);
    assert!(first.next_cursor.is_some());
    let second = store
        .taskflow_event_page(run_id, first.next_cursor.as_ref())
        .await
        .expect("second verified page");
    assert_eq!(second.run, TaskFlowEventRun::from(&projection));
    assert_eq!(second.events.len(), 7);
    assert_eq!(second.next_cursor, None);
    let repeated = store
        .taskflow_event_page(run_id, /*cursor*/ None)
        .await
        .expect("repeat unchanged first page");
    assert_eq!(repeated, first);

    let events = first
        .events
        .iter()
        .chain(&second.events)
        .collect::<Vec<_>>();
    assert_eq!(
        events
            .iter()
            .map(|event| event.event_seq)
            .collect::<Vec<_>>(),
        (1_u64..=263).collect::<Vec<_>>()
    );
    for event in &events {
        assert_eq!(event.owner_agent_id, agent);
        assert_eq!(event.run_id, run_id);
    }
    for pair in events.windows(2) {
        assert_eq!(pair[1].previous_event_digest, pair[0].event_digest);
    }
    let first_event = events.first().expect("creation event");
    assert_eq!(first_event.transition, "run_created");
    assert_eq!(first_event.owner_id, None);
    let last = events.last().expect("last resume event");
    assert_eq!(last.command_id, "history-resume-129");
    assert_eq!(last.transition, "resumed");
    assert_eq!(last.revision, revision);
    assert_eq!(last.state_digest, projection.state_digest);
    assert_eq!(last.owner_id.as_deref(), Some(fence.owner_id.as_str()));
    assert_eq!(last.owner_epoch, Some(fence.owner_epoch));
    assert_eq!(last.generation, Some(fence.generation));
    assert!(last.payload_json.contains("history-token-129"));
    let serialized = serde_json::to_string(&first).expect("serializable metadata");
    let debug = format!("{first:?}");
    for output in [serialized, debug] {
        assert!(!output.contains("history-fence"));
        assert!(!output.contains("history-token-"));
    }
    assert_eq!(
        store.taskflow_run(run_id).await.expect("unchanged run"),
        Some(projection)
    );
    let wait = TaskFlowCommand::new(
        run_id,
        "wait-after-first-snapshot",
        fence,
        revision,
        TaskFlowTransition::Wait {
            token: "current-wait".to_owned(),
            resume_node: None,
        },
        /*now_ms*/ 500,
    )
    .expect("new wait");
    assert_eq!(
        store
            .apply_taskflow_command(&wait)
            .await
            .expect("append wait")
            .status,
        TaskFlowCommandStatus::Applied
    );
    assert!(matches!(
        store
            .taskflow_event_page(run_id, first.next_cursor.as_ref())
            .await,
        Err(TaskFlowError::Conflict(_))
    ));
    let fresh = store
        .taskflow_event_page(run_id, /*cursor*/ None)
        .await
        .expect("fresh page");
    assert!(fresh.run.matches_wait_token(Some("current-wait")));
    assert!(!fresh.run.matches_wait_token(Some("other-wait")));
    store.close().await;
    directory.close().expect("remove owned database directory");
}
