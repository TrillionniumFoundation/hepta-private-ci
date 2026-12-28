//! A complete retained read must recheck its live owner after the final await.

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
use std::sync::atomic::AtomicUsize;
use tempfile::TempDir;

struct RevokeAfterCompletedRead {
    authority: Arc<TestVerifier>,
    armed: AtomicBool,
    completed_process_checks: AtomicUsize,
}

impl ProductionAuthorityVerifier for RevokeAfterCompletedRead {
    fn verify(
        &self,
        authority: &ProductionAuthorityLease,
        expected_agent: &AgentId,
    ) -> Result<(), String> {
        self.authority.verify(authority, expected_agent)?;
        if self.armed.load(Ordering::SeqCst)
            && self.completed_process_checks.load(Ordering::SeqCst) == 2
        {
            // The read snapshot and its post-read process check have completed.
            // Revoke after this accepted authority check, before its real
            // durable-store and local-lease readback futures run.
            self.authority.revoked.store(/*val*/ true, Ordering::SeqCst);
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
        self.authority.verify_sender_process_binding(
            authority,
            expected_agent,
            local_lease_id,
            local_generation,
            spawn_generation,
        )?;
        if self.armed.load(Ordering::SeqCst) {
            self.completed_process_checks
                .fetch_add(/*val*/ 1, Ordering::SeqCst);
        }
        Ok(())
    }
}

#[tokio::test]
async fn retained_owner_requests_refuses_revocation_before_final_durable_readback()
-> Result<(), Box<dyn std::error::Error + Send + Sync>> {
    let temp = TempDir::new()?;
    let owner = agent_id(OWNER);
    let store = CognitiveStore::open(&layout(&temp, &owner)).await?;
    let authority_verifier = Arc::new(TestVerifier::new());
    let verifier = Arc::new(RevokeAfterCompletedRead {
        authority: Arc::clone(&authority_verifier),
        armed: AtomicBool::new(/*v*/ false),
        completed_process_checks: AtomicUsize::new(/*v*/ 0),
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
    let checkpoint = Arc::new(TestCheckpoint::new(Arc::clone(&authority_verifier)));
    let sender =
        writer.objective_sender(Arc::clone(&checkpoint), Duration::from_secs(/*secs*/ 2))?;
    let original = request();
    sender.retain_before_send(original.clone()).await?;
    assert!(sender.retained_owner_requests().await? == vec![original]);
    let retained = store.recovery_anchor().await?;

    verifier.armed.store(/*val*/ true, Ordering::SeqCst);
    assert!(matches!(
        sender.retained_owner_requests().await,
        Err(ObjectiveSenderError::Writer(
            ProductionWriterError::AuthorityRejected(_)
        ))
    ));
    assert_eq!(verifier.completed_process_checks.load(Ordering::SeqCst), 2);
    assert!(authority_verifier.revoked.load(Ordering::SeqCst));
    assert_eq!(store.recovery_anchor().await?, retained);
    assert_eq!(
        checkpoint
            .seen
            .lock()
            .map_err(|_| std::io::Error::other("checkpoint record lock poisoned"))?
            .len(),
        1
    );
    drop(sender);
    drop(writer);
    store.close().await;
    Ok(())
}
