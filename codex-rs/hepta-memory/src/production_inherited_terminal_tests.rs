//! Public host/dispatcher regression for an inherited occurrence's terminal lease.
//! All writes use the ordinary owners. SQL below is observation-only.

use super::*;
use crate::LocalLeaseOutboxError;
use crate::LocalLeaseState;
use crate::LocalReconcileOutcome;
use crate::ProductionQueuedReceipt;
use crate::ProductionWriterError;
use pretty_assertions::assert_eq;
use sqlx::Connection;
use sqlx::SqliteConnection;
use sqlx::sqlite::SqliteConnectOptions;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use std::time::Duration;

type TestResult<T> = Result<T, Box<dyn std::error::Error>>;
const INHERITED: &str = "operation:inherited-terminal";

struct CountedLostAck {
    inner: LostAckTarget,
    dispatches: AtomicUsize,
    observations: AtomicUsize,
}

impl ProductionOutboxTarget for CountedLostAck {
    fn dispatch<'a>(&'a self, request: ProductionDispatchRequest) -> ProductionDispatchFuture<'a> {
        self.dispatches.fetch_add(1, Ordering::SeqCst);
        self.inner.dispatch(request)
    }
}

impl crate::FinalUseProductionOutboxTarget for CountedLostAck {
    fn destination_id(&self) -> &str {
        COGNITIVE_SOURCE_DESTINATION_V1
    }

    fn observe_terminal<'a>(
        &'a self,
        request: &'a ProductionDispatchRequest,
    ) -> ProductionTerminalObservationFuture<'a> {
        self.observations.fetch_add(1, Ordering::SeqCst);
        crate::FinalUseProductionOutboxTarget::observe_terminal(&self.inner, request)
    }
}

struct Handoff {
    store: CognitiveStore,
    writer: ProductionDurableWriter,
    dispatcher: ProductionFinalUseOutboxDispatcher,
    target: Arc<CountedLostAck>,
    original: ProductionQueuedReceipt,
}

impl Handoff {
    async fn new(temp: &TempDir, label: &str) -> TestResult<Self> {
        let store = store(temp).await;
        let owner = store.owner_agent_id().clone();
        let mut old_authority = production_authority(owner.clone());
        old_authority.lease_expires_at_unix_seconds = unix_seconds() + 5;
        let expiry = old_authority.lease_expires_at_unix_seconds;
        let old = ProductionDurableWriter::open(
            store.clone(),
            old_authority.clone(),
            &AllowVerifier,
            label,
            1,
        )
        .await?;
        let (draft, payload) = source_payload(INHERITED, b"one-real-destination-write");
        let original = old
            .prepare_operation(
                operation(&owner, INHERITED, &payload, &draft, None),
                COGNITIVE_SOURCE_TOPIC_V1,
                &payload,
            )
            .await?;
        let old_head = store
            .inspect_local_lease_head(label)
            .await?
            .head
            .ok_or("old head missing")?;
        drop(old);

        // Use public exact-head recovery and the real deadline, not the
        // in-crate clock override or direct journal inserts.
        let expiring = store
            .reopen_host_bound_lease(
                old_head.clone(),
                old_authority.authority_epoch,
                old_authority.owner_epoch,
                expiry,
            )
            .await?;
        tokio::time::timeout(Duration::from_secs(10), async {
            while unix_seconds() < expiry {
                tokio::time::sleep(Duration::from_millis(10)).await;
            }
        })
        .await?;
        let terminal = expiring.expire_lease().await?;
        assert_eq!(terminal.state, LocalLeaseState::RolledBack);
        assert_eq!(terminal.previous_sha256, old_head.lease_sha256);
        let before_takeover = expiring.snapshot_counts().await?;
        assert_eq!(
            (
                before_takeover.lease_rows,
                before_takeover.event_rows,
                before_takeover.outbox_rows
            ),
            (2, 1, 1)
        );
        drop(expiring);

        let next_authority = ProductionAuthorityLease::from_verified_parts(
            owner.clone(),
            Sha256Digest::for_bytes(b"inherited-terminal-next-grant"),
            old_authority.authority_epoch,
            old_authority.owner_epoch + 1,
            unix_seconds() + 3_600,
            ProductionAuthorityToken::from_verified_bytes(
                b"inherited-terminal-next-token".to_vec(),
            )?,
        )?;
        let writer =
            ProductionDurableWriter::open(store.clone(), next_authority, &AllowVerifier, label, 2)
                .await?;
        let successor_head = store
            .inspect_local_lease_head(label)
            .await?
            .head
            .ok_or("successor head missing")?;
        assert_eq!(successor_head.previous_sha256, terminal.lease_sha256);
        assert_eq!(successor_head.generation, 2);
        let inherited = writer
            .recover_inherited_queued(INHERITED)
            .await?
            .ok_or("original queued occurrence was not inherited")?;
        assert_eq!(inherited.inherited_from_generation, Some(1));
        assert_eq!(inherited.event_id, original.event_id);
        assert_eq!(inherited.outbox_id, original.outbox_id);
        assert_eq!(inherited.payload_sha256, original.payload_sha256);

        let target = Arc::new(CountedLostAck {
            inner: LostAckTarget {
                inner: CognitiveSourceOutboxTarget::new(
                    store.clone(),
                    CognitiveAccess::agent_private(owner),
                )?,
            },
            dispatches: AtomicUsize::new(0),
            observations: AtomicUsize::new(0),
        });
        let issuer = SigningKey::from_bytes(&[94; 32]);
        let dispatcher =
            ProductionFinalUseOutboxDispatcher::attach(final_use(temp, &issuer), target.clone());
        let binding = writer
            .final_use_binding(&inherited, COGNITIVE_SOURCE_DESTINATION_V1)
            .await?;
        let signed = signed_final_use(&issuer, binding.clone(), "inherited-terminal-grant");
        let result = dispatcher
            .dispatch(&writer, &signed, &binding, inherited.clone())
            .await?;
        assert_eq!(result.state, LocalOutcomeState::Indeterminate);
        assert_eq!(target.dispatches.load(Ordering::SeqCst), 1);
        assert!(matches!(
            target.inner.inner.observe_terminal(&result.request).await,
            CognitiveSourceTerminalObservation::Applied { .. }
        ));

        // A consumed inherited occurrence cannot re-enter the target. This is
        // a refusal assertion, not an effect retry or a replacement admission.
        let before_duplicate = store.recovery_anchor().await?;
        assert!(
            dispatcher
                .dispatch(&writer, &signed, &binding, inherited)
                .await
                .is_err()
        );
        assert_eq!(store.recovery_anchor().await?, before_duplicate);
        assert_eq!(target.dispatches.load(Ordering::SeqCst), 1);
        Ok(Self {
            store,
            writer,
            dispatcher,
            target,
            original,
        })
    }

