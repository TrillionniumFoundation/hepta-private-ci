//! Controlled adapter entry, with real signed grants and the SQLite owner.
use super::*;
use codex_hepta_matrix_protocol::room_project_idempotency_key;
use codex_hepta_matrix_store::InboxDraft;
use codex_hepta_matrix_store::RoomThreadBindingDraft;
use pretty_assertions::assert_eq;
use tokio::sync::Notify;

async fn prepare_source(store: &MatrixDurableStore) -> TestResult {
    let room = MatrixRoomId::parse(ROOM_ID)?;
    store
        .bind_room_thread(&RoomThreadBindingDraft {
            room_id: room.clone(),
            binding_revision: 1,
            generation: 1,
            project_id: room_project_idempotency_key(store.owner_agent_id(), &room),
            thread_id: Some("thread".to_string()),
            changed_at_ms: 3,
        })
        .await?;
    let source = MatrixEventId::parse("$source-quarantine")?;
    store
        .ingest_inbox(&InboxDraft {
            event_id: source.clone(),
            room_id: room,
            sender: MatrixUserId::parse("@owner:example.test")?,
            event_type: "m.room.message".to_string(),
            payload: b"source input".to_vec(),
            binding_revision: 1,
            generation: 1,
            origin_server_ts_ms: 4,
            received_at_ms: 4,
        })
        .await?;
    store
        .begin_inbox_dispatch(&source, /*begun_at_ms*/ 5)
        .await?;
    Ok(())
}

fn decision(
    expected: Option<&str>,
    next: &str,
    mutation: MatrixSyncMutationV2,
) -> MatrixSyncDecisionV2 {
    MatrixSyncDecisionV2::Commit {
        batch: MatrixSyncBatchV2 {
            schema_version: 2,
            operation_id: format!("scope-{next}"),
            checkpoint_revision: 1,
            checkpoint_generation: 1,
            expected_next_batch: expected.map(str::to_owned),
            next_batch: next.to_string(),
            observed_at_ms: mutation.received_at_ms,
            mutations: vec![mutation],
        },
    }
}

async fn quarantine(store: &MatrixDurableStore) -> TestResult {
    let now = now_ms()?;
    let redaction = MatrixSyncMutationV2 {
        source_event_id: MatrixEventId::parse("$source-redacted")?,
        room_id: MatrixRoomId::parse(ROOM_ID)?,
        sender: MatrixUserId::parse(AGENT_USER_ID)?,
        transaction_id: None,
        binding_revision: 1,
        generation: 1,
        origin_server_ts_ms: now,
        received_at_ms: now,
        body: MatrixSyncMutationBodyV2::Redaction {
            target_event_id: MatrixEventId::parse("$source-quarantine")?,
        },
    };
    assert!(matches!(
        store
            .apply_sync_decision_v2(&decision(/*expected*/ None, "quarantined", redaction,))
            .await?,
        MatrixSyncResultV2::Committed { .. }
    ));
    Ok(())
}

struct PausedAuthorizer {
    inner: Authorizer,
    ready: Notify,
    resume: Notify,
}

impl MatrixOutboundAuthorizer for PausedAuthorizer {
    fn authority(&self) -> &FinalUseAuthority {
        self.inner.authority()
    }

    fn signed_grant<'a>(&'a self, request: &'a MatrixFinalUseRequest) -> MatrixGrantFuture<'a> {
        Box::pin(async move {
            let grant = self.inner.signed_grant(request).await?;
            self.ready.notify_one();
            self.resume.notified().await;
            Ok(grant)
        })
    }

    fn refresh_revocations(&self) -> Result<(), MatrixAuthorityError> {
        self.inner.refresh_revocations()
    }
}

struct PausedTransport {
    inner: Transport,
    entered: Notify,
    resume: Notify,
}

impl MatrixOutboundTransport for PausedTransport {
    fn identity(&self) -> Result<MatrixOutboundIdentity, MatrixTransportError> {
        self.inner.identity()
    }

    fn send<'a>(
        &'a self,
        record: &'a OutboxRecord,
        seal: MatrixRawSendSeal,
    ) -> MatrixSendFuture<'a> {
        Box::pin(async move {
            self.entered.notify_one();
            self.resume.notified().await;
            self.inner.send(record, seal).await
        })
    }
}

