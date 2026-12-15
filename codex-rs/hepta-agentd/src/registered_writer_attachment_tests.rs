//! Explicit local construction fixtures. No Root authority, independent durable
//! checkpoint deployment, uid 0 service or pidfd qualification is established.

use super::*;
use pretty_assertions::assert_eq;
use std::sync::atomic::AtomicBool;

async fn unleased_owner(
    spawn_generation: u64,
) -> Result<(tempfile::TempDir, AgentdConfig, CognitiveRecoveryAnchor), Box<dyn Error>> {
    let directory = tempfile::tempdir()?;
    let root = directory.path().canonicalize()?;
    let fleet_path = root.join("fleet");
    let fleet = HeptaFleetRoot::parse(fleet_path.clone())?;
    let registry = FleetRegistry::initialize(fleet.clone())?;
    let workspace = root.join("workspace");
    fs::create_dir(&workspace)?;
    let owner = AgentId::parse("00000000-0000-4000-8000-00000000c074")?;
    let record = registry.register(AgentManifest::new(
        owner.clone(),
        WorkspaceBinding::new(workspace.clone(), &fleet)?,
        ResourceBudget::local_default(),
    )?)?;
    registry.compare_and_transition(
        &owner,
        /*expected_generation*/ 0,
        AgentLifecycle::Starting,
    )?;
    if spawn_generation == 3 {
        registry.compare_and_transition(
            &owner,
            /*expected_generation*/ 1,
            AgentLifecycle::Failed,
        )?;
        registry.compare_and_transition(
            &owner,
            /*expected_generation*/ 2,
            AgentLifecycle::Starting,
        )?;
    } else {
        assert_eq!(spawn_generation, 1);
    }
    let config = AgentdConfig::load(
        fleet_path,
        owner,
        spawn_generation,
        record.layout.home_root().to_path_buf(),
        record.layout.run_root().to_path_buf(),
        record.layout.home_root().to_path_buf(),
        workspace,
    )?;
    let store = CognitiveStore::open(&record.layout).await?;
    let original = store.recovery_anchor().await?;
    store.close().await;
    Ok((directory, config, original))
}

async fn close_original_host(host: &AgentdProductionWriterHost) -> Result<(), Box<dyn Error>> {
    let runtime = host.cognitive_runtime();
    runtime
        .available_store()
        .ok_or("registered writer fixture lost its original store")?
        .as_ref()
        .clone()
        .close()
        .await;
    Ok(())
}

struct RevocableProcessVerifier {
    original: ProcessVerifier,
    sender_revoked: AtomicBool,
}

impl ProductionAuthorityVerifier for RevocableProcessVerifier {
    fn verify(&self, authority: &ProductionAuthorityLease, owner: &AgentId) -> Result<(), String> {
        self.original.verify(authority, owner)
    }

    fn verify_sender_process_binding(
        &self,
        authority: &ProductionAuthorityLease,
        owner: &AgentId,
        lease_id: &str,
        local: u64,
        spawn: u64,
    ) -> Result<(), String> {
        self.original
            .verify_sender_process_binding(authority, owner, lease_id, local, spawn)?;
        if self.sender_revoked.load(Ordering::SeqCst) {
            return Err("registered fixture sender was revoked".to_string());
        }
        Ok(())
    }
}

#[tokio::test]
async fn ordinary_writer_attachment_keeps_distinct_generation_fence() -> Result<(), Box<dyn Error>>
{
    let (_directory, config, cut) = unleased_owner(/*spawn_generation*/ 3).await?;
    let grant = authority(&config.identity().agent_id, /*local*/ 1, now()? + 300)?;
    let peer = checkpoint(cut, &grant, /*local*/ 1)?;
    let (host, _checkpoint) = AgentdProductionWriterHost::open_with_protected_recovery(
        &config,
        grant,
        Arc::new(ProcessVerifier { spawn: 3, local: 1 }),
        LEASE,
        /*lease_generation*/ 1,
        inputs(&peer),
    )
    .await?;
    let host = Arc::new(host);
    assert_eq!(host.spawn_generation(), 3);
    assert_eq!(host.writer().generation(), 1);
    assert!(matches!(
        config.with_production_writer_host(Arc::clone(&host)),
        Err(AgentdError::GenerationFenced(_))
    ));
    close_original_host(&host).await
}