    async fn settle(&self) -> TestResult<()> {
        assert_eq!(self.dispatcher.reconcile(&self.writer, 8).await?, 1);
        assert_eq!(
            self.writer.status(INHERITED).await?,
            LocalOutcomeState::Committed
        );
        assert_eq!(self.target.observations.load(Ordering::SeqCst), 1);
        assert_eq!(self.target.dispatches.load(Ordering::SeqCst), 1);
        let terminal_cut = self.store.recovery_anchor().await?;
        assert_eq!(self.dispatcher.reconcile(&self.writer, 8).await?, 0);
        assert!(
            self.writer
                .recover_inherited_queued(INHERITED)
                .await?
                .is_none()
        );
        // The public single-occurrence reconcile contract rejects an already
        // terminal occurrence; batch observation has the distinct zero-work result.
        assert!(matches!(
            self.writer
                .reconcile(INHERITED, LocalReconcileOutcome::Committed)
                .await,
            Err(ProductionWriterError::Local(
                LocalLeaseOutboxError::IllegalTransition(_)
            ))
        ));
        assert_eq!(self.store.recovery_anchor().await?, terminal_cut);
        self.assert_original_journal().await
    }

    async fn assert_original_journal(&self) -> TestResult<()> {
        let options = SqliteConnectOptions::new()
            .filename(self.store.path())
            .read_only(true);
        let mut reader = SqliteConnection::connect_with(&options).await?;
        let events: Vec<(i64, String)> = sqlx::query_as(
            "SELECT generation, event_kind FROM cognitive_local_events
             WHERE lease_id = ? AND occurrence_key = ? ORDER BY event_sequence",
        )
        .bind(self.writer.lease_id())
        .bind(INHERITED)
        .fetch_all(&mut reader)
        .await?;
        assert_eq!(
            events,
            vec![
                (1, "admitted".to_string()),
                (2, "indeterminate".to_string()),
                (2, "reconcile_committed".to_string()),
            ]
        );
        let outboxes: Vec<(String, String, i64)> = sqlx::query_as(
            "SELECT event_id, outbox_id, generation FROM cognitive_local_outbox
             WHERE lease_id = ? AND occurrence_key = ?",
        )
        .bind(self.writer.lease_id())
        .bind(INHERITED)
        .fetch_all(&mut reader)
        .await?;
        assert_eq!(
            outboxes,
            vec![(
                self.original.event_id.clone(),
                self.original.outbox_id.clone(),
                1
            )]
        );
        let sources: i64 = sqlx::query_scalar("SELECT COUNT(*) FROM source_ledger")
            .fetch_one(&mut reader)
            .await?;
        assert_eq!(
            sources, 1,
            "one destination write; no duplicate external effect"
        );
        reader.close().await?;
        Ok(())
    }

