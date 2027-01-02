//! Real same-pool SQL transactions through the public FinalUse dispatcher.
//! The test-only pause is after staged destination writes, before settlement.

use super::*;
use crate::CognitiveAccess;
use crate::CognitiveSourceOperationV1;
use crate::CognitiveSourceOutboxTarget;
use crate::ProductionDispatchFuture;
use crate::ProductionDispatchRequest;
use crate::ProductionFinalUseOutboxDispatcher;
use crate::ProductionOutboxTarget;
use crate::ProductionQueuedReceipt;
use crate::ProductionTargetEntry;
use crate::production_cognitive_source_target::CognitiveSourceWriteTransaction;
use crate::production_writer::cognitive_entry::BEFORE_COGNITIVE_SETTLEMENT;
use crate::production_writer::cognitive_entry::CognitiveEntryTestPause;
use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseBinding;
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
use std::sync::atomic::AtomicUsize;

struct Entry {
    queued: ProductionQueuedReceipt,
    binding: FinalUseBinding,
    signed: SignedFinalUseGrant,
    final_use: FinalUseAuthority,
    target: Arc<CognitiveSourceOutboxTarget>,
}

async fn prepared(fixture: &ManagedFixture, label: &str) -> Entry {
    let draft = crate::SourceDraft {
        scope: crate::CognitiveScope::AgentPrivate,
        kind: crate::LedgerSourceKind::PersistedToolResult,
        event_key: label.to_string(),
        content: b"managed-cognitive-source".to_vec(),
        observed_at_unix_seconds: 1_900_000_000,
    };
    let payload = CognitiveSourceOperationV1::from_draft(&draft)
        .to_json()
        .unwrap();
    let (scope, workspace) = draft.scope.database_parts();
    assert_eq!(workspace, None);
    let mut scope_bytes = b"hepta.cognitive.source.final-use-scope.v1\0".to_vec();
    scope_bytes.extend_from_slice(&(scope.len() as u32).to_be_bytes());
    scope_bytes.extend_from_slice(scope.as_bytes());
    scope_bytes.push(0);
    let intent = OperationIntentV1::new(
        StableId::new(label).unwrap(),
        StableId::new(fixture.store.owner_agent_id().as_str()).unwrap(),
        StableId::new(crate::COGNITIVE_SOURCE_DESTINATION_V1).unwrap(),
        Digest32::of_bytes(payload.as_bytes()),
        Digest32::of_bytes(&scope_bytes),
        Generation::new(1).unwrap(),
        None,
    )
    .unwrap();
    let queued = fixture
        .writer
        .prepare_operation(intent, crate::COGNITIVE_SOURCE_TOPIC_V1, payload)
        .await
        .unwrap();
    let binding = fixture
        .writer
        .final_use_binding(&queued, crate::COGNITIVE_SOURCE_DESTINATION_V1)
        .await
        .unwrap();
    let target = Arc::new(
        CognitiveSourceOutboxTarget::new(
            fixture.store.clone(),
            CognitiveAccess::agent_private(fixture.store.owner_agent_id().clone()),
        )
        .unwrap(),
    );
    let issuer = SigningKey::from_bytes(&[93; 32]);
    let directory = fixture
        ._temp
        .path()
        .join(format!("internal-final-use-{label}"));
    std::fs::create_dir(&directory).unwrap();
    std::fs::set_permissions(&directory, std::fs::Permissions::from_mode(0o700)).unwrap();
    let final_use = FinalUseAuthority::open_state_dir(
        &directory,
        "internal-entry".to_string(),
        issuer.verifying_key().to_bytes(),
        FinalUseRevocations {
            authority_epoch: 91,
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
        signer_id: "internal-entry".to_string(),
        authority_epoch: 91,
        grant_id: label.to_string(),
        nonce: Sha256::digest(label.as_bytes()).into(),
        binding: binding.clone(),
        not_before_unix_ms: now.saturating_sub(1_000),
        expires_at_unix_ms: now + 30_000,
    };
    let signature = issuer
        .sign(&grant.signing_bytes().unwrap())
        .to_bytes()
        .to_vec();
    Entry {
        queued,
        binding,
        signed: SignedFinalUseGrant { grant, signature },
        final_use,
        target,
    }
}

async fn dispatch(
    writer: &ProductionDurableWriter,
    entry: Entry,
) -> Result<crate::ProductionDispatchReceipt, ProductionWriterError> {
    let dispatcher = ProductionFinalUseOutboxDispatcher::attach(entry.final_use, entry.target);
    tokio::time::timeout(
        Duration::from_secs(5),
        dispatcher.dispatch(writer, &entry.signed, &entry.binding, entry.queued),
    )
    .await
    .expect("internal same-pool dispatch must not acquire a second writer lock")
}

async fn counts(store: &crate::CognitiveStore) -> (i64, i64) {
    let sources = sqlx::query_scalar("SELECT COUNT(*) FROM source_ledger")
        .fetch_one(store.observation_pool())
        .await
        .unwrap();
    let proofs =
        sqlx::query_scalar("SELECT COUNT(*) FROM cognitive_operation_destination_terminal")
            .fetch_one(store.observation_pool())
            .await
            .unwrap();
    (sources, proofs)
}

async fn install_sql(store: &crate::CognitiveStore, statements: &[&'static str]) {
    let mut write = CognitiveSourceWriteTransaction::begin(store).await.unwrap();
    for statement in statements {
        sqlx::query(*statement)
            .execute(write.transaction.connection())
            .await
            .unwrap();
    }
    write.settle(true).await.unwrap();
}

#[tokio::test]
async fn managed_internal_source_commits_under_dirty_without_external_barrier() {
    let fixture = ManagedFixture::new()
        .await
        .expect("managed checkpoint fixture");
    let entry = prepared(&fixture, "internal-commit").await;
    fixture.writer.acknowledge_current().await.unwrap();
    let before = fixture.peer.commands.lock().unwrap().len();
    let result = dispatch(&fixture.writer, entry).await.unwrap();
    assert_eq!(result.state, crate::LocalOutcomeState::Committed);
    assert_eq!(counts(&fixture.store).await, (1, 1));
    assert!(!fixture.store.commit_gate.is_fenced());
    assert_eq!(
        fixture.peer.receipt.lock().unwrap().head.phase,
        CognitiveCheckpointPhase::Dirty
    );
    assert!(
        fixture.peer.commands.lock().unwrap()[before..]
            .iter()
            .all(|command| {
                !matches!(
                    command,
                    CognitiveCheckpointCommand::PreparePublication
                        | CognitiveCheckpointCommand::CommitPublication
                )
            })
    );
}

struct Wrapper {
    inner: Arc<CognitiveSourceOutboxTarget>,
    calls: AtomicUsize,
    delegate_entry: bool,
}
impl ProductionOutboxTarget for Wrapper {
    fn dispatch<'a>(&'a self, request: ProductionDispatchRequest) -> ProductionDispatchFuture<'a> {
        self.calls.fetch_add(1, Ordering::SeqCst);
        Box::pin(async move { self.inner.dispatch(request).await })
    }
}
impl crate::FinalUseProductionOutboxTarget for Wrapper {
    fn destination_id(&self) -> &str {
        crate::COGNITIVE_SOURCE_DESTINATION_V1
    }
    fn protected_entry(&self) -> ProductionTargetEntry<'_> {
        if self.delegate_entry {
            self.inner.protected_entry()
        } else {
            ProductionTargetEntry::unsupported()
        }
    }
}

