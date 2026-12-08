//! Durable equivalents of the historical in-memory send observer contracts.
//!
//! These tests use the actual SQLite owner and authored sync observations.
//! They do not contact a homeserver or manufacture an entered-use token:
//! observed fixture sends must remain explicitly unqualified.

use std::error::Error;
use std::fs;

use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_matrix_protocol::MatrixEventId;
use codex_hepta_matrix_protocol::MatrixRoomId;
use codex_hepta_matrix_protocol::MatrixSyncBatchV2;
use codex_hepta_matrix_protocol::MatrixSyncDecisionV2;
use codex_hepta_matrix_protocol::MatrixSyncMutationBodyV2;
use codex_hepta_matrix_protocol::MatrixSyncMutationV2;
use codex_hepta_matrix_protocol::MatrixUserId;
use codex_hepta_matrix_protocol::outbox_id;
use codex_hepta_matrix_protocol::transaction_id;
use codex_hepta_matrix_store::MatrixDispatchAuthority;
use codex_hepta_matrix_store::MatrixDispatchRecord;
use codex_hepta_matrix_store::MatrixDispatchState;
use codex_hepta_matrix_store::MatrixDurableConfig;
use codex_hepta_matrix_store::MatrixDurableError;
use codex_hepta_matrix_store::MatrixDurableStore;
use codex_hepta_matrix_store::OutboxDisposition;
use codex_hepta_matrix_store::OutboxDraft;
use codex_hepta_matrix_store::OutboxKind;
use codex_hepta_matrix_store::OutboxRecord;
use codex_hepta_matrix_store::OutboxState;
use codex_hepta_matrix_store::RoomBindingDraft;
use codex_hepta_paths::HeptaAgentLayout;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;
use tempfile::TempDir;

type TestResult<T = ()> = Result<T, Box<dyn Error>>;

const AGENT_USER: &str = "@agent:example.test";

struct Fixture {
    _temp: TempDir,
    layout: HeptaAgentLayout,
    store: MatrixDurableStore,
    draft: OutboxDraft,
    claim: OutboxRecord,
}

impl Fixture {
    async fn new() -> TestResult<Self> {
        let temp = TempDir::new()?;
        let root = temp.path().join("fleet");
        fs::create_dir_all(&root)?;
        let agent = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?;
        let layout = HeptaFleetRoot::parse(root.canonicalize()?)?
            .layout()
            .agent(&agent);
        let store = MatrixDurableStore::open(&layout, MatrixDurableConfig::default()).await?;
        let room = MatrixRoomId::parse("!observer:example.test")?;
        store
            .bind_room(&RoomBindingDraft {
                room_id: room.clone(),
                agent_user_id: MatrixUserId::parse(AGENT_USER)?,
                expected_revision: None,
                generation: 1,
                changed_at_ms: 1,
            })
            .await?;
        let logical = outbox_id(&agent, &room, "thread", "turn", "item", "final");
        let draft = OutboxDraft {
            txn_id: transaction_id(&logical, /*revision*/ 1)?,
            logical_outbox_id: logical,
            revision: 1,
            room_id: room,
            kind: OutboxKind::Final,
            payload: b"complete outbound payload".to_vec(),
            binding_revision: 1,
            generation: 1,
            created_at_ms: 2,
        };
        assert!(matches!(
            store.enqueue_outbox(&draft).await?,
            OutboxDisposition::Enqueued(_)
        ));
        let claim = store
            .claim_outbox(/*now_ms*/ 10, /*lease_ms*/ 100, /*limit*/ 1)
            .await?
            .pop()
            .ok_or("outbox claim missing")?;
        Ok(Self {
            _temp: temp,
            layout,
            store,
            draft,
            claim,
        })
    }

    async fn reopen(&mut self) -> TestResult {
        self.store.close().await;
        self.store =
            MatrixDurableStore::open(&self.layout, MatrixDurableConfig::default()).await?;
        Ok(())
    }

    async fn dispatch(&self) -> TestResult<MatrixDispatchRecord> {
        self.store
            .dispatch_for_txn(&self.draft.txn_id)
            .await?
            .ok_or_else(|| "dispatch disappeared".into())
    }

