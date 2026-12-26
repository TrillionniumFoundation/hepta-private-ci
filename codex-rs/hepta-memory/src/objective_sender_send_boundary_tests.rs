//! The final live process callback cannot return a send right after pool fencing.

use super::test_support::*;
use super::*;
use crate::CognitiveStore;
use crate::ProductionAuthorityLease;
use crate::ProductionAuthorityVerifier;
use crate::cognitive_test_support::agent_id;
use crate::cognitive_test_support::layout;
use codex_hepta_contracts::AgentId;
use pretty_assertions::assert_eq;
use std::sync::atomic::AtomicBool;
use tempfile::TempDir;

struct FenceAtFinalProcessCheck {
    authority: Arc<TestVerifier>,
    store: CognitiveStore,
    armed: AtomicBool,
}

impl ProductionAuthorityVerifier for FenceAtFinalProcessCheck {
    fn verify(
        &self,
        authority: &ProductionAuthorityLease,
        expected_agent: &AgentId,
    ) -> Result<(), String> {
        self.authority.verify(authority, expected_agent)
    }

    fn verify_sender_process_binding(
        &self,
        authority: &ProductionAuthorityLease,
        expected_agent: &AgentId,
        local_lease_id: &str,
        local_generation: u64,
        spawn_generation: u64,
    ) -> Result<(), String> {
        self.authority.verify_sender_process_binding(
            authority,
            expected_agent,
            local_lease_id,
            local_generation,
            spawn_generation,
        )?;
        if self.armed.swap(/*val*/ false, Ordering::SeqCst) {
            // Exercise the real same-pool uncertain-checkpoint Drop transition
            // at this callback boundary. This fixture does not claim a host ACK.
            drop(self.store.commit_gate.checkpoint_attempt());
        }
        Ok(())
    }
}

#[tokio::test]
async fn final_process_check_cannot_return_send_permission_after_pool_fence()
-> Result<(), Box<dyn std::error::Error + Send + Sync>> {
    let temp = TempDir::new()?;
    let owner = agent_id(OWNER);
    let store = CognitiveStore::open(&layout(&temp, &owner)).await?;
    let authority_verifier = Arc::new(TestVerifier::new());
    let verifier = Arc::new(FenceAtFinalProcessCheck {
        authority: Arc::clone(&authority_verifier),
        store: store.clone(),
        armed: AtomicBool::new(/*v*/ false),
    });
    let writer = Arc::new(
        ProductionDurableWriter::open_with_live_verifier(
            store.clone(),
            authority(&owner, /*owner_epoch*/ 87),
            verifier.clone(),
            LEASE,
            /*generation*/ 1,
        )
        .await?,
    );
    let checkpoint = Arc::new(TestCheckpoint::new(authority_verifier));
    let sender =
        writer.objective_sender(Arc::clone(&checkpoint), Duration::from_secs(/*secs*/ 2))?;
    let ticket = sender.retain_before_send(request()).await?;
    let retained = store.recovery_anchor().await?;

    verifier.armed.store(/*val*/ true, Ordering::SeqCst);
    assert!(matches!(
        sender.mark_send_started(&ticket).await,
        Err(ObjectiveSenderError::Writer(
            ProductionWriterError::CheckpointFenced
        ))
    ));
    assert!(writer.checkpoint_fenced());
    assert!(!verifier.armed.load(Ordering::SeqCst));
    assert_eq!(ticket.local.load(Ordering::SeqCst), STARTED);
    assert!(matches!(
        sender.mark_send_started(&ticket).await,
        Err(ObjectiveSenderError::SendPermissionUnavailable)
    ));
    assert!(sender.snapshot(&ticket).await?.observations.is_empty());
    assert_eq!(store.recovery_anchor().await?, retained);
    assert_eq!(
        checkpoint
            .seen
            .lock()
            .map_err(|_| std::io::Error::other("checkpoint record lock poisoned"))?
            .len(),
        1
    );
    drop(ticket);
    drop(sender);
    drop(writer);
    drop(verifier);
    store.close().await;
    Ok(())
}
