use std::collections::BTreeSet;
#[cfg(unix)]
use std::os::unix::fs::PermissionsExt;
use std::sync::Arc;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_automation::AutomationSchedule;
use codex_hepta_automation::AutomationStore;
use codex_hepta_automation::AutomationTaskDraft;
use codex_hepta_automation::standalone_automation_task_operation_intent;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_operations::standalone_sqlite_qualification::DispatchEffect;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use std::time::Duration;

use super::RetainedAutomationRecoveryErrorV1;
use super::RetainedAutomationRecoveryGrantProviderV1;
use super::RetainedAutomationRecoveryHostV1;

const AGENT_ID: &str = "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12";
const THREAD_ID: &str = "019153a4-3088-7e03-a56a-9b1964f75ddd";

struct SigningGrantProvider {
    issuer: SigningKey,
    authority_epoch: u64,
}

impl RetainedAutomationRecoveryGrantProviderV1 for SigningGrantProvider {
    fn signed_grant(
        &self,
        intent: &codex_hepta_operations::standalone_sqlite_qualification::StandaloneSqliteOperationIntentV1,
    ) -> Result<SignedFinalUseGrant, RetainedAutomationRecoveryErrorV1> {
        let now = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_err(|error| RetainedAutomationRecoveryErrorV1::Grant(error.to_string()))?
            .as_millis() as u64;
        let grant = FinalUseGrant {
            schema_version: 1,
            signer_id: "automation-security-owner".to_string(),
            authority_epoch: self.authority_epoch,
            grant_id: format!("grant:{}", intent.operation_id),
            nonce: intent.semantic_digest().into_array(),
            binding: intent.final_use_binding(),
            not_before_unix_ms: now.saturating_sub(1_000),
            expires_at_unix_ms: now.saturating_add(30_000),
        };
        let signature = self
            .issuer
            .sign(
                &grant
                    .signing_bytes()
                    .map_err(|error| RetainedAutomationRecoveryErrorV1::Grant(error.to_string()))?,
            )
            .to_bytes()
            .to_vec();
        Ok(SignedFinalUseGrant { grant, signature })
    }
}

fn draft() -> AutomationTaskDraft {
    AutomationTaskDraft::new(
        THREAD_ID,
        "create through durable kernel operations",
        AutomationSchedule::FixedInterval { interval_ms: 5_000 },
        20_000,
        10_000,
    )
}

#[tokio::test]
#[cfg(unix)]
async fn configured_host_create_is_terminal_and_reopen_is_idempotent()
-> Result<(), Box<dyn std::error::Error>> {
    run_create(CreateCase::Normal).await
}

#[tokio::test]
#[cfg(unix)]
async fn denied_request_has_no_destination_receipt() -> Result<(), Box<dyn std::error::Error>> {
    run_create(CreateCase::Denied).await
}

#[tokio::test]
#[cfg(unix)]
async fn fenced_destination_does_not_invent_a_terminal_receipt()
-> Result<(), Box<dyn std::error::Error>> {
    run_create(CreateCase::Fenced).await
}

enum CreateCase {
    Normal,
    Denied,
    Fenced,
}

struct DeniedGrant;

impl RetainedAutomationRecoveryGrantProviderV1 for DeniedGrant {
    fn signed_grant(
        &self,
        _intent: &codex_hepta_operations::standalone_sqlite_qualification::StandaloneSqliteOperationIntentV1,
    ) -> Result<SignedFinalUseGrant, RetainedAutomationRecoveryErrorV1> {
        Err(RetainedAutomationRecoveryErrorV1::Grant(
            "fixture denied".to_string(),
        ))
    }
}