    fn timeline(&self, event: &str, at_ms: u64) -> TestResult<MatrixSyncMutationV2> {
        Ok(MatrixSyncMutationV2 {
            source_event_id: MatrixEventId::parse(event)?,
            room_id: self.draft.room_id.clone(),
            sender: MatrixUserId::parse(AGENT_USER)?,
            transaction_id: Some(self.draft.txn_id.clone()),
            binding_revision: 1,
            generation: 1,
            origin_server_ts_ms: at_ms,
            received_at_ms: at_ms + 1,
            body: MatrixSyncMutationBodyV2::Timeline {
                event_type: "m.room.message".to_string(),
                payload: b"authored outbound echo".to_vec(),
            },
        })
    }

    fn redaction(&self, event: &str, at_ms: u64) -> TestResult<MatrixSyncMutationV2> {
        Ok(MatrixSyncMutationV2 {
            source_event_id: MatrixEventId::parse(event)?,
            room_id: self.draft.room_id.clone(),
            sender: MatrixUserId::parse("@moderator:example.test")?,
            transaction_id: None,
            binding_revision: 1,
            generation: 1,
            origin_server_ts_ms: at_ms,
            received_at_ms: at_ms + 1,
            body: MatrixSyncMutationBodyV2::Redaction {
                target_event_id: MatrixEventId::parse("$sent")?,
            },
        })
    }

    async fn observe_terminal(&self) -> TestResult<MatrixDispatchRecord> {
        self.store
            .prepare_outbox_dispatch(&self.claim, /*now_ms*/ 11)
            .await?;
        self.store
            .apply_sync_decision_v2(&decision(
                /*expected*/ None,
                "s1",
                /*observed_at_ms*/ 21,
                self.timeline("$sent", /*at_ms*/ 20)?,
            ))
            .await?;
        let terminal = self.dispatch().await?;
        assert_eq!(terminal.state, MatrixDispatchState::ObservedUnqualified);
        assert!(terminal.send_observation_digest.is_some());
        assert!(terminal.redaction_observation_digest.is_none());
        Ok(terminal)
    }
}

fn decision(
    expected: Option<&str>,
    next: &str,
    observed_at_ms: u64,
    mutation: MatrixSyncMutationV2,
) -> MatrixSyncDecisionV2 {
    MatrixSyncDecisionV2::Commit {
        batch: MatrixSyncBatchV2 {
            schema_version: 2,
            operation_id: format!("observer-commit-{next}"),
            checkpoint_revision: 1,
            checkpoint_generation: 1,
            expected_next_batch: expected.map(ToOwned::to_owned),
            next_batch: next.to_string(),
            observed_at_ms,
            mutations: vec![mutation],
        },
    }
}

#[tokio::test]
async fn lost_ack_reconciles_after_reopen_without_changing_transaction() -> TestResult {
    let mut fixture = Fixture::new().await?;
    let original_txn = fixture.claim.stable_txn_id.clone();
    fixture
        .store
        .prepare_outbox_dispatch(&fixture.claim, /*now_ms*/ 11)
        .await?;
    fixture
        .store
        .record_outbox_transport_indeterminate(
            &original_txn,
            fixture.claim.attempts,
            /*now_ms*/ 12,
        )
        .await?;
    fixture
        .store
        .mark_outbox_retry(
            &original_txn,
            fixture.claim.attempts,
            /*now_ms*/ 13,
            /*next_attempt_at_ms*/ 20,
        )
        .await?;
    fixture.reopen().await?;
    let second = fixture
        .store
        .claim_outbox(/*now_ms*/ 21, /*lease_ms*/ 100, /*limit*/ 1)
        .await?
        .pop()
        .ok_or("retry claim missing")?;
    assert_eq!(second.stable_txn_id, original_txn);
    assert_eq!(second.attempts, fixture.claim.attempts + 1);
    let prepared = fixture
        .store
        .prepare_outbox_dispatch(&second, /*now_ms*/ 22)
        .await?;
    assert_eq!(prepared.state, MatrixDispatchState::Indeterminate);
    fixture
        .store
        .apply_sync_decision_v2(&decision(
            /*expected*/ None,
            "s1",
            /*observed_at_ms*/ 24,
            fixture.timeline("$after-lost-ack", /*at_ms*/ 23)?,
        ))
        .await?;
    let terminal = fixture.dispatch().await?;
    assert_eq!(terminal.stable_txn_id, original_txn);
    assert_eq!(terminal.state, MatrixDispatchState::ObservedUnqualified);
    assert_eq!(
        terminal.terminal_event_id,
        Some(MatrixEventId::parse("$after-lost-ack")?)
    );
    assert!(terminal.send_observation_digest.is_some());
    let settled = fixture
        .store
        .outbox_for_txn(&original_txn)
        .await?
        .ok_or("settled outbox missing")?;
    assert_eq!(settled.state, OutboxState::Sent);
    fixture.reopen().await?;
    assert_eq!(fixture.dispatch().await?, terminal);
    assert_eq!(
        fixture.store.outbox_for_txn(&original_txn).await?,
        Some(settled)
    );
    fixture.store.close().await;
    Ok(())
}

