//! Bounded evidence retained by the existing fenced TaskFlow writer.

use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use pretty_assertions::assert_eq;

use crate::AutomationStore;
use crate::TASKFLOW_WAIT_EVIDENCE_MAX_BYTES;
use crate::TaskFlowCommand;
use crate::TaskFlowCommandStatus;
use crate::TaskFlowDefinition;
use crate::TaskFlowEdgeSpec;
use crate::TaskFlowError;
use crate::TaskFlowFence;
use crate::TaskFlowNodeKind;
use crate::TaskFlowNodeSpec;
use crate::TaskFlowRun;
use crate::TaskFlowRunState;
use crate::TaskFlowTransition;

const RUN_ID: &str = "wait-evidence-run";

async fn running_store() -> (
    tempfile::TempDir,
    AutomationStore,
    TaskFlowFence,
    TaskFlowRun,
) {
    let directory = tempfile::tempdir().expect("temporary owner root");
    let root = directory
        .path()
        .canonicalize()
        .expect("canonical owner root");
    let agent = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").expect("agent");
    let store = AutomationStore::open_root(root, agent.clone())
        .await
        .expect("owned store");
    let fence = TaskFlowFence::new(
        agent,
        "wait-evidence-owner",
        /*owner_epoch*/ 1,
        /*generation*/ 1,
        "wait-evidence-fence",
    )
    .expect("normal owner fence");
    let definition = TaskFlowDefinition::new(
        "wait-evidence",
        /*version*/ 1,
        "work",
        vec![
            TaskFlowNodeSpec::new("work", TaskFlowNodeKind::Activity),
            TaskFlowNodeSpec::new("resume", TaskFlowNodeKind::Activity),
            TaskFlowNodeSpec::new("success", TaskFlowNodeKind::TerminalSuccess),
            TaskFlowNodeSpec::new("failure", TaskFlowNodeKind::TerminalFailure),
        ],
        vec![
            TaskFlowEdgeSpec::new("work", "resume"),
            TaskFlowEdgeSpec::new("work", "success"),
            TaskFlowEdgeSpec::new("work", "failure"),
            TaskFlowEdgeSpec::new("resume", "success"),
            TaskFlowEdgeSpec::new("resume", "failure"),
        ],
        Vec::new(),
        Sha256Digest::for_bytes(b"wait-evidence-policy"),
    )
    .expect("workflow");
    store
        .register_taskflow_definition(&definition, &fence, /*registered_at_ms*/ 10)
        .await
        .expect("register");
    store
        .create_taskflow_run(
            RUN_ID,
            &definition.workflow_id,
            definition.version,
            definition.definition_digest(),
            "wait-evidence-thread",
            /*created_at_ms*/ 10,
        )
        .await
        .expect("create");
    let claimed = store
        .claim_taskflow_run(
            RUN_ID, &fence, /*now_ms*/ 20, /*lease_duration_ms*/ 10_000,
        )
        .await
        .expect("claim");
    let start = TaskFlowCommand::new(
        RUN_ID,
        "wait-evidence-start",
        fence.clone(),
        claimed.revision,
        TaskFlowTransition::Start,
        /*now_ms*/ 21,
    )
    .expect("start command");
    store.apply_taskflow_command(&start).await.expect("start");
    let run = store
        .taskflow_run(RUN_ID)
        .await
        .expect("verified run")
        .expect("run exists");
    (directory, store, fence, run)
}

fn wait_command(run: &TaskFlowRun, fence: &TaskFlowFence, evidence: Vec<u8>) -> TaskFlowCommand {
    TaskFlowCommand::new(
        RUN_ID,
        "wait-evidence-command",
        fence.clone(),
        run.revision,
        TaskFlowTransition::WaitWithEvidence {
            token: "bounded-wait-token".to_string(),
            resume_node: Some("resume".to_string()),
            evidence,
        },
        /*now_ms*/ 22,
    )
    .expect("bounded wait command")
}

