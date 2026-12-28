//! Real host close and guarded publication through the original SQLite owner.
use super::*;
use pretty_assertions::assert_eq;

// A new local lease is recovered by the same original Agentd process.
// This fixture independently binds the complete recovered authority, lease id,
// local CAS generation and retained process generation; it does not change the
// production verifier's default equal-generation profile.
struct RecoveryProcessVerifier {
    inner: Arc<dyn ProductionAuthorityVerifier>,
    authority: ProductionAuthorityLease,
    lease_id: String,
    local_generation: u64,
    spawn_generation: u64,
}

impl ProductionAuthorityVerifier for RecoveryProcessVerifier {
    fn verify(
        &self,
        authority: &ProductionAuthorityLease,
        expected_agent: &AgentId,
    ) -> Result<(), String> {
        self.inner.verify(authority, expected_agent)?;
        if authority != &self.authority || expected_agent != &self.authority.agent_id {
            return Err("fixture recovered authority differs".into());
        }
        Ok(())
    }

    fn verify_sender_process_binding(
        &self,
        authority: &ProductionAuthorityLease,
        expected_agent: &AgentId,
        local_lease_id: &str,
        local_generation: u64,
        spawn_generation: u64,
    ) -> Result<(), String> {
        self.verify(authority, expected_agent)?;
        if local_lease_id != self.lease_id.as_str()
            || local_generation != self.local_generation
            || spawn_generation != self.spawn_generation
            || spawn_generation == 0
        {
            return Err("fixture recovered process registration differs".into());
        }
        Ok(())
    }
}

struct RejectRecoveredBinding {
    inner: Arc<dyn ProductionAuthorityVerifier>,
    bindings: AtomicUsize,
}

impl ProductionAuthorityVerifier for RejectRecoveredBinding {
    fn verify(
        &self,
        authority: &ProductionAuthorityLease,
        expected_agent: &AgentId,
    ) -> Result<(), String> {
        self.inner.verify(authority, expected_agent)
    }

    fn verify_sender_process_binding(
        &self,
        authority: &ProductionAuthorityLease,
        expected_agent: &AgentId,
        local_lease_id: &str,
        local_generation: u64,
        spawn_generation: u64,
    ) -> Result<(), String> {
        self.inner.verify_sender_process_binding(
            authority,
            expected_agent,
            local_lease_id,
            local_generation,
            spawn_generation,
        )?;
        if self.bindings.fetch_add(1, Ordering::SeqCst) == 0 {
            Ok(())
        } else {
            Err("fixture refuses the recovered host binding".into())
        }
    }
}

#[tokio::test]
async fn shared_host_close_refuses_before_the_sole_host_closes_its_actual_pool()
-> Result<(), Box<dyn Error>> {
    let NotesHostFixture {
        directory: _directory,
        config: _config,
        host,
        operations: _operations,
        issuer: _issuer,
        final_use: _final_use,
        primary_device: _primary_device,
    } = notes_host_fixture().await?;
    let reader = host.cognitive_runtime();
    let store = reader
        .available_store()
        .ok_or("original read side is absent")?
        .clone();
    let sole = host.clone();
    let result = host.close().await;
    assert!(matches!(
        result,
        Err(AgentdError::Invalid(ref reason))
            if reason == "cannot close a shared original writer host"
    ));
    sole.writer().verify_current_authority().await?;
    assert!(store.recovery_anchor().await.is_ok());
    sole.close().await?;
    assert!(store.recovery_anchor().await.is_err());
    Ok(())
}

