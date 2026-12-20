#![cfg(all(unix, feature = "qualification-cognitive-write"))]

use std::collections::BTreeSet;
use std::fs;
use std::os::unix::fs::PermissionsExt;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::sync::mpsc;
use std::time::Duration;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_agentd::AgentdError;
use codex_hepta_agentd::AgentdFinalUseGrantProvider;
use codex_hepta_agentd::AgentdProductionWriterHost;
use codex_hepta_cognitive_store::DurableCognitiveStore;
use codex_hepta_cognitive_store::ProductionAuthorityLease;
use codex_hepta_cognitive_store::ProductionAuthorityToken;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_memory::FinalUseProductionOutboxTarget;
use codex_hepta_memory::LocalOutcomeState;
use codex_hepta_memory::ProductionDispatchFuture;
use codex_hepta_memory::ProductionDispatchRequest;
use codex_hepta_memory::ProductionOutboxTarget;
use codex_hepta_memory::ProductionTargetOutcome;
use codex_hepta_operations::OperationIntentV1;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use tempfile::TempDir;
use tokio::sync::Notify;

struct BlockingProvider {
    calls: AtomicUsize,
    entered: Notify,
    finished: Notify,
    release: Mutex<mpsc::Receiver<()>>,
}

impl AgentdFinalUseGrantProvider for BlockingProvider {
    fn signed_grant(&self, _binding: &FinalUseBinding) -> Result<SignedFinalUseGrant, AgentdError> {
        self.calls.fetch_add(/*val*/ 1, Ordering::SeqCst);
        self.entered.notify_one();
        let _ = self
            .release
            .lock()
            .map_err(|_| AgentdError::Protocol("fixture release lock poisoned".to_string()))?
            .recv_timeout(Duration::from_secs(/*secs*/ 2));
        self.finished.notify_one();
        Err(AgentdError::Protocol(
            "fixture provider refusal".to_string(),
        ))
    }
}

struct Target(&'static str, Arc<AtomicUsize>);

impl ProductionOutboxTarget for Target {
    fn dispatch<'a>(&'a self, _request: ProductionDispatchRequest) -> ProductionDispatchFuture<'a> {
        self.1.fetch_add(/*val*/ 1, Ordering::SeqCst);
        Box::pin(async {
            ProductionTargetOutcome::Rejected {
                reason: "fixture target".into(),
            }
        })
    }
}

impl FinalUseProductionOutboxTarget for Target {
    fn destination_id(&self) -> &str {
        self.0
    }
}

#[tokio::test]
async fn cancelled_host_dispatch_keeps_provider_capacity_across_clones_and_destinations()
-> anyhow::Result<()> {
    let temp = TempDir::new()?;
    let fleet_path = temp.path().join("fleet");
    fs::create_dir(&fleet_path)?;
    let fleet = HeptaFleetRoot::parse(fleet_path)?;
    let owner = AgentId::parse("00000000-0000-4000-8000-00000000c060")?;
    let store = DurableCognitiveStore::open(&fleet.layout().agent(&owner)).await?;
    let authority = ProductionAuthorityLease::from_verified_parts(
        owner.clone(),
        Sha256Digest::for_bytes(b"provider-capacity-grant"),
        /*authority_epoch*/ 7,
        /*owner_epoch*/ 11,
        SystemTime::now().duration_since(UNIX_EPOCH)?.as_secs() + 300,
        ProductionAuthorityToken::from_verified_bytes(b"provider-capacity-fence".to_vec())?,
    )?;
    let verifier = |lease: &ProductionAuthorityLease, expected: &AgentId| {
        if lease.agent_id == *expected
            && lease.grant_digest == Sha256Digest::for_bytes(b"provider-capacity-grant")
        {
            Ok(())
        } else {
            Err("fixture authority mismatch".to_string())
        }
    };
    let host = AgentdProductionWriterHost::open_with_store(
        store.clone(),
        authority,
        &verifier,
        "provider-capacity",
        /*lease_generation*/ 1,
    )
    .await?;
    let directory = temp.path().join("final-use");
    fs::create_dir(&directory)?;
    fs::set_permissions(&directory, fs::Permissions::from_mode(/*mode*/ 0o700))?;
    let issuer = SigningKey::from_bytes(&[83; 32]);
    let final_use = FinalUseAuthority::open_state_dir(
        &directory,
        "provider-capacity".into(),
        issuer.verifying_key().to_bytes(),
        FinalUseRevocations {
            authority_epoch: 7,
            revision: 1,
            revoked_grant_ids: BTreeSet::new(),
        },
    )?;
    let (release, receiver) = mpsc::channel();
    let provider = Arc::new(BlockingProvider {
        calls: AtomicUsize::new(/*v*/ 0),
        entered: Notify::new(),
        finished: Notify::new(),
        release: Mutex::new(receiver),
    });
    let effects = Arc::new(AtomicUsize::new(/*v*/ 0));
    let host = host
        .attach_target(
            final_use.clone(),
            Arc::new(Target("capacity:a", effects.clone())),
            provider.clone(),
        )?
        .attach_additional_target(final_use, Arc::new(Target("capacity:b", effects.clone())))?;
    let payload = r#"{"kind":"capacity-fixture"}"#;
    let mut queued = Vec::new();
    for (id, destination) in [
        ("capacity:one", "capacity:a"),
        ("capacity:two", "capacity:b"),
    ] {
        let operation = OperationIntentV1::new(
            StableId::new(id)?,
            StableId::new(owner.as_str())?,
            StableId::new(destination)?,
            Digest32::of_bytes(payload.as_bytes()),
            Digest32::of_bytes(b"capacity-scope"),
            Generation::new(/*value*/ 1)?,
            /*expected_predecessor*/ None,
        )?;
        queued.push(
            host.writer()
                .prepare_operation(operation, "capacity.fixture", payload)
                .await?,
        );
    }
    let cloned_host = host.clone();
    let receipt = queued[0].clone();
    let first = tokio::spawn(async move {
        cloned_host
            .dispatch_to_with_grant_provider("capacity:a", receipt)
            .await
    });
    tokio::time::timeout(Duration::from_secs(/*secs*/ 1), provider.entered.notified()).await?;
    first.abort();
    assert!(matches!(first.await, Err(error) if error.is_cancelled()));
    let busy = host
        .dispatch_to_with_grant_provider("capacity:b", queued[1].clone())
        .await;
    release.send(())?;
    assert!(matches!(busy, Err(AgentdError::Overloaded { .. })));
    tokio::time::timeout(
        Duration::from_secs(/*secs*/ 1),
        provider.finished.notified(),
    )
    .await?;
    assert_eq!(provider.calls.load(Ordering::SeqCst), 1);
    assert_eq!(effects.load(Ordering::SeqCst), 0);
    for receipt in queued {
        assert_eq!(
            host.writer().status(&receipt.occurrence_key).await?,
            LocalOutcomeState::Queued
        );
        host.writer()
            .rollback_occurrence(&receipt.occurrence_key, "fixture provider denied")
            .await?;
    }
    host.writer().release().await?;
    drop(host);
    store.close().await;
    Ok(())
}
