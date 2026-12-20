//! Regression coverage for the opt-in replay seam and its durable base writer.
//! The crate-private recovery methods stay private. These unit fixtures exercise
//! writer/replay parity; they do not certify an external provider absence proof.

#![allow(
    clippy::expect_used,
    reason = "TaskFlow writer/replay qualification fixtures should fail loudly"
)]

use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;

use crate::AutomationStore;
use crate::TaskFlowCommand;
use crate::TaskFlowDefinition;
use crate::TaskFlowEdgeSpec;
use crate::TaskFlowError;
use crate::TaskFlowFence;
use crate::TaskFlowNodeKind;
use crate::TaskFlowNodeSpec;
use crate::TaskFlowRunState;
use crate::TaskFlowStructuralPreview;
use crate::TaskFlowTransition;

#[tokio::test]
async fn indeterminate_absence_writer_transitions_replay_after_cold_open() {
    for cancel in [false, true] {
        let temp = tempfile::tempdir().expect("temp root");
        let root = temp.path().canonicalize().expect("canonical temp root");
        let fleet_root = HeptaFleetRoot::parse(root.join("fleet")).expect("fleet root");
        let registry = FleetRegistry::initialize(fleet_root.clone()).expect("fleet registry");
        let workspace = root.join("workspace");
        std::fs::create_dir(&workspace).expect("workspace");
        let workspace = workspace.canonicalize().expect("canonical workspace");
        let agent_id = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")
            .expect("agent id");
        let manifest = AgentManifest::new(
            agent_id.clone(),
            WorkspaceBinding::new(workspace, &fleet_root).expect("workspace binding"),
            ResourceBudget::local_default(),
        )
        .expect("manifest");
        let layout = registry.register(manifest).expect("register owner").layout;
        let store = AutomationStore::open(&layout).await.expect("store");
        let definition = TaskFlowDefinition::new(
            "absence-replay",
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
            Sha256Digest::for_bytes(b"absence-replay-policy"),
        )
        .expect("definition");
        let owner = TaskFlowFence::new(
            agent_id,
            "absence-replay-owner",
            /*owner_epoch*/ 2,
            /*generation*/ 1_000_001,
            "absence-replay-fence",
        )
        .expect("owner fence");
        store
            .register_taskflow_definition(&definition, &owner, /*registered_at_ms*/ 10)
            .await
            .expect("register definition");
        let run_id = "absence-replay-run";
        store
            .create_taskflow_run(
                run_id,
                &definition.workflow_id,
                definition.version,
                definition.definition_digest(),
                "thread-absence-replay",
                /*created_at_ms*/ 10,
            )
            .await
            .expect("create run");
        let claimed = store
            .claim_taskflow_run(
                run_id,
                &owner,
                /*now_ms*/ 20,
                /*lease_duration_ms*/ 1_000,
            )
            .await
            .expect("claim run");
        let started = store
            .apply_taskflow_command(
                &TaskFlowCommand::new(
                    run_id,
                    "absence-replay-start",
                    owner.clone(),
                    claimed.revision,
                    TaskFlowTransition::Start,
                    /*now_ms*/ 21,
                )
                .expect("start command"),
            )
            .await
            .expect("start run");
        let unknown = store
            .apply_taskflow_command(
                &TaskFlowCommand::new(
                    run_id,
                    "absence-replay-unknown",
                    owner.clone(),
                    started.revision,
                    TaskFlowTransition::Indeterminate {
                        reason: "provider result awaits owner reconciliation".to_string(),
                    },
                    /*now_ms*/ 22,
                )
                .expect("uncertainty command"),
            )
            .await
            .expect("record the indeterminate run");
        let before_absence = store
            .taskflow_run(run_id)
            .await
            .expect("read indeterminate projection")
            .expect("indeterminate projection");
        assert_eq!(before_absence.state, TaskFlowRunState::Indeterminate);
        let proof_digest = Sha256Digest::for_bytes(b"owner absence fixture");
        let transition = if cancel {
            TaskFlowTransition::CancelProvenAbsent { proof_digest }
        } else {
            TaskFlowTransition::RequeueProvenAbsent { proof_digest }
        };
        let command = TaskFlowCommand::new(
            run_id,
            "absence-replay-owner-proof",
            owner,
            unknown.revision,
            transition,
            /*now_ms*/ 2_000,
        )
        .expect("trusted recovery command");
        assert!(matches!(
            store.apply_taskflow_command(&command).await,
            Err(TaskFlowError::Invalid(_))
        ));
        assert_eq!(
            store
                .taskflow_run(run_id)
                .await
                .expect("public entry remains restricted"),
            Some(before_absence)
        );
        // The base writer owns the durable transition contract. This internal
        // fixture uses its existing trusted seam without exporting that seam.
        let applied = if cancel {
            store.apply_taskflow_cancel_proven_absent(&command).await
        } else {
            store.apply_taskflow_requeue_proven_absent(&command).await
        }
        .expect("base writer accepts exact-owner absence after lease expiry");
        let expected_state = if cancel {
            TaskFlowRunState::Cancelled
        } else {
            TaskFlowRunState::Queued
        };
        assert_eq!(applied.state, expected_state);
        let saved = store
            .taskflow_run(run_id)
            .await
            .expect("read the durable absence projection")
            .expect("absence projection");
        assert_eq!(saved.state, expected_state);
        assert_eq!(saved.generation, None);
        assert_eq!(saved.lease_expires_at_ms, None);
        store.close().await;

        let cold = AutomationStore::open(&layout)
            .await
            .expect("cold open after trusted absence");
        assert_eq!(
            cold.taskflow_run(run_id)
                .await
                .expect("read cold absence projection"),
            Some(saved.clone())
        );
        let replay = cold
            .replay_taskflow_structural(run_id)
            .await
            .expect("qualification replay agrees with the base writer");
        assert_eq!(replay.event_count, 5);
        assert_eq!(replay.frontier.terminal, cancel);
        assert_eq!(replay.frontier.blocked, cancel);
        assert_eq!(
            TaskFlowStructuralPreview {
                run_id: replay.run_id.clone(),
                revision: replay.revision,
                state: replay.state,
                current_node: replay.current_node.clone(),
                frontier: replay.frontier.clone(),
            },
            definition
                .structural_preview(&saved)
                .expect("frontier from the durable base projection")
        );
        assert_eq!(
            cold.taskflow_run(run_id)
                .await
                .expect("replay has no durable write side effect"),
            Some(saved)
        );
        cold.close().await;
    }
}