#[tokio::test]
async fn guarded_host_recovery_rejects_invalid_publication_then_uses_the_original_issuer()
-> Result<(), Box<dyn Error>> {
    let NotesHostFixture {
        directory: _directory,
        config,
        host,
        operations,
        issuer,
        final_use,
        primary_device: _primary_device,
    } = notes_host_fixture().await?;
    let reader = host.cognitive_runtime();
    let predecessor = reader
        .available_store()
        .ok_or("original read side is absent")?
        .path()
        .to_path_buf();
    drop(reader);
    let released = host.writer().release().await?;
    assert_eq!(released.state, "released");
    let cut = host.writer().recovery_anchor().await?;
    host.close().await?;
    let authority = ProductionAuthorityLease::from_verified_parts(
        operations.authority.agent_id.clone(),
        operations.authority.grant_digest.clone(),
        operations.authority.authority_epoch,
        operations
            .authority
            .owner_epoch
            .checked_add(/*rhs*/ 1)
            .ok_or("owner epoch overflow")?,
        operations.authority.lease_expires_at_unix_seconds,
        ProductionAuthorityToken::from_verified_bytes(
            b"notes-host-recovered-fixture-token".to_vec(),
        )?,
    )?;

    let registered: Arc<dyn ProductionAuthorityVerifier> = Arc::new(RecoveryProcessVerifier {
        inner: operations.verifier.clone(),
        authority: authority.clone(),
        lease_id: operations.lease_id.clone(),
        local_generation: 2,
        spawn_generation: config.identity().spawn_generation,
    });

    issuer.invalid_first_signature.store(true, Ordering::SeqCst);
    let refused = AgentdProductionWriterHost::open_with_recovery_guarded(
        &config,
        CognitiveRecoveryRequirement::ExactCurrentCut(&cut),
        authority.clone(),
        registered.clone(),
        operations.lease_id.clone(),
        /*lease_generation*/ 2,
        &final_use,
        issuer.as_ref(),
    )
    .await;
    assert!(matches!(refused, Err(AgentdError::Protocol(_))));
    assert_eq!(issuer.requests.load(Ordering::SeqCst), 1);
    let unchanged = CognitiveStore::open(&config.identity().layout).await?;
    assert_eq!(unchanged.path(), predecessor.as_path());
    assert_eq!(unchanged.recovery_anchor().await?, cut);
    unchanged.close().await;

    let recovered = AgentdProductionWriterHost::open_with_recovery_guarded(
        &config,
        CognitiveRecoveryRequirement::ExactCurrentCut(&cut),
        authority.clone(),
        registered.clone(),
        operations.lease_id.clone(),
        /*lease_generation*/ 2,
        &final_use,
        issuer.as_ref(),
    )
    .await?;
    assert_eq!(issuer.requests.load(Ordering::SeqCst), 2);
    assert_eq!(recovered.recovered_source_anchor(), Some(&cut));
    assert_eq!(recovered.writer().generation(), 2);
    assert_eq!(
        recovered.writer().owner_agent_id(),
        &config.identity().agent_id
    );
    let binding = issuer
        .binding
        .lock()
        .map_err(|error| error.to_string())?
        .clone()
        .ok_or("publication did not request an exact binding")?;
    assert_eq!(binding.subject_id, config.identity().agent_id.as_str());
    assert_eq!(
        binding.destination_id,
        format!("hepta.memory.recovery:{}", config.identity().agent_id)
    );
    let reader = recovered.cognitive_runtime();
    assert_ne!(
        reader
            .available_store()
            .ok_or("recovered read side is absent")?
            .path(),
        predecessor.as_path()
    );
    drop(reader);
    recovered.close().await?;
    Ok(())
}

#[tokio::test]
async fn rejected_recovered_host_binding_closes_the_published_pool_before_returning()
-> Result<(), Box<dyn Error>> {
    let NotesHostFixture {
        directory: _directory,
        config,
        host,
        operations,
        issuer: _issuer,
        final_use: _final_use,
        primary_device: _primary_device,
    } = notes_host_fixture().await?;
    let reader = host.cognitive_runtime();
    let predecessor = reader
        .available_store()
        .ok_or("original read side is absent")?
        .path()
        .to_path_buf();
    drop(reader);
    let released = host.writer().release().await?;
    assert_eq!(released.state, "released");
    let cut = host.writer().recovery_anchor().await?;
    host.close().await?;
    let authority = ProductionAuthorityLease::from_verified_parts(
        operations.authority.agent_id.clone(),
        operations.authority.grant_digest.clone(),
        operations.authority.authority_epoch,
        operations
            .authority
            .owner_epoch
            .checked_add(/*rhs*/ 1)
            .ok_or("owner epoch overflow")?,
        operations.authority.lease_expires_at_unix_seconds,
        ProductionAuthorityToken::from_verified_bytes(
            b"notes-host-recovered-fixture-token".to_vec(),
        )?,
    )?;
    let registered: Arc<dyn ProductionAuthorityVerifier> = Arc::new(RecoveryProcessVerifier {
        inner: operations.verifier.clone(),
        authority: authority.clone(),
        lease_id: operations.lease_id.clone(),
        local_generation: 2,
        spawn_generation: config.identity().spawn_generation,
    });
    let verifier = Arc::new(RejectRecoveredBinding {
        inner: registered,
        bindings: AtomicUsize::new(/*v*/ 0),
    });
    let result = AgentdProductionWriterHost::open_with_recovery(
        &config,
        CognitiveRecoveryRequirement::ExactCurrentCut(&cut),
        authority.clone(),
        verifier.clone(),
        operations.lease_id.clone(),
        /*lease_generation*/ 2,
    )
    .await;
    assert!(matches!(
        result,
        Err(AgentdError::GenerationFenced(ref reason))
            if reason == "fixture refuses the recovered host binding"
    ));
    assert_eq!(verifier.bindings.load(Ordering::SeqCst), 2);
    // This is a fresh real store owner, not a path-only existence probe or
    // a retry of the now-stale pre-publication recovery cut.
    let reopened = CognitiveStore::open(&config.identity().layout).await?;
    assert_ne!(reopened.path(), predecessor.as_path());
    assert_eq!(
        reopened.recovery_anchor().await?.owner_agent_id,
        config.identity().agent_id
    );
    reopened.close().await;
    Ok(())
}