#[tokio::test]
async fn managed_unknown_target_rejects_before_claim_nonce_or_side_effect() {
    let fixture = ManagedFixture::new()
        .await
        .expect("managed checkpoint fixture");
    let entry = prepared(&fixture, "unknown-target").await;
    let wrapper = Arc::new(Wrapper {
        inner: entry.target.clone(),
        calls: AtomicUsize::new(0),
        delegate_entry: false,
    });
    let dispatcher =
        ProductionFinalUseOutboxDispatcher::attach(entry.final_use.clone(), wrapper.clone());
    let cut = fixture.store.recovery_anchor().await.unwrap();
    assert!(matches!(
        dispatcher.dispatch(&fixture.writer, &entry.signed, &entry.binding, entry.queued.clone()).await,
        Err(ProductionWriterError::Invalid(message))
            if message == "managed dispatch requires a concrete compatible target entry"
    ));
    assert_eq!(wrapper.calls.load(Ordering::SeqCst), 0);
    assert_eq!(counts(&fixture.store).await, (0, 0));
    let claims: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM cognitive_operation_dispatch_claims")
            .fetch_one(fixture.store.observation_pool())
            .await
            .unwrap();
    assert_eq!(claims, 0);
    assert_eq!(
        fixture
            .writer
            .status(&entry.queued.occurrence_key)
            .await
            .unwrap(),
        crate::LocalOutcomeState::Queued
    );
    assert_eq!(fixture.store.recovery_anchor().await.unwrap(), cut);
    // The SAME durable receipt and signed nonce still enter the concrete target.
    assert_eq!(
        dispatch(&fixture.writer, entry).await.unwrap().state,
        crate::LocalOutcomeState::Committed
    );
}