#[tokio::test]
async fn registered_writer_attachment_accepts_authenticated_distinct_generations()
-> Result<(), Box<dyn Error>> {
    let (_directory, config, cut) = unleased_owner(/*spawn_generation*/ 3).await?;
    let grant = authority(&config.identity().agent_id, /*local*/ 1, now()? + 300)?;
    let peer = checkpoint(cut, &grant, /*local*/ 1)?;
    let (host, checkpoint) = AgentdProductionWriterHost::open_with_protected_recovery(
        &config,
        grant,
        Arc::new(ProcessVerifier { spawn: 3, local: 1 }),
        LEASE,
        /*lease_generation*/ 1,
        inputs(&peer),
    )
    .await?;
    let host = Arc::new(host);
    let config = config
        .with_registered_production_writer_host(Arc::clone(&host))
        .await?;
    let attached = config
        .production_writer_host()
        .ok_or("registered writer was not installed")?;
    assert!(Arc::ptr_eq(&attached, &host));
    assert_eq!(attached.spawn_generation(), 3);
    assert_eq!(attached.writer().generation(), 1);
    let sender = config.original_objective_sender(checkpoint, Duration::from_secs(/*secs*/ 2))?;
    sender.acknowledge_owner_cut().await?;
    assert_eq!(
        peer.receipt
            .lock()
            .unwrap_or_else(|_| panic!("registered fixture receipt mutex poisoned"))
            .head
            .phase,
        CognitiveCheckpointPhase::Current
    );
    close_original_host(&host).await
}

#[tokio::test]
async fn registered_writer_attachment_rechecks_sender_after_factory() -> Result<(), Box<dyn Error>>
{
    let (_directory, config, cut) = unleased_owner(/*spawn_generation*/ 3).await?;
    let grant = authority(&config.identity().agent_id, /*local*/ 1, now()? + 300)?;
    let peer = checkpoint(cut, &grant, /*local*/ 1)?;
    let verifier = Arc::new(RevocableProcessVerifier {
        original: ProcessVerifier { spawn: 3, local: 1 },
        sender_revoked: AtomicBool::new(/*v*/ false),
    });
    let (host, _checkpoint) = AgentdProductionWriterHost::open_with_protected_recovery(
        &config,
        grant,
        verifier.clone(),
        LEASE,
        /*lease_generation*/ 1,
        inputs(&peer),
    )
    .await?;
    let host = Arc::new(host);
    let calls = peer.calls.load(Ordering::SeqCst);
    verifier
        .sender_revoked
        .store(/*val*/ true, Ordering::SeqCst);
    assert!(matches!(
        config
            .with_registered_production_writer_host(Arc::clone(&host))
            .await,
        Err(AgentdError::GenerationFenced(_))
    ));
    assert_eq!(peer.calls.load(Ordering::SeqCst), calls);
    assert_eq!(
        peer.receipt
            .lock()
            .unwrap_or_else(|_| panic!("registered fixture receipt mutex poisoned"))
            .head
            .phase,
        CognitiveCheckpointPhase::Dirty
    );
    close_original_host(&host).await
}

#[cfg(feature = "qualification-cognitive-write")]
#[tokio::test]
async fn qualification_writer_cannot_enter_registered_attachment() -> Result<(), Box<dyn Error>> {
    let (_directory, config, _cut) = unleased_owner(/*spawn_generation*/ 1).await?;
    let grant = authority(&config.identity().agent_id, /*local*/ 1, now()? + 300)?;
    let store = CognitiveStore::open(&config.identity().layout).await?;
    let host = Arc::new(
        AgentdProductionWriterHost::open_with_store(
            store,
            grant,
            &ProcessVerifier { spawn: 1, local: 1 },
            LEASE,
            /*lease_generation*/ 1,
        )
        .await?,
    );
    assert!(matches!(
        config
            .with_registered_production_writer_host(Arc::clone(&host))
            .await,
        Err(AgentdError::GenerationFenced(_))
    ));
    close_original_host(&host).await
}

// Exercise the actual asynchronous Notes recovery attachment, including its
// private datagram exchange. These are local construction fixtures; they do
// not qualify a Root service, application helper ELF or durable checkpoint peer.
#[derive(Clone, Copy)]
enum RecoveryAttachmentCase {
    KeepAuthority,
    RevokeRuntimeAuthority,
    RevokeOriginalSender,
}

struct RevocableRuntimeVerifier {
    original: ProcessVerifier,
    revoked: AtomicBool,
}

