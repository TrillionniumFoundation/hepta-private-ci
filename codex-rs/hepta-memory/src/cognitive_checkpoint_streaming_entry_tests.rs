//! Uses the original managed SQLite fixture and its explicit protocol peer.
//! These are owner/transaction lifecycle checks, not a live provider qualification.
use super::*;
use crate::ProductionDispatchRequest;
use crate::ProductionEffectEntry;
use crate::ProductionEffectObservation;
use crate::ProductionEntryCurrentness;
use crate::ProductionTargetOutcome;
use crate::ProductionWriterError;
use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_contracts::FinalUseError;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_operations::OperationIntentV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use std::collections::BTreeSet;
use std::os::unix::fs::PermissionsExt;

struct StreamingFixtureEntry {
    entry: ProductionEffectEntry,
    observation: ProductionEffectObservation,
    final_use: FinalUseAuthority,
    operation_id: String,
}
struct EntryGate;
impl ProductionEntryCurrentness for EntryGate {
    fn enter(
        &self,
        _request: &ProductionDispatchRequest,
        enter: &mut dyn FnMut() -> Result<(), ProductionWriterError>,
    ) -> Result<Box<dyn Send>, ProductionWriterError> {
        enter()?;
        Ok(Box::new(()))
    }
}
async fn prepare_streaming_entry(fixture: &ManagedFixture) -> StreamingFixtureEntry {
    let operation_id = "operation:managed-streaming".to_owned();
    let payload = r#"{"fixture":"original streamed body"}"#;
    let destination = "destination:managed-streaming";
    let intent = OperationIntentV1::new(
        StableId::new(operation_id.clone()).unwrap(),
        StableId::new(fixture.writer.owner_agent_id().as_str()).unwrap(),
        StableId::new(destination).unwrap(),
        Digest32::of_bytes(payload.as_bytes()),
        Digest32::of_bytes(b"original managed streaming fixture scope"),
        Generation::new(1).unwrap(),
        /*expected_predecessor*/ None,
    )
    .unwrap();
    let queued = fixture
        .writer
        .prepare_operation(intent, "native.model", payload)
        .await
        .unwrap();
    let binding: FinalUseBinding = fixture
        .writer
        .final_use_binding(&queued, destination)
        .await
        .unwrap();
    let directory = fixture._temp.path().join("streaming-final-use");
    std::fs::create_dir(&directory).unwrap();
    std::fs::set_permissions(&directory, std::fs::Permissions::from_mode(/*mode*/ 0o700)).unwrap();
    let issuer = SigningKey::from_bytes(&[97; 32]);
    let final_use = FinalUseAuthority::open_state_dir(
        &directory,
        "streaming-fixture-issuer".to_owned(),
        issuer.verifying_key().to_bytes(),
        FinalUseRevocations {
            authority_epoch: 9,
            revision: 1,
            revoked_grant_ids: BTreeSet::new(),
        },
    )
    .unwrap();
    let now = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .unwrap()
        .as_millis() as u64;
    let grant = FinalUseGrant {
        schema_version: 1,
        signer_id: "streaming-fixture-issuer".to_owned(),
        authority_epoch: 9,
        grant_id: "streaming-fixture-grant".to_owned(),
        nonce: [98; 32],
        binding: binding.clone(),
        not_before_unix_ms: now.saturating_sub(1000),
        expires_at_unix_ms: now + 30_000,
    };
    let signature = issuer
        .sign(&grant.signing_bytes().unwrap())
        .to_bytes()
        .to_vec();
    let signed = SignedFinalUseGrant { grant, signature };
    let (entry, observation) = fixture
        .writer
        .begin_effect_entry(&final_use, &signed, &binding, destination, queued)
        .await
        .unwrap();
    StreamingFixtureEntry {
        entry,
        observation,
        final_use,
        operation_id,
    }
}
fn revoked_streaming_grant() -> FinalUseRevocations {
    FinalUseRevocations {
        authority_epoch: 9,
        revision: 2,
        revoked_grant_ids: BTreeSet::from(["streaming-fixture-grant".to_owned()]),
    }
}