#[cfg(unix)]
async fn run_create(case: CreateCase) -> Result<(), Box<dyn std::error::Error>> {
    let temp = tempfile::tempdir()?;
    std::fs::set_permissions(temp.path(), std::fs::Permissions::from_mode(0o700))?;
    let root = temp.path().canonicalize()?;
    let fleet_root = HeptaFleetRoot::parse(root.join("fleet"))?;
    let registry = FleetRegistry::initialize(fleet_root.clone())?;
    let workspace = root.join("workspace");
    std::fs::create_dir(&workspace)?;
    let workspace = workspace.canonicalize()?;
    let agent_id = AgentId::parse(AGENT_ID)?;
    let manifest = AgentManifest::new(
        agent_id,
        WorkspaceBinding::new(workspace, &fleet_root)?,
        ResourceBudget::local_default(),
    )?;
    let layout = registry.register(manifest)?.layout;
    let automation = AutomationStore::open(&layout).await?;
    let operations_path = layout
        .agent_root()
        .join("kernel-operations")
        .join("automation.sqlite3");

    let issuer = SigningKey::from_bytes(&[83; 32]);
    let authority_dir = root.join("final-use");
    std::fs::create_dir(&authority_dir)?;
    std::fs::set_permissions(&authority_dir, std::fs::Permissions::from_mode(0o700))?;
    let authority = FinalUseAuthority::open_state_dir(
        &authority_dir,
        "automation-security-owner".to_string(),
        issuer.verifying_key().to_bytes(),
        FinalUseRevocations {
            authority_epoch: 7,
            revision: 1,
            revoked_grant_ids: BTreeSet::new(),
        },
    )?;
    let grants = Arc::new(SigningGrantProvider {
        issuer: issuer.clone(),
        authority_epoch: 7,
    });
    let deny = matches!(case, CreateCase::Denied);
    let grants: Arc<dyn RetainedAutomationRecoveryGrantProviderV1> =
        if deny { Arc::new(DeniedGrant) } else { grants };
    let generation = Generation::new(1)?;
    let host = RetainedAutomationRecoveryHostV1::open(
        &operations_path,
        automation.clone(),
        authority.clone(),
        grants.clone(),
        generation,
    )
    .await?;

    let draft = draft();
    let intent = standalone_automation_task_operation_intent(
        automation.owner_agent_id(),
        &draft,
        generation,
    )?;
    assert_eq!(host.generation(), generation);
    if deny {
        assert!(matches!(
            host.create_automation_task(draft).await,
            Err(RetainedAutomationRecoveryErrorV1::Grant(_))
        ));
        assert!(automation.list_tasks(10).await?.is_empty());
        assert!(
            automation
                .observe_standalone_qualification_operation(&intent)
                .await?
                .is_none()
        );
        let pending = host
            .source_store()
            .operation(&intent.scope_id, &intent.operation_id)
            .await?
            .expect("durable intent");
        assert_eq!(
            pending.state,
            codex_hepta_operations::standalone_sqlite_qualification::DurableOperationState::Prepared
        );
        assert_eq!(pending.dispatch_digest, None);
        return Ok(());
    }
    if matches!(case, CreateCase::Fenced) {
        automation.quiesce_timer().await?;
        let successor = automation.handoff_timer().await?;
        successor.resume_timer().await?;
        assert!(matches!(
            host.create_automation_task(draft).await,
            Err(RetainedAutomationRecoveryErrorV1::Automation(
                codex_hepta_automation::AutomationError::TimerFenced
            ))
        ));
        let record = host
            .source_store()
            .operation(&intent.scope_id, &intent.operation_id)
            .await?
            .expect("original dispatch");
        assert!(record.dispatch_digest.is_some());
        assert_eq!(record.terminal_outcome, None);
        assert!(successor.list_tasks(1).await?.is_empty());
        let page = successor
            .reconcile_standalone_qualification_task_operation_page(
                host.source_store(),
                &host.observer_id,
                generation,
                None,
                2,
            )
            .await?;
        assert_eq!(
            page,
            codex_hepta_automation::StandaloneTaskOperationRecoveryPage {
                unresolved: 1,
                ..Default::default()
            }
        );
        return Ok(());
    }
    let first = host.create_automation_task(draft.clone()).await?;
    let record = host
        .source_store()
        .operation(&intent.scope_id, &intent.operation_id)
        .await?
        .expect("durable source operation");
    assert_eq!(
        record.state,
        codex_hepta_operations::standalone_sqlite_qualification::DurableOperationState::Applied
    );
    let destination = automation
        .observe_standalone_qualification_operation(&intent)
        .await?
        .expect("destination receipt");
    assert_eq!(
        record.terminal_evidence_digest,
        Some(destination.outcome_digest)
    );
    assert_eq!(automation.list_tasks(10).await?.len(), 1);

    drop(host);
    let reopened = RetainedAutomationRecoveryHostV1::open(
        &operations_path,
        automation.clone(),
        authority,
        Arc::new(DeniedGrant),
        generation,
    )
    .await?;
    let replay = reopened.create_automation_task(draft.clone()).await?;
    let mut different = draft;
    different.prompt.push_str(" changed");
    assert!(reopened.create_automation_task(different).await.is_err());
    assert_eq!(replay, first);
    assert_eq!(automation.list_tasks(10).await?.len(), 1);
    Ok(())
}

