use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_paths::HeptaFleetRoot;

use super::*;
use crate::TaskFlowDefinition;
use crate::TaskFlowEdgeSpec;
use crate::TaskFlowFence;
use crate::TaskFlowNodeKind;
use crate::TaskFlowNodeSpec;

const AGENT_ID: &str = "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12";

fn fixture() -> (tempfile::TempDir, codex_hepta_paths::HeptaAgentLayout) {
    let temp = tempfile::tempdir().expect("temp root");
    let root = temp.path().canonicalize().expect("canonical temp root");
    let fleet_root = HeptaFleetRoot::parse(root.join("fleet")).expect("fleet root");
    let registry = FleetRegistry::initialize(fleet_root.clone()).expect("fleet registry");
    let workspace = root.join("workspace");
    std::fs::create_dir(&workspace).expect("workspace");
    let workspace = workspace.canonicalize().expect("canonical workspace");
    let manifest = AgentManifest::new(
        AgentId::parse(AGENT_ID).expect("agent id"),
        WorkspaceBinding::new(workspace, &fleet_root).expect("workspace binding"),
        ResourceBudget::local_default(),
    )
    .expect("manifest");
    let layout = registry.register(manifest).expect("register agent").layout;
    (temp, layout)
}

async fn prepared_store() -> (
    tempfile::TempDir,
    codex_hepta_paths::HeptaAgentLayout,
    AutomationStore,
    TaskFlowFence,
) {
    let (temp, layout) = fixture();
    let store = AutomationStore::open(&layout).await.expect("open store");
    let fence = TaskFlowFence::new(
        AgentId::parse(AGENT_ID).expect("agent id"),
        "effect-owner",
        1,
        1,
        "effect-fence-1",
    )
    .expect("fence");
    let definition = TaskFlowDefinition::new(
        "effect-recovery",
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
        Sha256Digest::for_bytes(b"effect-policy"),
    )
    .expect("definition");
    store
        .register_taskflow_definition(&definition, &fence, 10)
        .await
        .expect("register definition");
    store
        .create_taskflow_run(
            "effect-run",
            &definition.workflow_id,
            definition.version,
            definition.definition_digest(),
            "effect-thread",
            10,
        )
        .await
        .expect("create run");
    let claimed = store
        .claim_taskflow_run("effect-run", &fence, 20, 10_000)
        .await
        .expect("claim run");
    store
        .apply_taskflow_command(
            &crate::TaskFlowCommand::new(
                "effect-run",
                "effect-start",
                fence.clone(),
                claimed.revision,
                crate::TaskFlowTransition::Start,
                21,
            )
            .expect("start command"),
        )
        .await
        .expect("start run");
    (temp, layout, store, fence)
}