#[tokio::test]
async fn streaming_cut_and_active_guard_survive_headers_and_real_read_observation() {
    let fixture = ManagedFixture::new().await.unwrap();
    let StreamingFixtureEntry {
        entry,
        observation,
        final_use,
        operation_id,
    } = prepare_streaming_entry(&fixture).await;
    let mut competitor = fixture.store.pool.acquire().await.unwrap();
    competitor.close_on_drop();
    sqlx::query("PRAGMA busy_timeout=0")
        .execute(&mut *competitor)
        .await
        .unwrap();
    let mut ready = entry.revalidate().await.unwrap();
    let entered = ready.enter(&EntryGate).unwrap();
    assert!(observation.started());
    drop(entered);
    let acknowledged = fixture.peer.receipt.lock().unwrap().clone();
    assert_eq!(acknowledged.head.phase, CognitiveCheckpointPhase::Current);
    let commands_before = fixture.peer.commands.lock().unwrap().clone();
    fixture
        .writer
        .verify_current_observation_authority()
        .await
        .unwrap();
    let checkpoint_permit = fixture
        .writer
        .acquire_current_observation_lease()
        .await
        .unwrap();
    drop(checkpoint_permit);
    assert_eq!(*fixture.peer.commands.lock().unwrap(), commands_before);
    let mut snapshot = fixture.store.observation_pool().begin().await.unwrap();
    let cut = crate::cognitive_store::capture_recovery_anchor(
        &mut snapshot,
        fixture.writer.owner_agent_id(),
    )
    .await
    .unwrap();
    snapshot.rollback().await.unwrap();
    assert_eq!(cut, acknowledged.head.last_current);
    let error = sqlx::query("BEGIN IMMEDIATE")
        .execute(&mut *competitor)
        .await
        .unwrap_err();
    assert_eq!(
        error.as_database_error().unwrap().code().as_deref(),
        Some("5")
    );
    assert_eq!(
        final_use.update_revocations(revoked_streaming_grant()),
        Err(FinalUseError::DispatchInProgress)
    );

    let completion = ready.complete_entry_boundary().await.unwrap();
    sqlx::query("BEGIN IMMEDIATE")
        .execute(&mut *competitor)
        .await
        .unwrap();
    sqlx::query("ROLLBACK")
        .execute(&mut *competitor)
        .await
        .unwrap();
    assert_eq!(
        final_use.update_revocations(revoked_streaming_grant()),
        Err(FinalUseError::DispatchInProgress)
    );
    let receipt = fixture
        .writer
        .settle_effect_entry_with_completion(
            observation,
            ProductionTargetOutcome::Committed {
                receipt: "fixture complete original stream terminal".to_owned(),
            },
            completion,
        )
        .await
        .unwrap();
    assert_eq!(receipt.state, crate::LocalOutcomeState::Committed);
    assert_eq!(receipt.request.occurrence_key, operation_id);
    assert_eq!(
        final_use.update_revocations(revoked_streaming_grant()),
        Ok(())
    );
    assert!(!fixture.store.commit_gate.is_fenced());
}