impl ProductionAuthorityVerifier for RevocableRuntimeVerifier {
    fn verify(&self, authority: &ProductionAuthorityLease, owner: &AgentId) -> Result<(), String> {
        self.original.verify(authority, owner)?;
        if self.revoked.load(Ordering::SeqCst) {
            return Err("operation fixture authority was revoked".to_string());
        }
        Ok(())
    }
}

struct UnusedRecoveryGrantProvider(AtomicUsize);

impl crate::AgentdFinalUseGrantProvider for UnusedRecoveryGrantProvider {
    fn signed_grant(
        &self,
        _: &codex_hepta_contracts::FinalUseBinding,
    ) -> Result<codex_hepta_contracts::SignedFinalUseGrant, AgentdError> {
        self.0.fetch_add(1, Ordering::SeqCst);
        Err(AgentdError::Invalid(
            "recovery attachment must not request an effect grant".to_string(),
        ))
    }
}

async fn check_attachment_after_notes_recovery(
    case: RecoveryAttachmentCase,
) -> Result<(), Box<dyn Error>> {
    use codex_hepta_memory::NotesTargetIdentity;
    use codex_hepta_memory::ProductionNotesTarget;
    use std::io::Read as _;
    use std::os::unix::fs::PermissionsExt;
    use std::os::unix::net::UnixDatagram;
    use std::os::unix::net::UnixStream;

    let (directory, config, cut) = unleased_owner(/*spawn_generation*/ 3).await?;
    let grant = authority(&config.identity().agent_id, /*local*/ 1, now()? + 300)?;
    let peer = checkpoint(cut, &grant, /*local*/ 1)?;
    let original_verifier = Arc::new(RevocableProcessVerifier {
        original: ProcessVerifier { spawn: 3, local: 1 },
        sender_revoked: AtomicBool::new(/*v*/ false),
    });
    let (host, _checkpoint) = AgentdProductionWriterHost::open_with_protected_recovery(
        &config,
        grant.clone(),
        original_verifier.clone(),
        LEASE,
        /*lease_generation*/ 1,
        inputs(&peer),
    )
    .await?;
    let host = Arc::new(host);
    let runtime = host.cognitive_runtime();
    let store = runtime
        .available_store()
        .ok_or("recovery attachment fixture lost its original store")?;
    let before = store.recovery_anchor().await?;
    let checkpoint_calls = peer.calls.load(Ordering::SeqCst);

    let runtime_verifier = Arc::new(RevocableRuntimeVerifier {
        original: ProcessVerifier { spawn: 3, local: 1 },
        revoked: AtomicBool::new(/*v*/ false),
    });
    let (effect, mut application_effect) = UnixStream::pair()?;
    let (recovery, application) = UnixDatagram::pair()?;
    application.set_read_timeout(Some(Duration::from_secs(/*secs*/ 5)))?;
    application_effect.set_nonblocking(true)?;
    let identity = NotesTargetIdentity {
        session_instance: "5".repeat(32),
        task_id: 1,
        incarnation: "6".repeat(32),
    };
    let target = Arc::new(ProductionNotesTarget::new(
        identity.clone(),
        Arc::new(crate::AgentdNotesChannel::from_private_channels(
            effect, recovery,
        )?),
    )?);
    let observer = crate::AgentdNotesDocumentObserver::new(target.document_observer());
    let final_use_path = directory.path().join("recovery-attachment-final-use");
    fs::create_dir(&final_use_path)?;
    fs::set_permissions(&final_use_path, fs::Permissions::from_mode(0o700))?;
    let key = ed25519_dalek::SigningKey::from_bytes(&[57; 32]);
    let final_use = codex_hepta_contracts::FinalUseAuthority::open_state_dir(
        &final_use_path,
        "recovery-attachment-fixture".to_string(),
        key.verifying_key().to_bytes(),
        codex_hepta_contracts::FinalUseRevocations {
            authority_epoch: 13,
            revision: 1,
            revoked_grant_ids: std::collections::BTreeSet::new(),
        },
    )?;
    let grants = Arc::new(UnusedRecoveryGrantProvider(AtomicUsize::new(0)));
    let operations = crate::AgentdProductionOperationRuntimeConfig::new(
        grant,
        runtime_verifier.clone(),
        LEASE.to_string(),
        /*lease_generation*/ 1,
        final_use,
        target.clone(),
        grants.clone(),
        Duration::from_millis(/*millis*/ 25),
    )
    .with_notes_receipt_recovery(observer)?;
    operations.validate_for(&config)?;
    let observed_target = identity.clone();
    let original_for_peer = Arc::clone(&original_verifier);
    let runtime_for_peer = Arc::clone(&runtime_verifier);
    let application_peer = std::thread::spawn(move || -> Result<(), String> {
        let mut bytes = [0_u8; 8192];
        let size = application
            .recv(&mut bytes)
            .map_err(|error| error.to_string())?;
        let request: serde_json::Value =
            serde_json::from_slice(&bytes[..size]).map_err(|error| error.to_string())?;
        assert_eq!(request["schema_version"], 1);
        assert_eq!(request["action"], "read_previous_receipt");
        assert_eq!(
            request["target"],
            serde_json::to_value(&observed_target).map_err(|error| error.to_string())?,
        );
        let nonce = request["request_id"]
            .as_str()
            .ok_or("recovery attachment request nonce missing")?;
        assert_eq!(nonce.len(), 32);
        // Receiving this request proves the initial attach owner/lease checks
        // already passed and the actual recovery worker is awaiting this reply.
        match case {
            RecoveryAttachmentCase::KeepAuthority => {}
            RecoveryAttachmentCase::RevokeRuntimeAuthority => {
                runtime_for_peer
                    .revoked
                    .store(/*val*/ true, Ordering::SeqCst);
            }
            RecoveryAttachmentCase::RevokeOriginalSender => {
                original_for_peer
                    .sender_revoked
                    .store(/*val*/ true, Ordering::SeqCst);
            }
        }
        let response = serde_json::json!({
            "schema_version": 1,
            "action": "previous_receipt",
            "target": observed_target,
            "request_id": nonce,
            "pending_receipt": null,
        });
        application
            .send(&serde_json::to_vec(&response).map_err(|error| error.to_string())?)
            .map_err(|error| error.to_string())?;
        Ok(())
    });
    let result = operations.attach(Arc::clone(&host)).await;
    application_peer
        .join()
        .map_err(|_| "recovery attachment application fixture panicked")??;
    match case {
        RecoveryAttachmentCase::KeepAuthority => {
            let (attached, interval) = result?;
            assert!(Arc::ptr_eq(&attached.writer(), &host.writer()));
            assert_eq!(attached.spawn_generation(), 3);
            assert_eq!(attached.writer().generation(), 1);
            assert_eq!(attached.destination_count(), 1);
            assert_eq!(interval, Duration::from_millis(/*millis*/ 25));
        }
        RecoveryAttachmentCase::RevokeRuntimeAuthority => {
            let Err(AgentdError::GenerationFenced(reason)) = result else {
                panic!("operation authority revoked during recovery must publish no host");
            };
            assert!(reason.contains("operation fixture authority was revoked"));
        }
        RecoveryAttachmentCase::RevokeOriginalSender => {
            let Err(AgentdError::GenerationFenced(reason)) = result else {
                panic!("original sender revoked during recovery must publish no host");
            };
            assert!(reason.contains("registered fixture sender was revoked"));
        }
    }
    assert_eq!(host.destination_count(), 0);
    assert_eq!(grants.0.load(Ordering::SeqCst), 0);
    assert_eq!(peer.calls.load(Ordering::SeqCst), checkpoint_calls);
    assert_eq!(
        peer.receipt
            .lock()
            .unwrap_or_else(|_| panic!("recovery attachment receipt mutex poisoned"))
            .head
            .phase,
        CognitiveCheckpointPhase::Dirty,
    );
    assert_eq!(store.recovery_anchor().await?, before);
    assert_eq!(
        application_effect.read(&mut [0_u8; 1]).unwrap_err().kind(),
        std::io::ErrorKind::WouldBlock,
        "read-only recovery must not write an effect",
    );
    close_original_host(&host).await
}