#[tokio::test]
async fn quarantine_after_claim_before_authorization_never_enters_adapter() -> TestResult {
    let (_temp, store, ids) = fixture(/*count*/ 1).await?;
    prepare_source(&store).await?;
    let authorizer = PausedAuthorizer {
        inner: Authorizer::new()?,
        ready: Notify::new(),
        resume: Notify::new(),
    };
    let transport = Transport::new();
    let configuration = config();
    let cancel = CancellationToken::new();
    let at_ms = now_ms()?;
    let (sent, fenced) = tokio::time::timeout(Duration::from_secs(5), async {
        tokio::join!(
            dispatch_outbox_once(
                &store,
                &transport,
                &authorizer,
                &configuration,
                &cancel,
                at_ms
            ),
            async {
                authorizer.ready.notified().await;
                let result = quarantine(&store).await;
                authorizer.resume.notify_one();
                result
            },
        )
    })
    .await?;
    fenced?;
    assert_eq!(
        sent,
        Err(codex_hepta_matrix_sdk::OutboxDispatchError::Store)
    );
    assert_eq!(transport.polls.load(Ordering::SeqCst), 0);
    assert!(
        store
            .claim_outbox_fenced(now_ms()?, /*lease_ms*/ 5_000, /*limit*/ 1)
            .await?
            .is_empty()
    );
    let dispatch = store
        .dispatch_for_txn(&ids[0])
        .await?
        .ok_or("retained dispatch")?;
    assert_eq!(dispatch.attempts, 1);
    assert!(!dispatch.state.is_terminal());
    store.close().await;
    Ok(())
}

#[tokio::test]
async fn quarantine_after_authorized_poll_preserves_late_acceptance_and_sync_settlement()
-> TestResult {
    let (temp, store, ids) = fixture(/*count*/ 1).await?;
    prepare_source(&store).await?;
    let authorizer = Authorizer::new()?;
    let transport = PausedTransport {
        inner: Transport::new(),
        entered: Notify::new(),
        resume: Notify::new(),
    };
    let configuration = config();
    let cancel = CancellationToken::new();
    let at_ms = now_ms()?;
    let (sent, fenced) = tokio::time::timeout(Duration::from_secs(5), async {
        tokio::join!(
            dispatch_outbox_once(
                &store,
                &transport,
                &authorizer,
                &configuration,
                &cancel,
                at_ms
            ),
            async {
                transport.entered.notified().await;
                // This writer must complete while the transport is Pending.
                // Holding the entry reservation across network waits deadlocks
                // this test until its unchanged five-second lease expires.
                let result = quarantine(&store).await;
                transport.resume.notify_one();
                result
            },
        )
    })
    .await?;
    fenced?;
    let stats = sent?;
    assert_eq!(
        (stats.transport_accepted, stats.sent, stats.indeterminate),
        (1, 0, 1)
    );
    assert_eq!(transport.inner.polls.load(Ordering::SeqCst), 1);
    let accepted = store
        .dispatch_for_txn(&ids[0])
        .await?
        .ok_or("accepted dispatch")?;
    assert_eq!(accepted.state, MatrixDispatchState::Accepted);
    assert!(store.pending_outbox(/*limit*/ 10).await?.is_empty());
    let now = now_ms()?;
    let echo = MatrixSyncMutationV2 {
        source_event_id: MatrixEventId::parse(ACCEPTED_EVENT_ID)?,
        room_id: MatrixRoomId::parse(ROOM_ID)?,
        sender: MatrixUserId::parse(AGENT_USER_ID)?,
        transaction_id: Some(ids[0].clone()),
        binding_revision: 1,
        generation: 1,
        origin_server_ts_ms: now,
        received_at_ms: now,
        body: MatrixSyncMutationBodyV2::Timeline {
            event_type: "m.room.message".to_string(),
            payload: b"observed output".to_vec(),
        },
    };
    assert!(matches!(
        store
            .apply_sync_decision_v2(&decision(Some("quarantined"), "settled", echo,))
            .await?,
        MatrixSyncResultV2::Committed { .. }
    ));
    let settled = store
        .dispatch_for_txn(&ids[0])
        .await?
        .ok_or("settled dispatch")?;
    assert_eq!(settled.state, MatrixDispatchState::Succeeded);
    assert_eq!(settled.attempts, accepted.attempts);
    store.close().await;
    let reopened =
        MatrixDurableStore::open(&layout(&temp)?, MatrixDurableConfig::default()).await?;
    assert_eq!(reopened.dispatch_for_txn(&ids[0]).await?, Some(settled));
    assert_eq!(reopened.redaction_quarantines(/*limit*/ 10).await?.len(), 1);
    assert!(
        reopened
            .claim_outbox_fenced(now_ms()?, /*lease_ms*/ 5_000, /*limit*/ 1)
            .await?
            .is_empty()
    );
    reopened.close().await;
    Ok(())
}