#[tokio::test]
async fn dropping_incomplete_stream_fences_its_cut_and_retains_original_indeterminate() {
    let fixture = ManagedFixture::new().await.unwrap();
    let StreamingFixtureEntry {
        entry,
        observation,
        final_use,
        operation_id,
    } = prepare_streaming_entry(&fixture).await;
    let mut ready = entry.revalidate().await.unwrap();
    drop(ready.enter(&EntryGate).unwrap());
    assert!(observation.started());
    assert_eq!(
        final_use.update_revocations(revoked_streaming_grant()),
        Err(FinalUseError::DispatchInProgress)
    );
    drop(ready);
    assert!(fixture.store.commit_gate.is_fenced());
    assert!(matches!(
        fixture.writer.verify_current_observation_authority().await,
        Err(ProductionWriterError::CheckpointFenced),
    ));
    assert_eq!(
        fixture.writer.status(&operation_id).await.unwrap(),
        crate::LocalOutcomeState::Indeterminate
    );
    let (state, terminals): (String, i64) = sqlx::query_as(
        "SELECT (SELECT claim_state FROM cognitive_operation_dispatch_claims WHERE operation_id = ?1 ORDER BY claim_sequence DESC LIMIT 1),
                (SELECT COUNT(*) FROM cognitive_local_events WHERE occurrence_key = ?1 AND event_kind IN ('reconcile_committed', 'reconcile_rejected'))",
    ).bind(&operation_id).fetch_one(fixture.store.observation_pool()).await.unwrap();
    assert_eq!((state.as_str(), terminals), ("entered", 0));
    assert_eq!(
        final_use.update_revocations(revoked_streaming_grant()),
        Ok(())
    );
}

#[tokio::test]
async fn cancelled_settlement_waiter_does_not_drop_streaming_active_or_owner_guards() {
    let fixture = ManagedFixture::new().await.unwrap();
    let StreamingFixtureEntry {
        entry,
        observation,
        final_use,
        operation_id,
    } = prepare_streaming_entry(&fixture).await;
    let mut ready = entry.revalidate().await.unwrap();
    drop(ready.enter(&EntryGate).unwrap());
    let completion = ready.complete_entry_boundary().await.unwrap();
    fixture.peer.hold_dirty_reply.store(true, Ordering::SeqCst);
    let writer = fixture.writer.clone();
    let waiter = tokio::spawn(async move {
        writer
            .settle_effect_entry_with_completion(
                observation,
                ProductionTargetOutcome::Committed {
                    receipt: "fixture complete original terminal owned by settlement".to_owned(),
                },
                completion,
            )
            .await
    });
    tokio::time::timeout(
        Duration::from_secs(2),
        fixture.peer.dirty_reply_waiting.notified(),
    )
    .await
    .unwrap();
    waiter.abort();
    assert!(waiter.await.unwrap_err().is_cancelled());
    assert_eq!(
        final_use.update_revocations(revoked_streaming_grant()),
        Err(FinalUseError::DispatchInProgress)
    );
    fixture.peer.hold_dirty_reply.store(false, Ordering::SeqCst);
    fixture.peer.release_dirty_reply.notify_one();
    tokio::time::timeout(Duration::from_secs(2), async {
        loop {
            let state: String = sqlx::query_scalar(
                "SELECT claim_state FROM cognitive_operation_dispatch_claims WHERE operation_id = ? ORDER BY claim_sequence DESC LIMIT 1",
            ).bind(&operation_id).fetch_one(fixture.store.observation_pool()).await.unwrap();
            if state == "settled" {
                match final_use.update_revocations(revoked_streaming_grant()) {
                    Ok(()) => break,
                    Err(FinalUseError::DispatchInProgress) => {}
                    Err(error) => panic!("unexpected final-use state: {error}"),
                }
            }
            tokio::task::yield_now().await;
        }
    }).await.expect("the original owned settlement survives its cancelled waiter");
    assert_eq!(
        fixture.writer.status(&operation_id).await.unwrap(),
        crate::LocalOutcomeState::Committed
    );
    let (count, payload): (i64, String) = sqlx::query_as(
        "SELECT COUNT(*), MIN(payload_json) FROM cognitive_local_events WHERE occurrence_key = ? AND event_kind = 'reconcile_committed'",
    ).bind(&operation_id).fetch_one(fixture.store.observation_pool()).await.unwrap();
    assert_eq!(
        (count, payload.as_str()),
        (1, "fixture complete original terminal owned by settlement")
    );
    assert!(!fixture.store.commit_gate.is_fenced());
}

