//! Retained bytes are moved only from original source attempts, never invented.
use super::*;
use crate::{
    AuthorizedEffectIntent, AuthorizedEffectPending, TaskFlowCommand, TaskFlowDefinition,
    TaskFlowEdgeSpec, TaskFlowFence, TaskFlowNodeKind, TaskFlowNodeSpec, TaskFlowTransition,
};

const AGENT_ID: &str = "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12";
type TestResult = Result<(), Box<dyn std::error::Error>>;

// Same original common-V1 fixture operations as effect_dispatch_ledger tests.
// The fixture store below has a genuinely applied source SQL history.
async fn prepare_original_step(
    store: &AutomationStore,
    intent: &Sha256Digest,
    payload: &Sha256Digest,
) -> TaskFlowFence {
    let fence = TaskFlowFence::new(
        AgentId::parse(AGENT_ID).expect("agent id"),
        "effect-owner",
        /*owner_epoch*/ 1,
        /*generation*/ 1,
        "effect-fence-1",
    )
    .expect("fence");
    let definition = TaskFlowDefinition::new(
        "effect-recovery",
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
        Sha256Digest::for_bytes(b"effect-policy"),
    )
    .expect("definition");
    store
        .register_taskflow_definition(&definition, &fence, /*registered_at_ms*/ 10)
        .await
        .expect("register definition");
    store
        .create_taskflow_run(
            "effect-run",
            &definition.workflow_id,
            definition.version,
            definition.definition_digest(),
            "effect-thread",
            /*created_at_ms*/ 10,
        )
        .await
        .expect("create run");
    let run = store
        .claim_taskflow_run(
            "effect-run",
            &fence,
            /*now_ms*/ 20,
            /*lease_duration_ms*/ 10_000,
        )
        .await
        .expect("claim run");
    store
        .apply_taskflow_command(
            &TaskFlowCommand::new(
                "effect-run",
                "start-effect-run",
                fence.clone(),
                run.revision,
                TaskFlowTransition::Start,
                /*now_ms*/ 20,
            )
            .expect("start command"),
        )
        .await
        .expect("start run");
    store
        .prepare_taskflow_step(
            "effect-run",
            "work",
            /*attempt*/ 1,
            &fence,
            intent,
            payload,
            "prepare-effect",
            /*now_ms*/ 20,
        )
        .await
        .expect("prepare step");
    store
        .claim_taskflow_step(
            "effect-run",
            "work",
            /*attempt*/ 1,
            &fence,
            intent,
            payload,
            "claim-effect",
            /*now_ms*/ 20,
        )
        .await
        .expect("claim step");
    fence
}

