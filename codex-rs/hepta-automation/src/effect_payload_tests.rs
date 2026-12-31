use codex_hepta_contracts::ProviderEffectKey;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_paths::HeptaAgentLayout;
use codex_hepta_paths::HeptaFleetRoot;

use super::*;
use crate::TaskFlowCommand;
use crate::TaskFlowDefinition;
use crate::TaskFlowEdgeSpec;
use crate::TaskFlowNodeKind;
use crate::TaskFlowNodeSpec;
use crate::TaskFlowTransition;
use crate::effect_dispatch_ledger::EffectDispatchStart;

const AGENT_ID: &str = "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12";
const WIRE: &[u8] = b"public-packet\0exact-original-bytes";

async fn fixture() -> (
    tempfile::TempDir,
    HeptaAgentLayout,
    AutomationStore,
    TaskFlowFence,
) {
    let temp = tempfile::tempdir().unwrap();
    let root = temp.path().canonicalize().unwrap();
    let fleet = HeptaFleetRoot::parse(root.join("fleet")).unwrap();
    let registry = FleetRegistry::initialize(fleet.clone()).unwrap();
    let workspace = root.join("workspace");
    std::fs::create_dir(&workspace).unwrap();
    let owner = AgentId::parse(AGENT_ID).unwrap();
    let manifest = AgentManifest::new(
        owner.clone(),
        WorkspaceBinding::new(workspace.canonicalize().unwrap(), &fleet).unwrap(),
        ResourceBudget::local_default(),
    )
    .unwrap();
    let layout = registry.register(manifest).unwrap().layout;
    let store = AutomationStore::open(&layout).await.unwrap();
    let fence = TaskFlowFence::new(owner, "packet-owner", 1, 1, "packet-fence").unwrap();
    let definition = TaskFlowDefinition::new(
        "packet-recovery",
        1,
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
        Sha256Digest::for_bytes(b"packet-policy"),
    )
    .unwrap();
    store
        .register_taskflow_definition(&definition, &fence, 10)
        .await
        .unwrap();
    store
        .create_taskflow_run(
            "packet-run",
            &definition.workflow_id,
            definition.version,
            definition.definition_digest(),
            "packet-thread",
            10,
        )
        .await
        .unwrap();
    let run = store
        .claim_taskflow_run("packet-run", &fence, 20, 10_000)
        .await
        .unwrap();
    store
        .apply_taskflow_command(
            &TaskFlowCommand::new(
                "packet-run",
                "start-packet-run",
                fence.clone(),
                run.revision,
                TaskFlowTransition::Start,
                21,
            )
            .unwrap(),
        )
        .await
        .unwrap();
    let intent = Sha256Digest::for_bytes(b"packet-intent");
    let payload = Sha256Digest::for_bytes(WIRE);
    store
        .prepare_taskflow_step(
            "packet-run",
            "work",
            1,
            &fence,
            &intent,
            &payload,
            "prepare-packet",
            22,
        )
        .await
        .unwrap();
    store
        .claim_taskflow_step(
            "packet-run",
            "work",
            1,
            &fence,
            &intent,
            &payload,
            "claim-packet",
            23,
        )
        .await
        .unwrap();
    (temp, layout, store, fence)
}

async fn begin(
    store: &AutomationStore,
    retained: Option<&[u8]>,
) -> Result<EffectDispatchStart, TaskFlowError> {
    store
        .begin_effect_dispatch_attempt(
            "packet-run",
            "work",
            1,
            &Sha256Digest::for_bytes(b"packet-intent"),
            &Sha256Digest::for_bytes(WIRE),
            Some(
                &ProviderEffectKey::for_operation("provider:packet", "packet-run", "work").unwrap(),
            ),
            &Sha256Digest::for_bytes(b"packet-binding"),
            "provider:packet",
            7,
            "packet-grant",
            &Sha256Digest::for_bytes(b"packet-nonce"),
            "record-packet",
            24,
            retained,
        )
        .await
}