struct CompletionRollbackPause {
    started: Arc<tokio::sync::Notify>,
    released: Arc<(std::sync::Mutex<bool>, std::sync::Condvar)>,
    exceeded_original_wait: Arc<std::sync::atomic::AtomicBool>,
}
impl CompletionRollbackPause {
    fn new() -> Self {
        Self {
            started: Arc::new(tokio::sync::Notify::new()),
            released: Arc::new((std::sync::Mutex::new(false), std::sync::Condvar::new())),
            exceeded_original_wait: Arc::new(std::sync::atomic::AtomicBool::new(false)),
        }
    }
    fn release(&self) {
        let (released, changed) = &*self.released;
        *released.lock().unwrap() = true;
        changed.notify_all();
    }
    fn callback(&self) -> impl FnMut() -> bool + Send + 'static {
        let started = Arc::clone(&self.started);
        let released = Arc::clone(&self.released);
        let timed_out = Arc::clone(&self.exceeded_original_wait);
        let mut first = true;
        move || {
            if first {
                first = false;
                started.notify_one();
                let (lock, changed) = &*released;
                let (state, timeout) = changed
                    .wait_timeout_while(
                        lock.lock().unwrap(),
                        Duration::from_secs(/*secs*/ 2),
                        |released| !*released,
                    )
                    .unwrap();
                if timeout.timed_out() && !*state {
                    timed_out.store(true, Ordering::SeqCst);
                }
            }
            // Use the real driver's progress hook without interrupting or
            // changing the actual SQL ROLLBACK result.
            true
        }
    }
}
impl Drop for CompletionRollbackPause {
    fn drop(&mut self) {
        self.release();
    }
}

#[tokio::test]
async fn cancelled_boundary_waiter_keeps_owned_guards_until_real_sqlite_rollback_ack() {
    let fixture = ManagedFixture::new().await.unwrap();
    let StreamingFixtureEntry {
        entry,
        observation,
        final_use,
        operation_id,
    } = prepare_streaming_entry(&fixture).await;
    let mut competitor = fixture.store.pool.acquire().await.unwrap();
    competitor.close_on_drop();
    sqlx::query("PRAGMA busy_timeout=0")
        .execute(&mut *competitor)
        .await
        .unwrap();
    let mut ready = entry.revalidate().await.unwrap();
    drop(ready.enter(&EntryGate).unwrap());
    let pause = CompletionRollbackPause::new();
    ready
        .install_completion_progress_for_test(pause.callback())
        .await
        .unwrap();
    let waiter = tokio::spawn(async move {
        let completion = ready.complete_entry_boundary().await?;
        // No settlement is authorized by this transport boundary alone.
        drop(completion);
        Ok::<(), ProductionWriterError>(())
    });
    tokio::time::timeout(Duration::from_secs(/*secs*/ 2), pause.started.notified())
        .await
        .expect("the actual SQLite ROLLBACK entered its driver hook");
    waiter.abort();
    assert!(waiter.await.unwrap_err().is_cancelled());
    assert_eq!(
        final_use.update_revocations(revoked_streaming_grant()),
        Err(FinalUseError::DispatchInProgress)
    );
    assert_eq!(
        fixture.writer.status(&operation_id).await.unwrap(),
        crate::LocalOutcomeState::Indeterminate
    );
    let error = sqlx::query("BEGIN IMMEDIATE")
        .execute(&mut *competitor)
        .await
        .unwrap_err();
    assert_eq!(
        error.as_database_error().unwrap().code().as_deref(),
        Some("5")
    );
    pause.release();
    tokio::time::timeout(Duration::from_secs(/*secs*/ 2), async {
        loop {
            match final_use.update_revocations(revoked_streaming_grant()) {
                Ok(()) => break,
                Err(FinalUseError::DispatchInProgress) => tokio::task::yield_now().await,
                Err(error) => panic!("unexpected original active-effect state: {error}"),
            }
        }
    })
    .await
    .expect("the owned completion outlives its cancelled waiter");
    assert!(!pause.exceeded_original_wait.load(Ordering::SeqCst));
    sqlx::query("BEGIN IMMEDIATE")
        .execute(&mut *competitor)
        .await
        .unwrap();
    sqlx::query("ROLLBACK")
        .execute(&mut *competitor)
        .await
        .unwrap();
    assert!(!fixture.store.commit_gate.is_fenced());
    assert!(observation.started());
    let terminals: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM cognitive_local_events WHERE occurrence_key = ? AND event_kind IN ('reconcile_committed', 'reconcile_rejected')",
    ).bind(&operation_id).fetch_one(fixture.store.observation_pool()).await.unwrap();
    assert_eq!(terminals, 0);
}