#[test]
fn old_wait_encoding_and_bounded_evidence_decoder_remain_distinct() {
    let original = TaskFlowTransition::Wait {
        token: "token".to_string(),
        resume_node: None,
    };
    let original_json = r#"{"kind":"wait","token":"token","resume_node":null}"#;
    assert_eq!(
        serde_json::to_string(&original).expect("legacy encoding"),
        original_json
    );
    assert_eq!(
        serde_json::from_str::<TaskFlowTransition>(original_json).expect("legacy decoding"),
        original
    );
    for evidence in [Vec::new(), vec![255; TASKFLOW_WAIT_EVIDENCE_MAX_BYTES]] {
        let transition = TaskFlowTransition::WaitWithEvidence {
            token: "token".to_string(),
            resume_node: None,
            evidence,
        };
        let json = serde_json::to_string(&transition).expect("bounded encoding");
        assert_eq!(
            serde_json::from_str::<TaskFlowTransition>(&json).expect("bounded decoding"),
            transition
        );
        assert_ne!(json, original_json);
    }
    let oversized = TaskFlowTransition::WaitWithEvidence {
        token: "token".to_string(),
        resume_node: None,
        evidence: vec![255; TASKFLOW_WAIT_EVIDENCE_MAX_BYTES + 1],
    };
    assert!(
        serde_json::from_str::<TaskFlowTransition>(
            &serde_json::to_string(&oversized).expect("oversized fixture encoding")
        )
        .is_err()
    );
    assert!(
        serde_json::from_str::<TaskFlowTransition>(
            r#"{"kind":"wait_with_evidence","token":"token","resume_node":null}"#
        )
        .is_err()
    );
}