async fn pending(store: &AutomationStore) -> AuthorizedEffectPending {
    store
        .authorized_taskflow_effect_attempt("packet-run", "work", 1)
        .await
        .unwrap()
        .unwrap()
}

#[tokio::test]
async fn original_packet_and_attempt_commit_together_and_survive_cold_reopen() {
    let (_temp, layout, store, fence) = fixture().await;
    assert!(matches!(
        begin(&store, Some(WIRE)).await.unwrap(),
        EffectDispatchStart::Inserted(_)
    ));
    let original = pending(&store).await;
    assert_eq!(
        store
            .authorized_taskflow_effect_packet(&original, &fence)
            .await
            .unwrap(),
        Some(WIRE.to_vec())
    );
    store.close().await;
    let store = AutomationStore::open(&layout).await.unwrap();
    assert_eq!(pending(&store).await, original);
    assert_eq!(
        store
            .authorized_taskflow_effect_packet(&original, &fence)
            .await
            .unwrap(),
        Some(WIRE.to_vec())
    );
    assert!(matches!(
        begin(&store, Some(WIRE)).await.unwrap(),
        EffectDispatchStart::Existing(_)
    ));
    let count: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM taskflow_effect_packet_payload_v1")
        .fetch_one(store.taskflow_pool())
        .await
        .unwrap();
    assert_eq!(count, 1);
    assert!(
        sqlx::query("UPDATE taskflow_effect_packet_payload_v1 SET payload = ?")
            .bind(WIRE)
            .execute(store.taskflow_pool())
            .await
            .is_err()
    );
    assert!(
        sqlx::query("DELETE FROM taskflow_effect_packet_payload_v1")
            .execute(store.taskflow_pool())
            .await
            .is_err()
    );
    store.close().await;
}

#[tokio::test]
async fn legacy_digest_only_attempt_is_never_backfilled_by_replay() {
    let (_temp, _layout, store, fence) = fixture().await;
    begin(&store, None).await.unwrap();
    let pending = pending(&store).await;
    assert!(
        store
            .authorized_taskflow_effect_packet(&pending, &fence)
            .await
            .unwrap()
            .is_none()
    );
    assert!(matches!(
        begin(&store, Some(WIRE)).await.unwrap(),
        EffectDispatchStart::Existing(_)
    ));
    assert!(
        store
            .authorized_taskflow_effect_packet(&pending, &fence)
            .await
            .unwrap()
            .is_none()
    );
    store.close().await;
}

#[tokio::test]
async fn wrong_or_oversized_packet_rolls_back_original_attempt() {
    let (_temp, _layout, store, _fence) = fixture().await;
    for bytes in [
        b"changed-packet".to_vec(),
        vec![0; MAX_AUTHORIZED_EFFECT_PUBLIC_PACKET_BYTES + 1],
        Vec::new(),
    ] {
        assert!(begin(&store, Some(&bytes)).await.is_err());
        assert!(
            store
                .authorized_taskflow_effect_attempt("packet-run", "work", 1)
                .await
                .unwrap()
                .is_none()
        );
        let count: i64 =
            sqlx::query_scalar("SELECT COUNT(*) FROM taskflow_effect_packet_payload_v1")
                .fetch_one(store.taskflow_pool())
                .await
                .unwrap();
        assert_eq!(count, 0);
    }
    assert!(matches!(
        begin(&store, Some(WIRE)).await.unwrap(),
        EffectDispatchStart::Inserted(_)
    ));
    store.close().await;
}