#[tokio::test]
async fn completing_unentered_ready_refuses_and_fences_the_original_cut() {
    let fixture = ManagedFixture::new().await.unwrap();
    let StreamingFixtureEntry {
        entry,
        observation,
        final_use,
        operation_id,
    } = prepare_streaming_entry(&fixture).await;
    let ready = entry.revalidate().await.unwrap();
    assert!(matches!(
        ready.complete_entry_boundary().await,
        Err(ProductionWriterError::StaleReceipt)
    ));
    assert!(!observation.started());
    assert!(fixture.store.commit_gate.is_fenced());
    assert_eq!(final_use.capacity().unwrap().used_nonces, 0);
    assert_eq!(
        fixture.writer.status(&operation_id).await.unwrap(),
        crate::LocalOutcomeState::Indeterminate
    );
    let state: String = sqlx::query_scalar(
        "SELECT claim_state FROM cognitive_operation_dispatch_claims WHERE operation_id = ? ORDER BY claim_sequence DESC LIMIT 1",
    ).bind(&operation_id).fetch_one(fixture.store.observation_pool()).await.unwrap();
    assert_eq!(state, "entered");
}

#[tokio::test]
async fn failed_boundary_rollback_fences_and_closes_before_releasing_original_guards() {
    let fixture = ManagedFixture::new().await.unwrap();
    let StreamingFixtureEntry {
        entry,
        observation,
        final_use,
        operation_id,
    } = prepare_streaming_entry(&fixture).await;
    let mut competitor = fixture.store.pool.acquire().await.unwrap();
    competitor.close_on_drop();
    sqlx::query("PRAGMA busy_timeout=0")
        .execute(&mut *competitor)
        .await
        .unwrap();
    let mut ready = entry.revalidate().await.unwrap();
    drop(ready.enter(&EntryGate).unwrap());
    let interrupted = Arc::new(std::sync::atomic::AtomicBool::new(false));
    let actual = Arc::clone(&interrupted);
    ready
        .install_completion_progress_for_test(move || {
            // Refuse one real SQLite VM progress step during the real rollback.
            // Subsequent cleanup may proceed, but the failed rollback stays failed.
            actual.swap(true, Ordering::SeqCst)
        })
        .await
        .unwrap();
    let result = ready.complete_entry_boundary().await;
    assert!(matches!(result, Err(ProductionWriterError::Durability(_))));
    assert!(interrupted.load(Ordering::SeqCst));
    assert!(fixture.store.commit_gate.is_fenced());
    assert_eq!(
        final_use.update_revocations(revoked_streaming_grant()),
        Ok(())
    );
    assert_eq!(
        fixture.writer.status(&operation_id).await.unwrap(),
        crate::LocalOutcomeState::Indeterminate
    );
    sqlx::query("BEGIN IMMEDIATE")
        .execute(&mut *competitor)
        .await
        .unwrap();
    sqlx::query("ROLLBACK")
        .execute(&mut *competitor)
        .await
        .unwrap();
    assert!(observation.started());
    let terminals: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM cognitive_local_events WHERE occurrence_key = ? AND event_kind IN ('reconcile_committed', 'reconcile_rejected')",
    ).bind(&operation_id).fetch_one(fixture.store.observation_pool()).await.unwrap();
    assert_eq!(terminals, 0);
}