#[tokio::test]
async fn grant_digest_and_transaction_drift_cannot_create_a_dispatch() -> TestResult {
    let mut fixture = Fixture::new().await?;
    let mut authority = MatrixDispatchAuthority {
        authority_epoch: 7,
        grant_id: "store-fixture-only".to_string(),
        grant_payload_digest: Sha256Digest::for_bytes(b"different payload")
            .as_str()
            .to_string(),
    };
    assert_eq!(
        fixture
            .store
            .prepare_outbox_dispatch_with_authority(
                &fixture.claim,
                Some(&authority),
                /*now_ms*/ 11,
            )
            .await,
        Err(MatrixDurableError::AccessDenied)
    );
    assert_eq!(
        fixture.store.dispatch_for_txn(&fixture.draft.txn_id).await?,
        None
    );
    let mut changed = fixture.draft.clone();
    changed.payload = b"changed payload".to_vec();
    assert_eq!(
        fixture.store.enqueue_outbox(&changed).await,
        Err(MatrixDurableError::Conflict)
    );
    let mut reused = fixture.draft.clone();
    reused.logical_outbox_id = "another-logical-operation".to_string();
    assert_eq!(
        fixture.store.enqueue_outbox(&reused).await,
        Err(MatrixDurableError::Invalid)
    );
    assert_eq!(
        fixture.store.dispatch_for_txn(&fixture.draft.txn_id).await?,
        None
    );
    authority.grant_payload_digest = Sha256Digest::for_bytes(&fixture.claim.payload)
        .as_str()
        .to_string();
    let prepared = fixture
        .store
        .prepare_outbox_dispatch_with_authority(
            &fixture.claim,
            Some(&authority),
            /*now_ms*/ 12,
        )
        .await?;
    assert_eq!(prepared.state, MatrixDispatchState::Dispatched);
    assert_eq!(
        fixture
            .store
            .prepare_outbox_dispatch_with_authority(
                &fixture.claim,
                Some(&authority),
                /*now_ms*/ 12,
            )
            .await?,
        prepared
    );
    fixture.reopen().await?;
    assert_eq!(fixture.dispatch().await?, prepared);
    fixture.store.close().await;
    Ok(())
}

#[tokio::test]
async fn failed_terminal_survives_replay_and_late_observations() -> TestResult {
    let mut fixture = Fixture::new().await?;
    let txn = fixture.draft.txn_id.clone();
    fixture
        .store
        .prepare_outbox_dispatch(&fixture.claim, /*now_ms*/ 11)
        .await?;
    let failed = fixture
        .store
        .record_outbox_transport_rejected(&txn, fixture.claim.attempts, /*now_ms*/ 12)
        .await?;
    assert_eq!(failed.state, MatrixDispatchState::Failed);
    assert_eq!(
        fixture
            .store
            .record_outbox_transport_rejected(&txn, fixture.claim.attempts, /*now_ms*/ 13)
            .await?,
        failed
    );
    assert_eq!(
        fixture
            .store
            .record_outbox_transport_accepted(
                &txn,
                fixture.claim.attempts,
                &MatrixEventId::parse("$late")?,
                /*now_ms*/ 14,
            )
            .await,
        Err(MatrixDurableError::Conflict)
    );
    assert_eq!(
        fixture
            .store
            .record_outbox_transport_indeterminate(
                &txn,
                fixture.claim.attempts,
                /*now_ms*/ 15,
            )
            .await?,
        failed
    );
    assert_eq!(
        fixture
            .store
            .apply_sync_decision_v2(&decision(
                /*expected*/ None,
                "late",
                /*observed_at_ms*/ 17,
                fixture.timeline("$late", /*at_ms*/ 16)?,
            ))
            .await,
        Err(MatrixDurableError::Conflict)
    );
    assert_eq!(fixture.store.sync_checkpoint(/*binding_revision*/ 1, /*generation*/ 1).await?, None);
    assert_eq!(
        fixture
            .store
            .lookup_sync_decision_v2("observer-commit-late")
            .await?,
        None
    );
    fixture.reopen().await?;
    assert_eq!(fixture.dispatch().await?, failed);
    fixture.store.close().await;
    Ok(())
}

