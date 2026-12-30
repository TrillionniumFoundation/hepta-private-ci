//! The production actor remains the only journal writer during recovery.

#![cfg(test)]

use super::*;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use std::sync::Arc;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_contracts::AgentId;
use codex_hepta_infer_core::control_contracts::ControlTrustStore;
use codex_hepta_infer_core::control_contracts::OutputStorageMode;
use codex_hepta_infer_core::control_contracts::verify_execution_plan;
use codex_hepta_infer_core::recovery_contracts::RecoveryExecutionPlan;
use codex_hepta_infer_core::recovery_contracts::verify_execution_plan_for_recovery;

use super::super::super::NativeWorkerConfig;
use super::super::journal::ActorJournal;
use super::super::recovery::require_recovery_identity;
use crate::NativeJournalWriterActor;
use crate::NativeJournalWriterHandle;
use crate::control_actor_signed_fixture as signed;

struct ActorFixture {
    directory: tempfile::TempDir,
    path: std::path::PathBuf,
    actor: NativeJournalWriterActor,
    writer: NativeJournalWriterHandle,
    recovery: RecoveryExecutionPlan,
    record: NativeRunRecord,
    driver: AppServerModelDriver,
}

impl ActorFixture {
    async fn new() -> Self {
        let directory = tempfile::tempdir().unwrap();
        let path = directory
            .path()
            .canonicalize()
            .unwrap()
            .join("terminal.journal");
        let now = u64::try_from(
            SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .unwrap()
                .as_millis(),
        )
        .unwrap();
        let (keys, mut signed_bundle) =
            signed::authority_bundle("r1", now, OutputStorageMode::DigestOnly);
        let principal = "00000000-0000-4000-8000-000000000001";
        signed_bundle.bundle.principal_id = principal.to_string();
        signed_bundle.bundle.quota_lease.principal_id = principal.to_string();
        let message = signed_bundle.bundle.signing_bytes().unwrap();
        signed_bundle.signatures = [
            ("manifest-key", "manifest-authority", 1),
            ("quota-key", "quota-authority", 2),
            ("resource-key", "resource-authority", 3),
            ("data-key", "data-authority", 4),
        ]
        .into_iter()
        .map(|(key, authority, seed)| {
            signed::signature(
                key,
                authority,
                &SigningKey::from_bytes(&[seed; 32]),
                &message,
            )
        })
        .collect();
        let plan = Arc::new(
            verify_execution_plan(
                now,
                &ControlTrustStore::new(keys.clone()).unwrap(),
                &signed_bundle,
            )
            .unwrap(),
        );
        let recovery = verify_execution_plan_for_recovery(&keys, &signed_bundle).unwrap();
        let actor = NativeJournalWriterActor::spawn(path.clone(), /*capacity*/ 8).unwrap();
        let writer = actor.handle();
        let mut request = signed::request("r1");
        request.principal_id = principal.to_string();
        writer
            .reserve(request, /*maximum_in_flight*/ 1)
            .await
            .unwrap();
        writer
            .bind_execution("r1".to_string(), Arc::clone(&plan), now)
            .await
            .unwrap();
        let prepared = prepared_owner();
        writer
            .bind_owner("r1".to_string(), prepared.owner.clone())
            .await
            .unwrap();
        writer
            .bind_terminal_owner("r1".to_string(), prepared.clone())
            .await
            .unwrap();
        let mut dispatch = super::fixture::dispatch();
        dispatch.model_provider = "provider-1".to_string();
        dispatch.codex_source_admission_digest = Some("6".repeat(/*n*/ 64));
        dispatch.codex_deadline_ms = Some(now.checked_add(/*rhs*/ 30_000).unwrap());
        let effect = writer
            .prepare_authorized_dispatch("r1".to_string(), dispatch, Arc::clone(&plan), now)
            .await
            .unwrap();
        let mut entered = prepared;
        entered.effect_entered = true;
        entered.owner_revision = 3;
        writer
            .bind_terminal_owner("r1".to_string(), entered)
            .await
            .unwrap();
        let effect = effect.cross_effect_boundary();
        effect.started("turn-1".to_string()).await.unwrap();
        let record = effect
            .settle_authorized(
                plan,
                now,
                signed::terminal_output("thread-1", "turn-1", "signed secret"),
                /*protected_output*/ None,
            )
            .await
            .unwrap();
        let driver = AppServerModelDriver::new(NativeWorkerConfig {
            agentd_socket: directory.path().join("no-agentd.sock"),
            agent_id: AgentId::parse(principal).unwrap(),
            generation: 4,
            model: "model-1".to_string(),
            timeout: std::time::Duration::from_secs(5),
        })
        .unwrap();
        Self {
            directory,
            path,
            actor,
            writer,
            recovery,
            record,
            driver,
        }
    }
}