#[tokio::test]
#[cfg(unix)]
async fn newer_generation_reopen_reconciles_applied_destination_without_redispatch()
-> Result<(), Box<dyn std::error::Error>> {
    run_handoff(Handoff::Committed).await
}

#[tokio::test]
#[cfg(unix)]
async fn delayed_destination_is_not_a_negative_receipt() -> Result<(), Box<dyn std::error::Error>> {
    run_handoff(Handoff::DelayedReopen).await
}

#[tokio::test]
#[cfg(unix)]
async fn owner_reconciles_delayed_receipt_without_restarting_the_service()
-> Result<(), Box<dyn std::error::Error>> {
    run_handoff(Handoff::DelayedLive).await
}

enum Handoff {
    Committed,
    DelayedReopen,
    DelayedLive,
}

#[cfg(unix)]
async fn run_handoff(case: Handoff) -> Result<(), Box<dyn std::error::Error>> {
    let temp = tempfile::tempdir()?;
    std::fs::set_permissions(temp.path(), std::fs::Permissions::from_mode(0o700))?;
    let root = temp.path().canonicalize()?;
    let fleet_root = HeptaFleetRoot::parse(root.join("fleet"))?;
    let registry = FleetRegistry::initialize(fleet_root.clone())?;
    let workspace = root.join("workspace");
    std::fs::create_dir(&workspace)?;
    let workspace = workspace.canonicalize()?;
    let agent_id = AgentId::parse(AGENT_ID)?;
    let manifest = AgentManifest::new(
        agent_id,
        WorkspaceBinding::new(workspace, &fleet_root)?,
        ResourceBudget::local_default(),
    )?;
    let layout = registry.register(manifest)?.layout;
    let automation = AutomationStore::open(&layout).await?;
    let operations_path = layout
        .agent_root()
        .join("kernel-operations")
        .join("automation.sqlite3");

    let issuer = SigningKey::from_bytes(&[91; 32]);
    let authority_dir = root.join("final-use-handoff");
    std::fs::create_dir(&authority_dir)?;
    std::fs::set_permissions(&authority_dir, std::fs::Permissions::from_mode(0o700))?;
    let authority = FinalUseAuthority::open_state_dir(
        &authority_dir,
        "automation-security-owner".to_string(),
        issuer.verifying_key().to_bytes(),
        FinalUseRevocations {
            authority_epoch: 11,
            revision: 1,
            revoked_grant_ids: BTreeSet::new(),
        },
    )?;
    let grants = Arc::new(SigningGrantProvider {
        issuer,
        authority_epoch: 11,
    });

    let generation_one = Generation::new(1)?;
    let host = RetainedAutomationRecoveryHostV1::open(
        &operations_path,
        automation.clone(),
        authority.clone(),
        grants.clone(),
        generation_one,
    )
    .await?;
    let draft = draft();
    let intent = standalone_automation_task_operation_intent(
        automation.owner_agent_id(),
        &draft,
        generation_one,
    )?;
    host.source_store().prepare_intent(&intent).await?;
    let claim = host
        .source_store()
        .claim_operation(
            &intent.scope_id,
            &intent.operation_id,
            &StableId::new("agentd:test-handoff-worker")?,
            generation_one,
            Duration::from_secs(30),
        )
        .await?
        .expect("generation-one claim");
    let signed = grants.signed_grant(&intent)?;
    let authorized = host
        .source_store()
        .authorize_dispatch(&authority, &signed, &claim)
        .await?;
    host.source_store()
        .execute_authorized(authorized, |_| DispatchEffect::Dispatched {
            value: (),
            dispatch_digest: Digest32::of_bytes(b"handoff-transport-dispatched"),
            acknowledgement_digest: Some(Digest32::of_bytes(b"handoff-transport-ack")),
        })
        .await?;

    let delayed = !matches!(case, Handoff::Committed);
    if !delayed {
        automation
            .create_task_from_standalone_qualification_operation(&intent, &draft)
            .await?;
    }
    let before = host
        .source_store()
        .operation(&intent.scope_id, &intent.operation_id)
        .await?
        .expect("source operation before restart");
    assert_eq!(
        before.state,
        codex_hepta_operations::standalone_sqlite_qualification::DurableOperationState::Dispatched
    );
    assert_eq!(before.intent.owner_generation, generation_one);
    drop(host);

    let generation_two = Generation::new(2)?;
    let reopened = RetainedAutomationRecoveryHostV1::open(
        &operations_path,
        automation.clone(),
        authority.clone(),
        grants.clone(),
        generation_two,
    )
    .await?;
    if delayed {
        let pending = reopened
            .source_store()
            .operation(&intent.scope_id, &intent.operation_id)
            .await?
            .expect("retained source");
        assert_eq!(
            pending.state,
            codex_hepta_operations::standalone_sqlite_qualification::DurableOperationState::Indeterminate
        );
        assert_eq!(pending.terminal_outcome, None);
        assert!(
            automation
                .observe_standalone_qualification_operation(&intent)
                .await?
                .is_none()
        );
        assert!(automation.list_tasks(10).await?.is_empty());
        // Finish the already dispatched destination write after the first readback.
        // Neither the initial source nor the new host sends another dispatch.
        automation
            .create_task_from_standalone_qualification_operation(&intent, &draft)
            .await?;
        if matches!(case, Handoff::DelayedLive) {
            use codex_hepta_automation::StandaloneTaskOperationRecoveryPage;
            let source = reopened.source_store();
            let observer = &reopened.observer_id;
            let stale = automation
                .reconcile_standalone_qualification_task_operation_page(
                    source,
                    observer,
                    generation_one,
                    None,
                    1,
                )
                .await;
            assert_eq!(
                stale,
                Err(codex_hepta_automation::AutomationError::AccessDenied)
            );
            assert_eq!(
                source
                    .operation(&intent.scope_id, &intent.operation_id)
                    .await?,
                Some(pending)
            );
            let settled = automation
                .reconcile_standalone_qualification_task_operation_page(
                    source,
                    observer,
                    generation_two,
                    None,
                    1,
                )
                .await?;
            assert_eq!(
                settled,
                StandaloneTaskOperationRecoveryPage {
                    confirmed: 1,
                    next_after: Some(intent.operation_id.clone()),
                    ..Default::default()
                }
            );
            for after in [settled.next_after.as_ref(), None] {
                let empty = automation
                    .reconcile_standalone_qualification_task_operation_page(
                        source,
                        observer,
                        generation_two,
                        after,
                        1,
                    )
                    .await?;
                assert_eq!(empty, StandaloneTaskOperationRecoveryPage::default());
            }
            let receipt = automation
                .observe_standalone_qualification_operation(&intent)
                .await?
                .expect("late receipt");
            let recovered = source
                .operation(&intent.scope_id, &intent.operation_id)
                .await?
                .expect("recovered source");
            assert_eq!(
                recovered.terminal_evidence_digest,
                Some(receipt.outcome_digest)
            );
            assert_eq!(
                recovered.state,
                codex_hepta_operations::standalone_sqlite_qualification::DurableOperationState::Applied
            );
            assert_eq!(automation.list_tasks(10).await?.len(), 1);
            return Ok(());
        }
        drop(reopened);
        let active = RetainedAutomationRecoveryHostV1::open(
            &operations_path,
            automation.clone(),
            authority,
            grants,
            generation_two,
        )
        .await?;
        let reconciled = active
            .source_store()
            .operation(&intent.scope_id, &intent.operation_id)
            .await?
            .expect("late receipt reconciled");
        assert_eq!(
            reconciled.state,
            codex_hepta_operations::standalone_sqlite_qualification::DurableOperationState::Applied
        );
        assert_eq!(
            reconciled.terminal_outcome,
            Some(codex_hepta_operations::ReconciliationOutcome::Applied)
        );
        assert_eq!(automation.list_tasks(10).await?.len(), 1);
        return Ok(());
    }
    let terminal = reopened
        .source_store()
        .operation(&intent.scope_id, &intent.operation_id)
        .await?
        .expect("source operation after generation handoff");
    assert_eq!(
        terminal.state,
        codex_hepta_operations::standalone_sqlite_qualification::DurableOperationState::Applied
    );
    assert_eq!(terminal.intent.owner_generation, generation_two);
    assert_eq!(automation.list_tasks(10).await?.len(), 1);
    Ok(())
}