#[tokio::test]
async fn observed_terminal_replay_binds_event_digest_and_outcome() -> TestResult {
    let mut fixture = Fixture::new().await?;
    let terminal = fixture.observe_terminal().await?;
    let txn = fixture.draft.txn_id.clone();
    let echo = fixture.timeline("$sent", /*at_ms*/ 20)?;
    let original = decision(/*expected*/ None, "s1", /*observed_at_ms*/ 21, echo.clone());
    let receipt = fixture.store.apply_sync_decision_v2(&original).await?;
    assert_eq!(
        fixture.store.apply_sync_decision_v2(&original).await?,
        receipt
    );
    let mut later = echo.clone();
    later.received_at_ms = 24;
    fixture
        .store
        .apply_sync_decision_v2(&decision(Some("s1"), "s2", /*observed_at_ms*/ 24, later))
        .await?;
    let checkpoint = fixture.store.sync_checkpoint(/*binding_revision*/ 1, /*generation*/ 1).await?;
    let mut changed_payload = echo.clone();
    changed_payload.body = MatrixSyncMutationBodyV2::Timeline {
        event_type: "m.room.message".to_string(),
        payload: b"contradictory event payload".to_vec(),
    };
    let mut changed_time = echo.clone();
    changed_time.origin_server_ts_ms = 19;
    for (index, changed) in [
        fixture.timeline("$different", /*at_ms*/ 25)?,
        changed_payload,
        changed_time,
    ]
    .into_iter()
    .enumerate()
    {
        let next = format!("conflict-{index}");
        assert_eq!(
            fixture
                .store
                .apply_sync_decision_v2(&decision(
                    Some("s2"),
                    &next,
                    /*observed_at_ms*/ 26,
                    changed,
                ))
                .await,
            Err(MatrixDurableError::Conflict)
        );
        assert_eq!(fixture.dispatch().await?, terminal);
        assert_eq!(fixture.store.sync_checkpoint(/*binding_revision*/ 1, /*generation*/ 1).await?, checkpoint);
    }
    assert_eq!(
        fixture
            .store
            .record_outbox_transport_rejected(&txn, fixture.claim.attempts, /*now_ms*/ 27)
            .await,
        Err(MatrixDurableError::Conflict)
    );
    assert_eq!(
        fixture
            .store
            .record_outbox_transport_indeterminate(
                &txn,
                fixture.claim.attempts,
                /*now_ms*/ 28,
            )
            .await?,
        terminal
    );
    for (event, at_ms) in [("$sent", 29), ("$different", 30)] {
        let result = fixture
            .store
            .record_outbox_transport_accepted(
                &txn,
                fixture.claim.attempts,
                &MatrixEventId::parse(event)?,
                at_ms,
            )
            .await;
        if event == "$sent" {
            assert_eq!(result?, terminal);
        } else {
            assert_eq!(result, Err(MatrixDurableError::Conflict));
        }
    }
    fixture.reopen().await?;
    assert_eq!(fixture.dispatch().await?, terminal);
    fixture.store.close().await;
    Ok(())
}