#[tokio::test]
async fn operation_attachment_after_recovery_preserves_the_original_live_owner()
-> Result<(), Box<dyn Error>> {
    check_attachment_after_notes_recovery(RecoveryAttachmentCase::KeepAuthority).await
}

#[tokio::test]
async fn operation_attachment_rechecks_runtime_authority_after_recovery()
-> Result<(), Box<dyn Error>> {
    check_attachment_after_notes_recovery(RecoveryAttachmentCase::RevokeRuntimeAuthority).await
}

#[tokio::test]
async fn operation_attachment_rechecks_original_sender_after_recovery() -> Result<(), Box<dyn Error>>
{
    check_attachment_after_notes_recovery(RecoveryAttachmentCase::RevokeOriginalSender).await
}

// Local atomic configuration fixtures use the same real protected recovery as
// the registered-writer tests above. They do not qualify a Root service,
// application helper ELF, deployed issuer or independent checkpoint ceremony.
#[derive(Clone, Copy)]
enum OperationPairCase {
    PublishBoth,
    RevokeOriginalDuringLastRuntimeCheck,
    PreserveAlreadyInstalledWriter,
}

struct OperationPairRuntimeVerifier {
    original: ProcessVerifier,
    revoke_original: Option<Arc<RevocableProcessVerifier>>,
    calls: AtomicUsize,
}