#[tokio::test]
async fn reader_rebinds_every_pending_identity_and_rehashes_durable_bytes() {
    let (_temp, _layout, store, fence) = fixture().await;
    begin(&store, Some(WIRE)).await.unwrap();
    let original = pending(&store).await;
    let mut changes = Vec::new();
    let mut changed = original.clone();
    changed.binding_digest = Sha256Digest::for_bytes(b"wrong");
    changes.push(changed);
    let mut changed = original.clone();
    changed.destination_id.push('x');
    changes.push(changed);
    let mut changed = original.clone();
    changed.grant_id.push('x');
    changes.push(changed);
    let mut changed = original.clone();
    changed.authority_epoch += 1;
    changes.push(changed);
    let mut changed = original.clone();
    changed.started_at_ms += 1;
    changes.push(changed);
    let mut changed = original.clone();
    changed.provider_effect_key = None;
    changes.push(changed);
    let mut changed = original.clone();
    changed.intent_digest = Sha256Digest::for_bytes(b"wrong");
    changes.push(changed);
    let mut changed = original.clone();
    changed.payload_digest = Sha256Digest::for_bytes(b"wrong");
    changes.push(changed);
    for changed in changes {
        assert!(
            store
                .authorized_taskflow_effect_packet(&changed, &fence)
                .await
                .is_err()
        );
    }
    let stale = TaskFlowFence::new(
        AgentId::parse(AGENT_ID).unwrap(),
        "packet-owner",
        1,
        2,
        "stale-fence",
    )
    .unwrap();
    assert!(
        store
            .authorized_taskflow_effect_packet(&original, &stale)
            .await
            .is_err()
    );
    // Simulate offline file corruption, which SQL immutability alone cannot rule out.
    sqlx::query("DROP TRIGGER taskflow_effect_packet_payload_v1_no_update")
        .execute(store.taskflow_pool())
        .await
        .unwrap();
    sqlx::query("UPDATE taskflow_effect_packet_payload_v1 SET payload = ?")
        .bind(b"changed-packet".as_slice())
        .execute(store.taskflow_pool())
        .await
        .unwrap();
    assert!(matches!(
        store
            .authorized_taskflow_effect_packet(&original, &fence)
            .await,
        Err(TaskFlowError::Corrupt(_))
    ));
    store.close().await;
}

#[tokio::test]
async fn exhausted_owner_capacity_does_not_leave_a_dispatch_barrier() {
    let (_temp, _layout, store, _fence) = fixture().await;
    let digest = Sha256Digest::for_bytes(b"p");
    sqlx::query(
        "WITH RECURSIVE n(x) AS (SELECT 2 UNION ALL SELECT x + 1 FROM n WHERE x < 4097)
        INSERT INTO taskflow_effect_dispatch_attempts
        (owner_agent_id, run_id, step_id, attempt, intent_digest, payload_digest,
         binding_digest, destination_id, authority_epoch, grant_id, grant_nonce_digest,
         record_command_id, started_at_ms)
        SELECT ?, 'packet-run', 'work', x, ?, ?, ?, 'provider:packet', 7,
               'seed-' || x, printf('%064x', x), 'record-seed-' || x, 24 FROM n",
    )
    .bind(AGENT_ID)
    .bind(digest.as_str())
    .bind(digest.as_str())
    .bind(digest.as_str())
    .execute(store.taskflow_pool())
    .await
    .unwrap();
    sqlx::query(
        "INSERT INTO taskflow_effect_packet_payload_v1
        (owner_agent_id, run_id, step_id, attempt, payload_digest, payload)
        SELECT owner_agent_id, run_id, step_id, attempt, payload_digest, ?
        FROM taskflow_effect_dispatch_attempts",
    )
    .bind(b"p".as_slice())
    .execute(store.taskflow_pool())
    .await
    .unwrap();
    assert!(matches!(
        begin(&store, Some(WIRE)).await,
        Err(TaskFlowError::Conflict(_))
    ));
    assert!(
        store
            .authorized_taskflow_effect_attempt("packet-run", "work", 1)
            .await
            .unwrap()
            .is_none()
    );
    let count: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM taskflow_effect_packet_payload_v1")
        .fetch_one(store.taskflow_pool())
        .await
        .unwrap();
    assert_eq!(count, MAX_RETAINED_PACKETS);
    store.close().await;
}