#[tokio::test]
async fn redaction_cannot_be_erased_by_delayed_observations() -> TestResult {
    let mut fixture = Fixture::new().await?;
    let terminal = fixture.observe_terminal().await?;
    fixture
        .store
        .apply_sync_decision_v2(&decision(
            Some("s1"),
            "s2",
            /*observed_at_ms*/ 31,
            fixture.redaction("$redaction", /*at_ms*/ 30)?,
        ))
        .await?;
    let redacted = fixture.dispatch().await?;
    assert_eq!(redacted.state, MatrixDispatchState::ObservedUnqualified);
    assert_eq!(
        redacted.send_observation_digest,
        terminal.send_observation_digest
    );
    assert!(redacted.redaction_observation_digest.is_some());
    let mut delayed = fixture.timeline("$sent", /*at_ms*/ 20)?;
    delayed.received_at_ms = 40;
    fixture
        .store
        .apply_sync_decision_v2(&decision(Some("s2"), "s3", /*observed_at_ms*/ 40, delayed))
        .await?;
    assert_eq!(fixture.dispatch().await?, redacted);
    assert_eq!(
        fixture
            .store
            .apply_sync_decision_v2(&decision(
                Some("s3"),
                "bad-event",
                /*observed_at_ms*/ 42,
                fixture.timeline("$different", /*at_ms*/ 41)?,
            ))
            .await,
        Err(MatrixDurableError::Conflict)
    );
    let txn = fixture.draft.txn_id.clone();
    assert_eq!(
        fixture
            .store
            .record_outbox_transport_indeterminate(
                &txn,
                fixture.claim.attempts,
                /*now_ms*/ 43,
            )
            .await?,
        redacted
    );
    assert_eq!(
        fixture
            .store
            .record_outbox_transport_accepted(
                &txn,
                fixture.claim.attempts,
                &MatrixEventId::parse("$sent")?,
                /*now_ms*/ 44,
            )
            .await?,
        redacted
    );
    assert_eq!(
        fixture
            .store
            .record_outbox_transport_rejected(&txn, fixture.claim.attempts, /*now_ms*/ 45)
            .await,
        Err(MatrixDurableError::Conflict)
    );
    fixture.reopen().await?;
    assert_eq!(fixture.dispatch().await?, redacted);
    fixture.store.close().await;
    Ok(())
}

#[tokio::test]
async fn redaction_replay_preserves_both_evidence_records() -> TestResult {
    let mut fixture = Fixture::new().await?;
    let terminal = fixture.observe_terminal().await?;
    let mutation = fixture.redaction("$redaction", /*at_ms*/ 30)?;
    let original = decision(Some("s1"), "s2", /*observed_at_ms*/ 31, mutation.clone());
    let receipt = fixture.store.apply_sync_decision_v2(&original).await?;
    let redacted = fixture.dispatch().await?;
    assert_eq!(redacted.state, MatrixDispatchState::ObservedUnqualified);
    assert_eq!(
        redacted.send_observation_digest,
        terminal.send_observation_digest
    );
    assert!(redacted.redaction_observation_digest.is_some());
    assert_ne!(
        redacted.send_observation_digest,
        redacted.redaction_observation_digest
    );
    assert_eq!(
        fixture.store.apply_sync_decision_v2(&original).await?,
        receipt
    );
    let mut later = mutation.clone();
    later.received_at_ms = 40;
    fixture
        .store
        .apply_sync_decision_v2(&decision(Some("s2"), "s3", /*observed_at_ms*/ 40, later))
        .await?;
    let checkpoint = fixture.store.sync_checkpoint(/*binding_revision*/ 1, /*generation*/ 1).await?;
    let mut changed_target = mutation;
    changed_target.body = MatrixSyncMutationBodyV2::Redaction {
        target_event_id: MatrixEventId::parse("$other-target")?,
    };
    for (index, changed) in [
        fixture.redaction("$other-redaction", /*at_ms*/ 41)?,
        changed_target,
    ]
    .into_iter()
    .enumerate()
    {
        let next = format!("bad-redaction-{index}");
        assert_eq!(
            fixture
                .store
                .apply_sync_decision_v2(&decision(
                    Some("s3"),
                    &next,
                    /*observed_at_ms*/ 42,
                    changed,
                ))
                .await,
            Err(MatrixDurableError::Conflict)
        );
        assert_eq!(fixture.dispatch().await?, redacted);
        assert_eq!(fixture.store.sync_checkpoint(/*binding_revision*/ 1, /*generation*/ 1).await?, checkpoint);
    }
    fixture.reopen().await?;
    assert_eq!(fixture.dispatch().await?, redacted);
    fixture.store.close().await;
    Ok(())
}