#[tokio::test]
async fn indeterminate_provider_evidence_reconciles_after_reopen_without_redispatch() {
    let (_temp, layout, store, fence) = prepared_store().await;
    let intent = Sha256Digest::for_bytes(b"effect-intent");
    let wire_payload = b"effect-payload";
    let payload = Sha256Digest::for_bytes(wire_payload);
    let provider_effect_key =
        ProviderEffectKey::for_operation("provider:test", "effect-run", "work")
            .expect("provider effect key");
    let binding = Sha256Digest::for_bytes(b"effect-binding");
    let nonce = Sha256Digest::for_bytes(b"effect-nonce");
    store
        .prepare_taskflow_step(
            "effect-run",
            "work",
            1,
            &fence,
            &intent,
            &payload,
            "prepare-effect",
            22,
        )
        .await
        .expect("prepare effect step");
    store
        .claim_taskflow_step(
            "effect-run",
            "work",
            1,
            &fence,
            &intent,
            &payload,
            "claim-effect",
            23,
        )
        .await
        .expect("claim effect step");
    let started = store
        .begin_original_effect_dispatch_attempt(
            "effect-run",
            "work",
            1,
            &fence,
            &intent,
            &payload,
            &provider_effect_key,
            wire_payload,
            &binding,
            "provider:test",
            7,
            "grant-1",
            &nonce,
            "record-effect",
            24,
        )
        .await
        .expect("begin attempt");
    assert!(matches!(started, EffectDispatchStart::Inserted(_)));

    let unknown = Sha256Digest::for_bytes(b"provider-unknown");
    let first = store
        .record_effect_dispatch_observation_with_provider_receipt(
            "effect-run",
            "work",
            1,
            &fence,
            EffectDispatchObservationKind::Indeterminate,
            &unknown,
            25,
            /*provider_ack*/ None,
        )
        .await
        .expect("record indeterminate");
    assert_eq!(
        first.observation.as_ref().map(|value| value.kind),
        Some(EffectDispatchObservationKind::Indeterminate)
    );
    assert_eq!(
        store
            .pending_effect_dispatch_attempts(10)
            .await
            .expect("pending")
            .len(),
        1
    );

    store.close().await;
    let reopened = AutomationStore::open(&layout).await.expect("reopen store");
    let pending = reopened
        .pending_effect_dispatch_attempts(10)
        .await
        .expect("pending after reopen");
    assert_eq!(pending.len(), 1);
    assert_eq!(pending[0].grant_id, "grant-1");
    assert_eq!(
        pending[0].provider_effect_key.as_ref(),
        Some(&provider_effect_key)
    );
    assert_eq!(
        pending[0].wire_payload.as_deref(),
        Some(wire_payload.as_slice())
    );

    let terminal = Sha256Digest::for_bytes(b"provider-terminal");
    let settled = reopened
        .record_effect_dispatch_observation_with_provider_receipt(
            "effect-run",
            "work",
            1,
            &fence,
            EffectDispatchObservationKind::Succeeded,
            &terminal,
            30,
            /*provider_ack*/ None,
        )
        .await
        .expect("terminal reconciliation");
    assert_eq!(
        settled.observation.as_ref().map(|value| value.kind),
        Some(EffectDispatchObservationKind::Succeeded)
    );
    assert_eq!(
        settled
            .observation
            .as_ref()
            .map(|value| value.evidence_digest.clone()),
        Some(terminal.clone())
    );
    // Current recovery keeps terminal facts pending until the real owner has
    // written both the step projection and the run advancement.
    assert_eq!(
        reopened
            .pending_effect_dispatch_attempts(10)
            .await
            .expect("unprojected terminal")
            .len(),
        1
    );
    reopened
        .settle_authorized_taskflow_effect_observation("effect-run", "work", 1, &fence)
        .await
        .expect("settle with the original owner")
        .expect("terminal owner projection");
    assert!(
        reopened
            .pending_effect_dispatch_attempts(10)
            .await
            .expect("no pending after terminal")
            .is_empty()
    );

    let replay = reopened
        .record_effect_dispatch_observation_with_provider_receipt(
            "effect-run",
            "work",
            1,
            &fence,
            EffectDispatchObservationKind::Succeeded,
            &terminal,
            31,
            /*provider_ack*/ None,
        )
        .await
        .expect("terminal replay");
    assert_eq!(replay.observation, settled.observation);
    assert!(matches!(
        reopened
            .record_effect_dispatch_observation_with_provider_receipt(
                "effect-run",
                "work",
                1,
                &fence,
                EffectDispatchObservationKind::Failed,
                &Sha256Digest::for_bytes(b"different-terminal"),
                32,
                /*provider_ack*/ None,
            )
            .await,
        Err(TaskFlowError::Conflict(_))
    ));
    reopened.close().await;
}

#[tokio::test]
async fn effect_dispatch_barrier_absence_cut_requires_settlement_and_new_fence() {
    let (_temp, layout, store, fence) = prepared_store().await;
    let intent = Sha256Digest::for_bytes(b"effect-intent");
    let wire = b"effect-payload";
    let payload = Sha256Digest::for_bytes(wire);
    let key = ProviderEffectKey::for_operation("provider:test", "effect-run", "work").expect("key");
    let binding = Sha256Digest::for_bytes(b"effect-binding");
    let nonce = Sha256Digest::for_bytes(b"effect-nonce");
    for attempt in [1, 2] {
        store
            .prepare_taskflow_step(
                "effect-run",
                "work",
                attempt,
                &fence,
                &intent,
                &payload,
                &format!("prepare-{attempt}"),
                22,
            )
            .await
            .expect("prepare both attempts");
        store
            .claim_taskflow_step(
                "effect-run",
                "work",
                attempt,
                &fence,
                &intent,
                &payload,
                &format!("claim-{attempt}"),
                23,
            )
            .await
            .expect("preclaim both attempts");
    }
    store
        .begin_original_effect_dispatch_attempt(
            "effect-run",
            "work",
            1,
            &fence,
            &intent,
            &payload,
            &key,
            wire,
            &binding,
            "provider:test",
            7,
            "grant-1",
            &nonce,
            "record-first",
            24,
        )
        .await
        .expect("original dispatch barrier");
    store
        .record_effect_dispatch_observation_with_provider_receipt(
            "effect-run",
            "work",
            1,
            &fence,
            EffectDispatchObservationKind::ProvenAbsent,
            &Sha256Digest::for_bytes(b"actual-before-contact-proof"),
            25,
            /*provider_ack*/ None,
        )
        .await
        .expect("actual owner commits absence before projection settlement");
    assert!(
        store
            .begin_original_effect_dispatch_attempt(
                "effect-run",
                "work",
                2,
                &fence,
                &intent,
                &payload,
                &key,
                wire,
                &binding,
                "provider:test",
                7,
                "grant-2",
                &Sha256Digest::for_bytes(b"effect-nonce-2"),
                "record-second",
                26,
            )
            .await
            .is_err()
    );
    assert_eq!(
        store
            .effect_dispatch_attempt("effect-run", "work", 2)
            .await
            .expect("no partial second barrier"),
        None
    );
    store.close().await;
    AutomationStore::open(&layout)
        .await
        .expect("absence cut remains recoverable");
}