    async fn reopen_terminal(self, temp: &TempDir, expected: LocalLeaseState) -> TestResult<()> {
        let head = self
            .store
            .inspect_local_lease_head(self.writer.lease_id())
            .await?
            .head
            .ok_or("terminal head missing")?;
        assert_eq!(head.state, expected);
        assert_eq!(head.generation, 2);
        assert_eq!(head.lease_sequence, 4);
        self.assert_original_journal().await?;
        let cut = self.store.recovery_anchor().await?;
        let Self {
            store: original_store,
            writer,
            dispatcher,
            target,
            ..
        } = self;
        drop(dispatcher);
        drop(target);
        drop(writer);
        original_store.close().await;
        let reopened = store(temp).await;
        assert_eq!(reopened.recovery_anchor().await?, cut);
        reopened.close().await;
        Ok(())
    }
}

async fn normal_terminal(rollback: bool) -> TestResult<()> {
    let temp = TempDir::new()?;
    let fixture = Handoff::new(&temp, "production:h4:inherited-terminal").await?;
    let active_cut = fixture.store.recovery_anchor().await?;
    let refused = if rollback {
        fixture.writer.rollback_lease().await
    } else {
        fixture.writer.release().await
    };
    assert!(
        refused.is_err(),
        "unknown target outcome must keep the lease active"
    );
    assert_eq!(fixture.store.recovery_anchor().await?, active_cut);
    fixture.settle().await?;
    let result = if rollback {
        fixture.writer.rollback_lease().await
    } else {
        fixture.writer.release().await
    };
    // With the original generation-first filter, this success assertion fails:
    // the g2 indeterminate row is replayed without its retained g1 admission.
    let receipt = result.expect("settled inherited occurrence must allow normal terminalization");
    assert_eq!(receipt.generation, 2);
    assert!(!receipt.external_effect);
    assert_eq!(
        receipt.state,
        if rollback { "rolled_back" } else { "released" }
    );
    assert!(matches!(
        refused,
        Err(ProductionWriterError::Local(
            LocalLeaseOutboxError::IllegalTransition(_)
        ))
    ));
    assert_eq!(fixture.target.dispatches.load(Ordering::SeqCst), 1);
    fixture
        .reopen_terminal(
            &temp,
            if rollback {
                LocalLeaseState::RolledBack
            } else {
                LocalLeaseState::Released
            },
        )
        .await
}

#[tokio::test]
async fn inherited_dispatch_reconciles_then_releases_without_redispatch() -> TestResult<()> {
    normal_terminal(false).await
}

#[tokio::test]
async fn inherited_dispatch_reconciles_then_rolls_back_without_redispatch() -> TestResult<()> {
    normal_terminal(true).await
}

#[tokio::test]
async fn current_replay_finalization_keeps_inherited_history_and_peer_guard() -> TestResult<()> {
    let temp = TempDir::new()?;
    let fixture = Handoff::new(&temp, "production:h4:inherited-replay").await?;
    fixture.settle().await?;
    let missing_cut = fixture.store.recovery_anchor().await?;
    assert_eq!(
        fixture.writer.recover("operation:absent").await?.state,
        "not_admitted"
    );
    assert_eq!(fixture.store.recovery_anchor().await?, missing_cut);

    // These are separate, genuine g2 operations. Neither re-admits INHERITED.
    for key in ["operation:current-replay", "operation:current-peer"] {
        let (draft, payload) = source_payload(key, key.as_bytes());
        fixture
            .writer
            .prepare_operation(
                operation(fixture.store.owner_agent_id(), key, &payload, &draft, None),
                COGNITIVE_SOURCE_TOPIC_V1,
                payload,
            )
            .await?;
    }
    let queued_cut = fixture.store.recovery_anchor().await?;
    assert_eq!(
        fixture
            .writer
            .recover("operation:current-replay")
            .await?
            .state,
        "queued"
    );
    assert_eq!(fixture.store.recovery_anchor().await?, queued_cut);
    fixture
        .writer
        .reject("operation:current-replay", "cancelled before target")
        .await?;

    let blocked_cut = fixture.store.recovery_anchor().await?;
    let blocked = fixture.writer.recover("operation:current-replay").await;
    assert!(
        blocked.is_err(),
        "the separate current queued peer must block finalization"
    );
    assert_eq!(fixture.store.recovery_anchor().await?, blocked_cut);
    fixture
        .writer
        .rollback_occurrence("operation:current-peer", "cancelled before target")
        .await?;
    let receipt = fixture
        .writer
        .recover("operation:current-replay")
        .await
        .expect("finalization must retain the settled inherited peer's original admission");
    assert_eq!(receipt.state, "released_rejected");
    assert!(!receipt.external_effect);
    assert!(matches!(blocked,
        Err(ProductionWriterError::Local(LocalLeaseOutboxError::IllegalTransition(ref reason)))
            if reason.contains("operation:current-peer")));
    assert_eq!(fixture.target.dispatches.load(Ordering::SeqCst), 1);
    fixture
        .reopen_terminal(&temp, LocalLeaseState::Released)
        .await
}