#[tokio::test]
async fn original_pending_effect_retains_exact_packet_and_missing_packet_stays_absent() -> TestResult
{
    for retained in [false, true] {
        let (old_directory, pool) = historical_recovery_pool(HistoricalProfile::Circuit).await;
        let owner = AgentId::parse(AGENT_ID)?;
        let source = AutomationStore {
            pool: pool.clone(),
            owner_agent_id: owner.clone(),
            path: old_directory.path().join("historical.sqlite3"),
            timer_epoch: sqlx::query_scalar::<_, i64>(
                "SELECT writer_epoch FROM automation_timer_lifecycle WHERE singleton = 1",
            )
            .fetch_one(&pool)
            .await?,
        };
        let packet = b"the exact original provider request\0with binary bytes";
        let intent = AuthorizedEffectIntent {
            run_id: "effect-run".into(),
            step_id: "work".into(),
            attempt: 1,
            operation_id: "operation.send".into(),
            subject_id: "agent.1".into(),
            destination_id: "provider:test".into(),
            payload_digest: Sha256Digest::for_bytes(packet),
            final_use_scope_digest: Sha256Digest::for_bytes(b"source scope"),
            policy_generation: 7,
            expected_predecessor_digest: None,
            dependencies: Vec::new(),
            compensation_for: None,
        };
        prepare_original_step(&source, &intent.digest()?, &intent.payload_digest).await;
        let key = ProviderEffectKey::for_operation("provider:test", "effect-run", "work")
            .map_err(|error| std::io::Error::other(format!("{error:?}")))?;
        if retained {
            complete_original_history(&pool).await?;
            // Exact source insertion layout, including its mandatory inline
            // recovery material. This is a historical fixture, not a new grant.
            sqlx::query(
                "INSERT INTO taskflow_effect_dispatch_attempts (
                    owner_agent_id, run_id, step_id, attempt, intent_digest,
                    payload_digest, provider_effect_key, wire_payload, binding_digest,
                    destination_id, authority_epoch, grant_id, grant_nonce_digest,
                    record_command_id, started_at_ms
                 ) VALUES (?, ?, ?, 1, ?, ?, ?, ?, ?, ?, 7, 'legacy-grant', ?, 'legacy-record', 21)",
            )
            .bind(AGENT_ID).bind(&intent.run_id).bind(&intent.step_id)
            .bind(intent.digest()?.as_str()).bind(intent.payload_digest.as_str())
            .bind(key.as_str()).bind(packet.as_slice())
            .bind(Sha256Digest::for_bytes(b"source binding").as_str())
            .bind(&intent.destination_id).bind(Sha256Digest::for_bytes(b"source nonce").as_str())
            .execute(&pool).await?;
        } else {
            // A real pre-recovery attempt predates both added columns. Applying
            // the original source migration leaves both values NULL.
            sqlx::query(
                "INSERT INTO taskflow_effect_dispatch_attempts (
                    owner_agent_id, run_id, step_id, attempt, intent_digest,
                    payload_digest, binding_digest, destination_id, authority_epoch,
                    grant_id, grant_nonce_digest, record_command_id, started_at_ms
                 ) VALUES (?, ?, ?, 1, ?, ?, ?, ?, 7, 'legacy-grant', ?, 'legacy-record', 21)",
            )
            .bind(AGENT_ID)
            .bind(&intent.run_id)
            .bind(&intent.step_id)
            .bind(intent.digest()?.as_str())
            .bind(intent.payload_digest.as_str())
            .bind(Sha256Digest::for_bytes(b"source binding").as_str())
            .bind(&intent.destination_id)
            .bind(Sha256Digest::for_bytes(b"source nonce").as_str())
            .execute(&pool)
            .await?;
            complete_original_history(&pool).await?;
        }
        let original_records = migration_records(&pool).await;
        let (directory, copied) = super::current_tests::owner_copy(&pool).await?;
        source.close().await;
        let current =
            AutomationStore::open_root(directory.path().canonicalize()?, owner.clone()).await?;
        for record in original_records {
            assert!(migration_records(&current.pool).await.contains(&record));
        }
        let pending = current.pending_authorized_taskflow_effects(8).await?;
        assert_eq!(pending.len(), 1);
        assert_eq!(pending[0].intent_digest, intent.digest()?);
        assert_eq!(pending[0].provider_effect_key, retained.then_some(key));
        assert_eq!(
            current
                .authorized_taskflow_effect_wire_payload(&pending[0])
                .await?,
            retained.then(|| packet.to_vec())
        );
        let changed = AuthorizedEffectPending {
            grant_id: "other-grant".into(),
            ..pending[0].clone()
        };
        assert!(
            current
                .authorized_taskflow_effect_wire_payload(&changed)
                .await
                .is_err()
        );
        assert_eq!(
            sqlx::query_scalar::<_, i64>("SELECT count(*) FROM taskflow_effect_dispatch_payloads",)
                .fetch_one(&current.pool)
                .await?,
            i64::from(retained)
        );
        current.close().await;
        let reopened = AutomationStore::open_root(directory.path().canonicalize()?, owner).await?;
        assert_eq!(
            reopened.pending_authorized_taskflow_effects(8).await?,
            pending
        );
        assert_eq!(
            reopened
                .authorized_taskflow_effect_wire_payload(&pending[0])
                .await?,
            retained.then(|| packet.to_vec())
        );
        reopened.close().await;
        copied.close().await;
    }
    Ok(())
}