#[tokio::test]
async fn managed_delegated_entry_calls_concrete_adapter_not_wrapper_future() {
    let fixture = ManagedFixture::new()
        .await
        .expect("managed checkpoint fixture");
    let entry = prepared(&fixture, "delegated-entry").await;
    let wrapper = Arc::new(Wrapper {
        inner: entry.target,
        calls: AtomicUsize::new(0),
        delegate_entry: true,
    });
    let dispatcher = ProductionFinalUseOutboxDispatcher::attach(entry.final_use, wrapper.clone());
    let result = tokio::time::timeout(
        Duration::from_secs(5),
        dispatcher.dispatch(&fixture.writer, &entry.signed, &entry.binding, entry.queued),
    )
    .await
    .unwrap()
    .unwrap();
    assert_eq!(result.state, crate::LocalOutcomeState::Committed);
    assert_eq!(wrapper.calls.load(Ordering::SeqCst), 0);
    assert_eq!(counts(&fixture.store).await, (1, 1));
}

#[tokio::test]
async fn managed_internal_target_requires_exact_installed_pool_generation() {
    let fixture = ManagedFixture::new()
        .await
        .expect("managed checkpoint fixture");
    let entry = prepared(&fixture, "wrong-pool-generation").await;
    let mut detached = fixture.store.clone();
    // Deliberately mismatched private fixture: same owner/path/pool, another
    // gate. No public entry adapter may accept path equality as generation proof.
    detached.commit_gate = Default::default();
    assert!(detached.is_same_local_store(&fixture.store));
    let target = Arc::new(
        CognitiveSourceOutboxTarget::new(
            detached,
            CognitiveAccess::agent_private(fixture.store.owner_agent_id().clone()),
        )
        .unwrap(),
    );
    let dispatcher = ProductionFinalUseOutboxDispatcher::attach(entry.final_use.clone(), target);
    assert!(matches!(
        dispatcher
            .dispatch(
                &fixture.writer,
                &entry.signed,
                &entry.binding,
                entry.queued.clone()
            )
            .await,
        Err(ProductionWriterError::Invalid(_))
    ));
    assert_eq!(
        fixture
            .writer
            .status(&entry.queued.occurrence_key)
            .await
            .unwrap(),
        crate::LocalOutcomeState::Queued
    );
    assert_eq!(counts(&fixture.store).await, (0, 0));
    assert_eq!(
        dispatch(&fixture.writer, entry).await.unwrap().state,
        crate::LocalOutcomeState::Committed
    );
}

#[tokio::test]
async fn managed_internal_sql_error_acknowledges_real_rollback_without_replay() {
    let fixture = ManagedFixture::new()
        .await
        .expect("managed checkpoint fixture");
    let entry = prepared(&fixture, "known-sql-rollback").await;
    install_sql(
        &fixture.store,
        &[
            "CREATE TRIGGER reject_internal_source BEFORE INSERT ON source_ledger
         BEGIN SELECT RAISE(ABORT, 'fixture source failure'); END",
        ],
    )
    .await;
    let result = dispatch(&fixture.writer, entry).await.unwrap();
    assert_eq!(result.state, crate::LocalOutcomeState::Indeterminate);
    assert_eq!(counts(&fixture.store).await, (0, 0));
    assert!(!fixture.store.commit_gate.is_fenced());
    fixture
        .writer
        .admit("after-known-rollback", "test", "{}")
        .await
        .unwrap();
    assert_eq!(
        fixture.writer.status("known-sql-rollback").await.unwrap(),
        crate::LocalOutcomeState::Indeterminate
    );
}

#[tokio::test]
async fn managed_internal_commit_error_fences_without_effect_receipt() {
    let fixture = ManagedFixture::new()
        .await
        .expect("managed checkpoint fixture");
    let entry = prepared(&fixture, "unknown-commit").await;
    install_sql(
        &fixture.store,
        &[
            "CREATE TABLE internal_fk_parent(id INTEGER PRIMARY KEY)",
            "CREATE TABLE internal_fk_child(parent_id INTEGER REFERENCES internal_fk_parent(id)
         DEFERRABLE INITIALLY DEFERRED)",
            "CREATE TRIGGER fail_internal_commit AFTER INSERT ON source_ledger
         BEGIN INSERT INTO internal_fk_child VALUES(123); END",
        ],
    )
    .await;
    assert!(matches!(
        dispatch(&fixture.writer, entry).await,
        Err(ProductionWriterError::Durability(_))
    ));
    assert!(fixture.store.commit_gate.is_fenced());
    assert_eq!(counts(&fixture.store).await, (0, 0));
    assert_eq!(
        fixture.writer.status("unknown-commit").await.unwrap(),
        crate::LocalOutcomeState::Indeterminate
    );
    assert!(fixture.store.begin_write_transaction().await.is_err());
}