#[tokio::test]
async fn signed_actor_recovery_drains_existing_outbox_after_cold_reopen() {
    let ActorFixture {
        directory: _directory,
        path,
        actor,
        mut writer,
        recovery,
        record,
        driver,
    } = ActorFixture::new().await;
    require_recovery_identity(&driver, &record, &recovery).unwrap();
    let owner = FakeOwner::new();
    owner.fail_observe(true);
    assert!(
        drive_publication(&mut ActorJournal(&mut writer), "r1", &owner)
            .await
            .is_err()
    );
    let failed = writer.record("r1".to_string()).await.unwrap().unwrap();
    assert_eq!(failed.terminal_publication.as_ref().unwrap().attempts, 1);
    assert_eq!(failed.dispatch, record.dispatch);
    assert_eq!(failed.observation, record.observation);
    assert_eq!(failed.protected_output, record.protected_output);
    actor.shutdown().await.unwrap();
    drop(writer);
    let actor = NativeJournalWriterActor::spawn(path, /*capacity*/ 8).unwrap();
    let mut writer = actor.handle();
    assert_eq!(
        writer.record("r1".to_string()).await.unwrap(),
        Some(failed.clone())
    );
    require_recovery_identity(&driver, &failed, &recovery).unwrap();
    owner.fail_observe(false);
    let done = drive_publication(&mut ActorJournal(&mut writer), "r1", &owner)
        .await
        .unwrap();
    assert_eq!(done.observation, record.observation);
    assert_eq!(done.dispatch, record.dispatch);
    assert_eq!(done.execution_binding, record.execution_binding);
    assert_eq!(done.protected_output, record.protected_output);
    assert_eq!(done.owner_binding, record.owner_binding);
    assert!(ensure_returnable(&done).is_ok());
    assert_eq!(
        owner.notices(),
        vec![Sent(3, AgentRunPhase::Succeeded, true); 2]
    );
    assert_eq!(owner.effect_reads(), 0);
    assert_eq!(
        done.terminal_publication
            .as_ref()
            .unwrap()
            .acknowledged_revision,
        Some(4)
    );
    actor.shutdown().await.unwrap();
}

#[tokio::test]
async fn signed_actor_recovery_rejects_foreign_plan_and_config_before_transport() {
    let mut fixture = ActorFixture::new().await;
    let (keys, other_bundle) = signed::authority_bundle(
        "other-request",
        /*now*/ 1000,
        OutputStorageMode::DigestOnly,
    );
    let other_plan = verify_execution_plan_for_recovery(&keys, &other_bundle).unwrap();
    assert!(
        fixture
            .driver
            .reconcile_terminal_publication(&mut fixture.writer, &other_plan)
            .await
            .is_err()
    );
    fixture.driver.config.generation += 1;
    let error = fixture
        .driver
        .reconcile_terminal_publication(&mut fixture.writer, &fixture.recovery)
        .await
        .unwrap_err();
    assert_eq!(
        error.to_string(),
        "terminal actor recovery does not match the original execution identity"
    );
    assert_eq!(
        fixture.writer.record("r1".to_string()).await.unwrap(),
        Some(fixture.record)
    );
    assert!(!fixture.driver.config.agentd_socket.exists());
    fixture.actor.shutdown().await.unwrap();
}

#[tokio::test]
async fn signed_actor_recovery_refuses_each_changed_authority_identity() {
    let fixture = ActorFixture::new().await;
    let mutations: &[fn(&mut NativeRunRecord)] = &[
        |record| record.request.request_id = "other".to_string(),
        |record| record.request.principal_id = "other".to_string(),
        |record| record.request.model = "other".to_string(),
        |record| record.request.worker_generation += 1,
        |record| record.execution_binding = None,
        |record| record.terminal_owner = None,
        |record| record.dispatch = None,
        |record| record.execution_binding.as_mut().unwrap().authority_epoch += 1,
        |record| {
            record.execution_binding.as_mut().unwrap().bundle_digest = "f".repeat(/*n*/ 64)
        },
        |record| {
            record.execution_binding.as_mut().unwrap().manifest_digest = "f".repeat(/*n*/ 64)
        },
        |record| {
            record
                .execution_binding
                .as_mut()
                .unwrap()
                .quota_lease_digest = "f".repeat(/*n*/ 64)
        },
        |record| {
            record
                .execution_binding
                .as_mut()
                .unwrap()
                .resource_lease_digest = "f".repeat(/*n*/ 64)
        },
        |record| {
            record
                .execution_binding
                .as_mut()
                .unwrap()
                .output_policy_digest = "f".repeat(/*n*/ 64)
        },
        |record| {
            record
                .execution_binding
                .as_mut()
                .unwrap()
                .execution_binding_digest = "f".repeat(/*n*/ 64)
        },
        |record| record.execution_binding.as_mut().unwrap().provider_id = "other".to_string(),
        |record| record.execution_binding.as_mut().unwrap().model_id = "other".to_string(),
        |record| {
            record.execution_binding.as_mut().unwrap().model_digest = "f".repeat(/*n*/ 64)
        },
        |record| record.execution_binding.as_mut().unwrap().worker_id = "other".to_string(),
        |record| record.execution_binding.as_mut().unwrap().worker_generation += 1,
    ];
    for mutate in mutations {
        let mut changed = fixture.record.clone();
        mutate(&mut changed);
        assert!(require_recovery_identity(&fixture.driver, &changed, &fixture.recovery).is_err());
    }
    assert_eq!(
        fixture.writer.record("r1".to_string()).await.unwrap(),
        Some(fixture.record)
    );
    fixture.actor.shutdown().await.unwrap();
}