#[tokio::test]
async fn wait_evidence_is_exact_idempotent_and_cold_readable() {
    let (directory, store, fence, run) = running_store().await;
    let evidence = (0..TASKFLOW_WAIT_EVIDENCE_MAX_BYTES)
        .map(|index| (index % 251) as u8)
        .collect::<Vec<_>>();
    let command = wait_command(&run, &fence, evidence.clone());
    let applied = store
        .apply_taskflow_command(&command)
        .await
        .expect("bounded wait");
    assert_eq!(applied.status, TaskFlowCommandStatus::Applied);
    assert_eq!(applied.state, TaskFlowRunState::Waiting);
    let projection = store
        .taskflow_run(RUN_ID)
        .await
        .expect("verified waiting run")
        .expect("run exists");
    assert_eq!(projection.current_node, "resume");
    assert_eq!(projection.wait_token.as_deref(), Some("bounded-wait-token"));
    let page = store
        .taskflow_event_page(RUN_ID, /*cursor*/ None)
        .await
        .expect("verified evidence page");
    assert!(page.run.matches_verified_snapshot(&projection));
    assert_eq!(page.next_cursor, None);
    let event = page.events.last().expect("wait event");
    assert_eq!(event.transition, "waiting_with_evidence");
    assert_eq!(
        event.command_digest,
        command.digest().expect("complete command digest")
    );
    assert_eq!(
        serde_json::from_str::<TaskFlowTransition>(&event.payload_json)
            .expect("retained transition"),
        command.transition
    );
    assert_eq!(event.revision, projection.revision);
    assert_eq!(event.state_digest, projection.state_digest);
    let replayed = store
        .apply_taskflow_command(&command)
        .await
        .expect("identical command");
    assert_eq!(replayed.status, TaskFlowCommandStatus::AlreadyApplied);
    assert_eq!(replayed.revision, applied.revision);
    assert_eq!(replayed.event_seq, applied.event_seq);

    let mut different = command.clone();
    if let TaskFlowTransition::WaitWithEvidence { evidence, .. } = &mut different.transition {
        evidence[0] ^= 1;
    }
    assert_ne!(
        command.digest().expect("original digest"),
        different.digest().expect("changed evidence digest")
    );
    assert!(matches!(
        store.apply_taskflow_command(&different).await,
        Err(TaskFlowError::Conflict(_))
    ));
    assert_eq!(
        store
            .taskflow_event_page(RUN_ID, /*cursor*/ None)
            .await
            .expect("unchanged history"),
        page
    );
    for public_view in [
        serde_json::to_string(&page).expect("metadata encoding"),
        format!("{page:?}"),
    ] {
        assert!(!public_view.contains("payload_json"));
        assert!(!public_view.contains("bounded-wait-token"));
        assert!(!public_view.contains("wait-evidence-fence"));
        assert!(!public_view.contains(r#""evidence":"#));
    }
    store.close().await;
    let cold = AutomationStore::open_root(
        directory.path().canonicalize().expect("same owner root"),
        fence.owner_agent_id.clone(),
    )
    .await
    .expect("cold open");
    assert_eq!(
        cold.taskflow_run(RUN_ID).await.expect("cold run"),
        Some(projection)
    );
    assert_eq!(
        cold.taskflow_event_page(RUN_ID, /*cursor*/ None)
            .await
            .expect("cold exact history"),
        page
    );
    cold.close().await;
    directory.close().expect("remove owned temporary root");
}

#[tokio::test]
async fn oversized_wait_evidence_rejects_constructor_and_direct_command_without_writes() {
    let (directory, store, fence, run) = running_store().await;
    let page = store
        .taskflow_event_page(RUN_ID, /*cursor*/ None)
        .await
        .expect("before history");
    let oversized = TaskFlowTransition::WaitWithEvidence {
        token: "bounded-wait-token".to_string(),
        resume_node: None,
        evidence: vec![0; TASKFLOW_WAIT_EVIDENCE_MAX_BYTES + 1],
    };
    assert!(matches!(
        TaskFlowCommand::new(
            RUN_ID,
            "oversized-constructor",
            fence.clone(),
            run.revision,
            oversized.clone(),
            /*now_ms*/ 22,
        ),
        Err(TaskFlowError::Invalid(_))
    ));
    let direct = TaskFlowCommand {
        run_id: RUN_ID.to_string(),
        command_id: "oversized-direct".to_string(),
        fence,
        expected_revision: run.revision,
        transition: oversized,
        now_ms: 22,
    };
    assert!(matches!(
        store.apply_taskflow_command(&direct).await,
        Err(TaskFlowError::Invalid(_))
    ));
    assert_eq!(
        store.taskflow_run(RUN_ID).await.expect("unchanged run"),
        Some(run)
    );
    assert_eq!(
        store
            .taskflow_event_page(RUN_ID, /*cursor*/ None)
            .await
            .expect("unchanged history"),
        page
    );
    store.close().await;
    directory.close().expect("remove owned temporary root");
}

#[tokio::test]
async fn wait_evidence_keeps_fence_revision_token_and_edge_guards() {
    let (directory, store, fence, run) = running_store().await;
    let page = store
        .taskflow_event_page(RUN_ID, /*cursor*/ None)
        .await
        .expect("before history");
    let valid = wait_command(&run, &fence, vec![1, 2, 3]);
    let mut stale_fence = valid.clone();
    stale_fence.fence.generation += 1;
    let mut stale_revision = valid.clone();
    stale_revision.expected_revision -= 1;
    let mut long_token = valid.clone();
    long_token.transition = TaskFlowTransition::WaitWithEvidence {
        token: "x".repeat(/*n*/ 257),
        resume_node: None,
        evidence: Vec::new(),
    };
    let mut wrong_edge = valid.clone();
    wrong_edge.transition = TaskFlowTransition::WaitWithEvidence {
        token: "bounded-wait-token".to_string(),
        resume_node: Some("not-an-outgoing-node".to_string()),
        evidence: Vec::new(),
    };
    for invalid in [stale_fence, stale_revision, long_token, wrong_edge] {
        assert!(store.apply_taskflow_command(&invalid).await.is_err());
        assert_eq!(
            store.taskflow_run(RUN_ID).await.expect("no run mutation"),
            Some(run.clone())
        );
        assert_eq!(
            store
                .taskflow_event_page(RUN_ID, /*cursor*/ None)
                .await
                .expect("no history mutation"),
            page
        );
    }

    let mut boundary_token = valid.clone();
    boundary_token.transition = TaskFlowTransition::WaitWithEvidence {
        token: "x".repeat(/*n*/ 256),
        resume_node: None,
        evidence: Vec::new(),
    };
    let waiting = store
        .apply_taskflow_command(&boundary_token)
        .await
        .expect("original token boundary");
    let wrong_resume = TaskFlowCommand::new(
        RUN_ID,
        "wrong-evidence-resume",
        fence.clone(),
        waiting.revision,
        TaskFlowTransition::Resume {
            token: "x".repeat(/*n*/ 257),
        },
        /*now_ms*/ 23,
    )
    .expect("resume command");
    assert!(store.apply_taskflow_command(&wrong_resume).await.is_err());
    let resume = TaskFlowCommand::new(
        RUN_ID,
        "correct-evidence-resume",
        fence.clone(),
        waiting.revision,
        TaskFlowTransition::Resume {
            token: "x".repeat(/*n*/ 256),
        },
        /*now_ms*/ 23,
    )
    .expect("correct resume command");
    let resumed = store.apply_taskflow_command(&resume).await.expect("resume");
    assert_eq!(resumed.state, TaskFlowRunState::Running);
    let legacy = TaskFlowCommand::new(
        RUN_ID,
        "legacy-after-evidence",
        fence,
        resumed.revision,
        TaskFlowTransition::Wait {
            token: "legacy-token".to_string(),
            resume_node: None,
        },
        /*now_ms*/ 24,
    )
    .expect("legacy wait");
    assert_eq!(
        store
            .apply_taskflow_command(&legacy)
            .await
            .expect("legacy writer")
            .state,
        TaskFlowRunState::Waiting
    );
    store.close().await;
    directory.close().expect("remove owned temporary root");
}

#[tokio::test]
async fn changed_wait_evidence_fails_verified_history_and_cold_open() {
    let (directory, store, fence, run) = running_store().await;
    let command = wait_command(&run, &fence, vec![0, 1, 2, 3]);
    store.apply_taskflow_command(&command).await.expect("wait");
    let changed = TaskFlowTransition::WaitWithEvidence {
        token: "bounded-wait-token".to_string(),
        resume_node: Some("resume".to_string()),
        evidence: vec![0, 1, 2, 4],
    };
    let denied = sqlx::query(
        "UPDATE taskflow_events SET payload_json = ? \
         WHERE owner_agent_id = ? AND run_id = ? AND command_id = ?",
    )
    .bind(serde_json::to_string(&changed).expect("changed evidence fixture"))
    .bind(fence.owner_agent_id.as_str())
    .bind(RUN_ID)
    .bind(&command.command_id)
    .execute(store.taskflow_pool())
    .await
    .expect_err("normal writes cannot alter immutable event evidence");
    assert_eq!(
        denied
            .as_database_error()
            .expect("event immutability trigger rejected the write")
            .message(),
        "TaskFlow events are immutable"
    );

    // Model damage only inside this owned fixture, after proving the normal
    // writer rejects it. Restore the exact trigger in the same transaction so
    // live and cold readers encounter corrupt data with the write guard intact.
    let mut corruption = store
        .taskflow_pool()
        .begin()
        .await
        .expect("owned fixture corruption transaction");
    let update_trigger: String = sqlx::query_scalar(
        "SELECT sql FROM sqlite_master \
         WHERE type = 'trigger' AND name = 'taskflow_events_no_update'",
    )
    .fetch_one(&mut *corruption)
    .await
    .expect("original immutable event trigger");
    sqlx::query("DROP TRIGGER taskflow_events_no_update")
        .execute(&mut *corruption)
        .await
        .expect("fixture-only damage injection");
    let updated = sqlx::query(
        "UPDATE taskflow_events SET payload_json = ? \
         WHERE owner_agent_id = ? AND run_id = ? AND command_id = ?",
    )
    .bind(serde_json::to_string(&changed).expect("changed evidence fixture"))
    .bind(fence.owner_agent_id.as_str())
    .bind(RUN_ID)
    .bind(&command.command_id)
    .execute(&mut *corruption)
    .await
    .expect("test-only corruption");
    // This is the original trigger from this test's private database schema;
    // no user-supplied SQL or values are interpolated into its definition.
    sqlx::query(sqlx::AssertSqlSafe(update_trigger))
        .execute(&mut *corruption)
        .await
        .expect("restore original event immutability trigger");
    corruption.commit().await.expect("commit fixture damage");
    assert_eq!(updated.rows_affected(), 1);
    assert!(matches!(
        store.taskflow_event_page(RUN_ID, /*cursor*/ None).await,
        Err(TaskFlowError::Corrupt(_))
    ));
    assert!(matches!(
        store.taskflow_run(RUN_ID).await,
        Err(TaskFlowError::Corrupt(_))
    ));
    store.close().await;
    assert!(
        AutomationStore::open_root(
            directory.path().canonicalize().expect("same owner root"),
            fence.owner_agent_id,
        )
        .await
        .is_err()
    );
    directory.close().expect("remove owned temporary root");
}

#[cfg(feature = "taskflow-structural-qualification")]
#[tokio::test]
async fn wait_evidence_and_original_wait_replay_with_exact_projection() {
    let (directory, store, fence, run) = running_store().await;
    let command = wait_command(&run, &fence, vec![255; TASKFLOW_WAIT_EVIDENCE_MAX_BYTES]);
    let waiting = store.apply_taskflow_command(&command).await.expect("wait");
    let first = store
        .replay_taskflow_structural(RUN_ID)
        .await
        .expect("evidence replay");
    assert_eq!(first.state, TaskFlowRunState::Waiting);
    assert_eq!(first.current_node, "resume");
    assert_eq!(first.revision, waiting.revision);
    assert!(first.frontier.blocked);
    let resume = TaskFlowCommand::new(
        RUN_ID,
        "replay-resume",
        fence.clone(),
        waiting.revision,
        TaskFlowTransition::Resume {
            token: "bounded-wait-token".to_string(),
        },
        /*now_ms*/ 23,
    )
    .expect("resume command");
    let resumed = store.apply_taskflow_command(&resume).await.expect("resume");
    let legacy = TaskFlowCommand::new(
        RUN_ID,
        "replay-legacy-wait",
        fence,
        resumed.revision,
        TaskFlowTransition::Wait {
            token: "legacy-replay-token".to_string(),
            resume_node: None,
        },
        /*now_ms*/ 24,
    )
    .expect("legacy wait");
    let legacy_wait = store
        .apply_taskflow_command(&legacy)
        .await
        .expect("legacy wait");
    let replay = store
        .replay_taskflow_structural(RUN_ID)
        .await
        .expect("mixed history replay");
    let projection = store
        .taskflow_run(RUN_ID)
        .await
        .expect("verified projection")
        .expect("run exists");
    assert_eq!(replay.event_count, 6);
    assert_eq!(replay.revision, legacy_wait.revision);
    assert_eq!(replay.state, projection.state);
    assert_eq!(replay.current_node, projection.current_node);
    assert_eq!(
        store
            .taskflow_run(RUN_ID)
            .await
            .expect("replay did not write"),
        Some(projection)
    );
    store.close().await;
    directory.close().expect("remove owned temporary root");
}