impl ProductionAuthorityVerifier for OperationPairRuntimeVerifier {
    fn verify(&self, authority: &ProductionAuthorityLease, owner: &AgentId) -> Result<(), String> {
        self.original.verify(authority, owner)?;
        self.calls.fetch_add(1, Ordering::SeqCst);
        if let Some(original) = &self.revoke_original {
            original
                .sender_revoked
                .store(/*val*/ true, Ordering::SeqCst);
        }
        Ok(())
    }
}

async fn check_atomic_operation_pair(case: OperationPairCase) -> Result<(), Box<dyn Error>> {
    use codex_hepta_memory::NotesTargetIdentity;
    use codex_hepta_memory::ProductionNotesTarget;
    use std::io::Read as _;
    use std::os::unix::fs::PermissionsExt;
    use std::os::unix::net::UnixDatagram;
    use std::os::unix::net::UnixStream;

    let (directory, mut config, cut) = unleased_owner(/*spawn_generation*/ 3).await?;
    let grant = authority(&config.identity().agent_id, /*local*/ 1, now()? + 300)?;
    let peer = checkpoint(cut, &grant, /*local*/ 1)?;
    let original_verifier = Arc::new(RevocableProcessVerifier {
        original: ProcessVerifier { spawn: 3, local: 1 },
        sender_revoked: AtomicBool::new(/*v*/ false),
    });
    let (host, _checkpoint) = AgentdProductionWriterHost::open_with_protected_recovery(
        &config,
        grant.clone(),
        original_verifier.clone(),
        LEASE,
        /*lease_generation*/ 1,
        inputs(&peer),
    )
    .await?;
    let host = Arc::new(host);
    let runtime = host.cognitive_runtime();
    let store = runtime
        .available_store()
        .ok_or("atomic operation-pair fixture lost its original store")?;
    let before = store.recovery_anchor().await?;
    let checkpoint_calls = peer.calls.load(Ordering::SeqCst);

    let runtime_verifier = Arc::new(OperationPairRuntimeVerifier {
        original: ProcessVerifier { spawn: 3, local: 1 },
        revoke_original: match case {
            OperationPairCase::RevokeOriginalDuringLastRuntimeCheck => {
                Some(Arc::clone(&original_verifier))
            }
            _ => None,
        },
        calls: AtomicUsize::new(0),
    });
    let (effect, mut application_effect) = UnixStream::pair()?;
    let (recovery, _application_recovery) = UnixDatagram::pair()?;
    application_effect.set_nonblocking(true)?;
    let target = Arc::new(ProductionNotesTarget::new(
        NotesTargetIdentity {
            session_instance: "7".repeat(32),
            task_id: 1,
            incarnation: "8".repeat(32),
        },
        Arc::new(crate::AgentdNotesChannel::from_private_channels(
            effect, recovery,
        )?),
    )?);
    let final_use_path = directory.path().join("atomic-operation-pair-final-use");
    fs::create_dir(&final_use_path)?;
    fs::set_permissions(&final_use_path, fs::Permissions::from_mode(0o700))?;
    let key = ed25519_dalek::SigningKey::from_bytes(&[59; 32]);
    let final_use = codex_hepta_contracts::FinalUseAuthority::open_state_dir(
        &final_use_path,
        "atomic-operation-pair-fixture".to_string(),
        key.verifying_key().to_bytes(),
        codex_hepta_contracts::FinalUseRevocations {
            authority_epoch: 13,
            revision: 1,
            revoked_grant_ids: std::collections::BTreeSet::new(),
        },
    )?;
    let grants = Arc::new(UnusedRecoveryGrantProvider(AtomicUsize::new(0)));
    let operations = crate::AgentdProductionOperationRuntimeConfig::new(
        grant,
        runtime_verifier.clone(),
        LEASE.to_string(),
        /*lease_generation*/ 1,
        final_use,
        target.clone(),
        grants.clone(),
        Duration::from_millis(/*millis*/ 25),
    );
    if matches!(case, OperationPairCase::PreserveAlreadyInstalledWriter) {
        config = config
            .with_registered_production_writer_host(Arc::clone(&host))
            .await?;
    }
    let result = config
        .install_production_hosts(Arc::clone(&host), operations)
        .await;
    match case {
        OperationPairCase::PublishBoth => {
            result?;
            let installed_host = config
                .production_writer_host()
                .ok_or("atomic operation pair did not install its original writer")?;
            let installed_operations = config
                .take_production_operations()
                .ok_or("atomic operation pair did not install its original operations")?;
            assert!(Arc::ptr_eq(&installed_host, &host));
            assert_eq!(installed_host.spawn_generation(), 3);
            assert_eq!(installed_host.writer().generation(), 1);
            assert_eq!(&installed_operations.authority, host.writer().authority());
            assert_eq!(installed_operations.lease_id, LEASE);
            assert_eq!(installed_operations.lease_generation, 1);
            assert_eq!(
                installed_operations.reconcile_interval,
                Duration::from_millis(/*millis*/ 25),
            );
            assert!(runtime_verifier.calls.load(Ordering::SeqCst) > 0);
            assert!(!original_verifier.sender_revoked.load(Ordering::SeqCst));
        }
        OperationPairCase::RevokeOriginalDuringLastRuntimeCheck => {
            let Err(AgentdError::GenerationFenced(reason)) = result else {
                panic!("last runtime callback must not publish a revoked original sender");
            };
            assert!(reason.contains("registered fixture sender was revoked"));
            assert!(runtime_verifier.calls.load(Ordering::SeqCst) > 0);
            assert!(original_verifier.sender_revoked.load(Ordering::SeqCst));
            assert!(config.production_writer_host().is_none());
            assert!(config.take_production_operations().is_none());
        }
        OperationPairCase::PreserveAlreadyInstalledWriter => {
            assert!(matches!(result, Err(AgentdError::Invalid(_))));
            let installed_host = config
                .production_writer_host()
                .ok_or("refused operation pair removed the previously installed writer")?;
            assert!(Arc::ptr_eq(&installed_host, &host));
            assert!(config.take_production_operations().is_none());
            assert_eq!(runtime_verifier.calls.load(Ordering::SeqCst), 0);
            assert!(!original_verifier.sender_revoked.load(Ordering::SeqCst));
        }
    }
    assert_eq!(host.destination_count(), 0);
    assert_eq!(grants.0.load(Ordering::SeqCst), 0);
    assert_eq!(peer.calls.load(Ordering::SeqCst), checkpoint_calls);
    assert_eq!(
        peer.receipt
            .lock()
            .unwrap_or_else(|_| panic!("atomic operation-pair receipt mutex poisoned"))
            .head
            .phase,
        CognitiveCheckpointPhase::Dirty,
    );
    assert_eq!(store.recovery_anchor().await?, before);
    assert_eq!(
        application_effect.read(&mut [0_u8; 1]).unwrap_err().kind(),
        std::io::ErrorKind::WouldBlock,
        "atomic configuration must not write an effect",
    );
    close_original_host(&host).await
}

#[tokio::test]
async fn atomic_operation_pair_accepts_same_original_distinct_generations()
-> Result<(), Box<dyn Error>> {
    check_atomic_operation_pair(OperationPairCase::PublishBoth).await
}

#[tokio::test]
async fn atomic_operation_pair_final_sender_refusal_publishes_neither_handle()
-> Result<(), Box<dyn Error>> {
    check_atomic_operation_pair(OperationPairCase::RevokeOriginalDuringLastRuntimeCheck).await
}

#[tokio::test]
async fn atomic_operation_pair_refuses_partial_configuration_without_replacement()
-> Result<(), Box<dyn Error>> {
    check_atomic_operation_pair(OperationPairCase::PreserveAlreadyInstalledWriter).await
}