fn pause() -> Arc<CognitiveEntryTestPause> {
    Arc::new(CognitiveEntryTestPause {
        reached: Notify::new(),
        resume: Notify::new(),
    })
}

#[tokio::test]
async fn managed_internal_cancel_after_staged_rows_fences_and_rolls_back() {
    let fixture = ManagedFixture::new()
        .await
        .expect("managed checkpoint fixture");
    let entry = prepared(&fixture, "cancel-staged").await;
    let pause = pause();
    let writer = fixture.writer.clone();
    let waiting = pause.clone();
    let job = tokio::spawn(
        BEFORE_COGNITIVE_SETTLEMENT.scope(waiting, async move { dispatch(&writer, entry).await }),
    );
    tokio::time::timeout(Duration::from_secs(5), pause.reached.notified())
        .await
        .unwrap();
    assert_eq!(
        counts(&fixture.store).await,
        (0, 0),
        "staged SQL remains invisible"
    );
    let mut competitor = fixture.store.pool.acquire().await.unwrap();
    competitor.close_on_drop();
    sqlx::query("PRAGMA busy_timeout=0")
        .execute(&mut *competitor)
        .await
        .unwrap();
    let locked = sqlx::query("BEGIN IMMEDIATE")
        .execute(&mut *competitor)
        .await
        .unwrap_err();
    assert!(
        matches!(locked, sqlx::Error::Database(ref error) if error.code().as_deref() == Some("5"))
    );
    drop(competitor);
    job.abort();
    assert!(job.await.unwrap_err().is_cancelled());
    assert!(fixture.store.commit_gate.is_fenced());
    assert_eq!(counts(&fixture.store).await, (0, 0));
    assert_eq!(
        fixture.writer.status("cancel-staged").await.unwrap(),
        crate::LocalOutcomeState::Indeterminate
    );
    assert!(fixture.store.begin_write_transaction().await.is_err());
}

#[tokio::test]
async fn managed_internal_revocation_before_commit_rolls_back_without_rejection_proof() {
    let fixture = ManagedFixture::new()
        .await
        .expect("managed checkpoint fixture");
    let entry = prepared(&fixture, "revoke-staged").await;
    let pause = pause();
    let writer = fixture.writer.clone();
    let job = tokio::spawn(
        BEFORE_COGNITIVE_SETTLEMENT
            .scope(pause.clone(), async move { dispatch(&writer, entry).await }),
    );
    tokio::time::timeout(Duration::from_secs(5), pause.reached.notified())
        .await
        .unwrap();
    fixture.peer.verifier.revoked.store(true, Ordering::SeqCst);
    pause.resume.notify_one();
    assert!(matches!(
        job.await.unwrap(),
        Err(ProductionWriterError::AuthorityRejected(_))
    ));
    assert!(
        !fixture.store.commit_gate.is_fenced(),
        "real rollback completed"
    );
    assert_eq!(counts(&fixture.store).await, (0, 0));
    // Revocation keeps the public production observation unavailable. Inspect
    // the fixture's original local journal through its physical read-only path;
    // that test-only fact check neither reinstates authority nor grants entry.
    assert!(matches!(
        fixture.writer.status("revoke-staged").await,
        Err(ProductionWriterError::AuthorityRejected(_))
    ));
    assert_eq!(
        fixture.writer.lease.status("revoke-staged").await.unwrap(),
        crate::LocalOutcomeState::Indeterminate
    );
    let rejection_proofs: i64 =
        sqlx::query_scalar("SELECT COUNT(*) FROM cognitive_operation_pre_boundary_rejections")
            .fetch_one(fixture.store.observation_pool())
            .await
            .unwrap();
    assert_eq!(rejection_proofs, 0);
}

#[tokio::test]
async fn managed_internal_final_use_rejection_rolls_back_before_original_settlement() {
    let fixture = ManagedFixture::new()
        .await
        .expect("managed checkpoint fixture");
    let mut entry = prepared(&fixture, "final-use-rejected").await;
    entry.signed.signature[0] ^= 1;
    assert!(matches!(
        dispatch(&fixture.writer, entry).await,
        Err(ProductionWriterError::FinalUse(_))
    ));
    assert!(!fixture.store.commit_gate.is_fenced());
    assert_eq!(counts(&fixture.store).await, (0, 0));
    assert_eq!(
        fixture.writer.status("final-use-rejected").await.unwrap(),
        crate::LocalOutcomeState::Rejected
    );
    fixture
        .writer
        .admit("after-final-use-rejection", "test", "{}")
        .await
        .unwrap();
}

#[path = "cognitive_checkpoint_final_use_settlement_tests.rs"]
mod final_use_settlement_tests;
