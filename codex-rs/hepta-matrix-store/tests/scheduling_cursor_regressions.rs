use std::error::Error;
use std::fs;

use codex_hepta_contracts::AgentId;
use codex_hepta_matrix_protocol::MatrixEventId;
use codex_hepta_matrix_protocol::MatrixRoomId;
use codex_hepta_matrix_protocol::MatrixSyncBatchV2;
use codex_hepta_matrix_protocol::MatrixSyncDecisionV2;
use codex_hepta_matrix_protocol::MatrixSyncResultV2;
use codex_hepta_matrix_protocol::MatrixTransactionId;
use codex_hepta_matrix_protocol::MatrixUserId;
use codex_hepta_matrix_protocol::outbox_id;
use codex_hepta_matrix_protocol::transaction_id;
use codex_hepta_matrix_store::MatrixDurableConfig;
use codex_hepta_matrix_store::MatrixDurableError;
use codex_hepta_matrix_store::MatrixDurableStore;
use codex_hepta_matrix_store::MatrixSyncCheckpoint;
use codex_hepta_matrix_store::MatrixSyncUnchangedRequestV1;
use codex_hepta_matrix_store::MatrixSyncUnchangedResultV1;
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

struct Fixture {
    _temp: TempDir,
    layout: HeptaAgentLayout,
    agent_id: AgentId,
    room_id: MatrixRoomId,
    store: MatrixDurableStore,
}

impl Fixture {
    async fn new() -> TestResult<Self> {
        let temp = TempDir::new()?;
        let fleet_root = temp.path().join("fleet");
        fs::create_dir_all(&fleet_root)?;
        let agent_id = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?;
        let layout = HeptaFleetRoot::parse(fleet_root.canonicalize()?)?
            .layout()
            .agent(&agent_id);
        let room_id = MatrixRoomId::parse("!queue-cursor:example.test")?;
        let store = MatrixDurableStore::open(&layout, MatrixDurableConfig::default()).await?;
        store
            .bind_room(&RoomBindingDraft {
                room_id: room_id.clone(),
                agent_user_id: MatrixUserId::parse("@agent:example.test")?,
                expected_revision: None,
                generation: 1,
                changed_at_ms: 10,
            })
            .await?;
        Ok(Self {
            _temp: temp,
            layout,
            agent_id,
            room_id,
            store,
        })
    }

    fn draft(
        &self,
        item_id: &str,
        revision: u64,
        payload: &[u8],
        created_at_ms: u64,
    ) -> TestResult<OutboxDraft> {
        let logical_outbox_id = outbox_id(
            &self.agent_id,
            &self.room_id,
            "thread-queue",
            "turn-queue",
            item_id,
            "agent_message",
        );
        Ok(OutboxDraft {
            txn_id: transaction_id(&logical_outbox_id, revision)?,
            logical_outbox_id,
            revision,
            room_id: self.room_id.clone(),
            kind: OutboxKind::Final,
            payload: payload.to_vec(),
            binding_revision: 1,
            generation: 1,
            created_at_ms,
        })
    }

    async fn record(&self, txn_id: &MatrixTransactionId) -> TestResult<OutboxRecord> {
        Ok(self
            .store
            .outbox_for_txn(txn_id)
            .await?
            .ok_or("missing normal outbox record")?)
    }

    async fn checkpoint(&self) -> TestResult<Option<MatrixSyncCheckpoint>> {
        Ok(self
            .store
            .sync_checkpoint(/*binding_revision*/ 1, /*generation*/ 1)
            .await?)
    }

    async fn commit(
        &self,
        batch: MatrixSyncBatchV2,
    ) -> Result<MatrixSyncResultV2, MatrixDurableError> {
        self.store
            .apply_sync_decision_v2(&MatrixSyncDecisionV2::Commit { batch })
            .await
    }

    async fn reopen(&mut self) -> TestResult {
        self.store.close().await;
        self.store = MatrixDurableStore::open(&self.layout, MatrixDurableConfig::default()).await?;
        Ok(())
    }
}

fn initial_checkpoint_batch(next_batch: &str) -> MatrixSyncBatchV2 {
    MatrixSyncBatchV2 {
        schema_version: 2,
        operation_id: "cursor-initial".to_string(),
        checkpoint_revision: 1,
        checkpoint_generation: 1,
        expected_next_batch: None,
        next_batch: next_batch.to_string(),
        observed_at_ms: 20,
        mutations: Vec::new(),
    }
}

#[tokio::test]
async fn waiting_edit_does_not_displace_an_independent_due_message_after_reopen() -> TestResult {
    let mut fixture = Fixture::new().await?;
    let root = fixture.draft(
        "first", /*revision*/ 1, b"root", /*created_at_ms*/ 20,
    )?;
    fixture.store.enqueue_outbox(&root).await?;
    let root_claims = fixture
        .store
        .claim_outbox(
            /*now_ms*/ 20, /*lease_ms*/ 1_000, /*limit*/ 1,
        )
        .await?;
    assert_eq!(root_claims.len(), 1);
    let root_claim = root_claims.into_iter().next().ok_or("missing root claim")?;
    let edit = fixture.draft(
        "first", /*revision*/ 2, b"edit", /*created_at_ms*/ 30,
    )?;
    let independent = fixture.draft(
        "second",
        /*revision*/ 1,
        b"independent",
        /*created_at_ms*/ 40,
    )?;
    fixture.store.enqueue_outbox(&edit).await?;
    fixture.store.enqueue_outbox(&independent).await?;
    let edit_before = fixture.record(&edit.txn_id).await?;
    let independent_before = fixture.record(&independent.txn_id).await?;

    fixture.reopen().await?;
    assert_eq!(fixture.record(&root.txn_id).await?, root_claim);
    assert_eq!(fixture.record(&edit.txn_id).await?, edit_before);
    let claims = fixture
        .store
        .claim_outbox_fenced(
            /*now_ms*/ 40, /*lease_ms*/ 1_000, /*limit*/ 1,
        )
        .await?;
    assert_eq!(claims.len(), 1);
    let claim = claims
        .into_iter()
        .next()
        .ok_or("missing independent claim")?;
    assert_eq!(
        claim.record(),
        &OutboxRecord {
            state: OutboxState::InFlight,
            attempts: 1,
            lease_until_ms: Some(1_040),
            updated_at_ms: 40,
            ..independent_before
        }
    );
    assert_eq!(fixture.record(&root.txn_id).await?, root_claim);
    assert_eq!(fixture.record(&edit.txn_id).await?, edit_before);
    assert!(
        fixture
            .store
            .claim_outbox(
                /*now_ms*/ 41, /*lease_ms*/ 1_000, /*limit*/ 1
            )
            .await?
            .is_empty()
    );

    let root_event = MatrixEventId::parse("$first-root")?;
    fixture
        .store
        .mark_outbox_sent(
            &root_claim.stable_txn_id,
            root_claim.attempts,
            &root_event,
            /*now_ms*/ 42,
        )
        .await?;
    let edits = fixture
        .store
        .claim_outbox_fenced(
            /*now_ms*/ 43, /*lease_ms*/ 1_000, /*limit*/ 1,
        )
        .await?;
    assert_eq!(edits.len(), 1);
    let edit_claim = edits.into_iter().next().ok_or("missing unblocked edit")?;
    assert_eq!(
        edit_claim.record(),
        &OutboxRecord {
            state: OutboxState::InFlight,
            attempts: 1,
            lease_until_ms: Some(1_043),
            updated_at_ms: 43,
            replaces_event_id: Some(root_event),
            ..edit_before
        }
    );
    fixture.store.close().await;
    Ok(())
}

#[tokio::test]
async fn retrying_root_keeps_its_edit_idle_and_root_failure_still_terminalizes_it() -> TestResult {
    let fixture = Fixture::new().await?;
    let root = fixture.draft(
        "first", /*revision*/ 1, b"root", /*created_at_ms*/ 20,
    )?;
    fixture.store.enqueue_outbox(&root).await?;
    let roots = fixture
        .store
        .claim_outbox(/*now_ms*/ 20, /*lease_ms*/ 100, /*limit*/ 1)
        .await?;
    assert_eq!(roots.len(), 1);
    let root_claim = roots.into_iter().next().ok_or("missing root claim")?;
    let retry = fixture
        .store
        .mark_outbox_retry(
            &root_claim.stable_txn_id,
            root_claim.attempts,
            /*now_ms*/ 21,
            /*next_attempt_at_ms*/ 200,
        )
        .await?;
    let edit = fixture.draft(
        "first", /*revision*/ 2, b"edit", /*created_at_ms*/ 30,
    )?;
    let independent = fixture.draft(
        "second",
        /*revision*/ 1,
        b"independent",
        /*created_at_ms*/ 40,
    )?;
    fixture.store.enqueue_outbox(&edit).await?;
    fixture.store.enqueue_outbox(&independent).await?;
    let edit_before = fixture.record(&edit.txn_id).await?;
    let claims = fixture
        .store
        .claim_outbox(/*now_ms*/ 40, /*lease_ms*/ 100, /*limit*/ 1)
        .await?;
    assert_eq!(claims.len(), 1);
    let claim = claims
        .into_iter()
        .next()
        .ok_or("missing independent claim")?;
    assert_eq!(claim.stable_txn_id, independent.txn_id);
    assert_eq!(fixture.record(&edit.txn_id).await?, edit_before);
    assert_eq!(fixture.record(&root.txn_id).await?, retry);
    fixture
        .store
        .mark_outbox_sent(
            &claim.stable_txn_id,
            claim.attempts,
            &MatrixEventId::parse("$second-root")?,
            /*now_ms*/ 41,
        )
        .await?;
    assert!(
        fixture
            .store
            .claim_outbox(/*now_ms*/ 42, /*lease_ms*/ 100, /*limit*/ 1)
            .await?
            .is_empty()
    );
    assert_eq!(fixture.record(&edit.txn_id).await?, edit_before);

    let roots = fixture
        .store
        .claim_outbox(/*now_ms*/ 200, /*lease_ms*/ 100, /*limit*/ 1)
        .await?;
    assert_eq!(roots.len(), 1);
    let root_retry = roots.into_iter().next().ok_or("missing due root retry")?;
    assert_eq!(root_retry.stable_txn_id, root.txn_id);
    assert_eq!(root_retry.attempts, 2);
    fixture
        .store
        .mark_outbox_permanent_failure(
            &root_retry.stable_txn_id,
            root_retry.attempts,
            /*now_ms*/ 201,
        )
        .await?;
    assert!(
        fixture
            .store
            .claim_outbox(/*now_ms*/ 202, /*lease_ms*/ 100, /*limit*/ 1)
            .await?
            .is_empty()
    );
    assert_eq!(
        fixture.record(&edit.txn_id).await?,
        OutboxRecord {
            state: OutboxState::PermanentFailure,
            updated_at_ms: 202,
            ..edit_before
        }
    );
    fixture.store.close().await;
    Ok(())
}

#[tokio::test]
async fn v2_opaque_tokens_roundtrip_through_checkpoint_and_cold_recovery() -> TestResult {
    let mut fixture = Fixture::new().await?;
    let first_token = " first opaque cursor ";
    let initial = initial_checkpoint_batch(first_token);
    let committed = fixture.commit(initial.clone()).await?;
    assert_eq!(
        committed,
        MatrixSyncResultV2::Committed {
            schema_version: 2,
            operation_id: initial.operation_id.clone(),
            checkpoint_revision: 1,
            checkpoint_generation: 1,
            next_batch: first_token.to_string(),
            outcomes: Vec::new(),
        }
    );
    let first_checkpoint = MatrixSyncCheckpoint {
        owner_agent_id: fixture.agent_id.clone(),
        binding_revision: 1,
        generation: 1,
        next_batch: first_token.to_string(),
        updated_at_ms: 20,
    };
    assert_eq!(fixture.checkpoint().await?, Some(first_checkpoint.clone()));
    let unchanged = MatrixSyncUnchangedRequestV1 {
        owner_agent_id: fixture.agent_id.clone(),
        checkpoint_revision: 1,
        checkpoint_generation: 1,
        expected_next_batch: first_token.to_string(),
        observed_next_batch: first_token.to_string(),
    };
    assert_eq!(
        fixture.store.verify_unchanged_sync_v1(&unchanged).await?,
        MatrixSyncUnchangedResultV1::Verified {
            checkpoint: first_checkpoint.clone(),
        }
    );
    assert_eq!(
        fixture
            .store
            .lookup_sync_decision_v2(&initial.operation_id)
            .await?,
        Some(committed)
    );

    fixture.reopen().await?;
    assert_eq!(fixture.checkpoint().await?, Some(first_checkpoint));
    let second = MatrixSyncBatchV2 {
        operation_id: "cursor-second".to_string(),
        expected_next_batch: Some(first_token.to_string()),
        next_batch: " second opaque cursor ".to_string(),
        observed_at_ms: 21,
        ..initial
    };
    fixture.commit(second.clone()).await?;
    let legacy = fixture
        .store
        .commit_sync_batch(
            /*binding_revision*/ 1,
            /*generation*/ 1,
            Some(&second.next_batch),
            " legacy opaque cursor ",
            &[],
            /*updated_at_ms*/ 22,
        )
        .await?;
    let final_checkpoint = MatrixSyncCheckpoint {
        owner_agent_id: fixture.agent_id.clone(),
        binding_revision: 1,
        generation: 1,
        next_batch: " legacy opaque cursor ".to_string(),
        updated_at_ms: 22,
    };
    assert_eq!(legacy.checkpoint, final_checkpoint);
    fixture.reopen().await?;
    assert_eq!(fixture.checkpoint().await?, Some(final_checkpoint));
    fixture.store.close().await;
    Ok(())
}

#[tokio::test]
async fn opaque_cursor_boundaries_and_exact_checkpoint_fences_remain_enforced() -> TestResult {
    let fixture = Fixture::new().await?;
    let initial = initial_checkpoint_batch(" ");
    fixture.commit(initial.clone()).await?;
    let before = fixture.checkpoint().await?;
    for (index, token) in [
        String::new(),
        "x".repeat(/*n*/ 4_097),
        "\t".to_string(),
        "é".to_string(),
    ]
    .into_iter()
    .enumerate()
    {
        let batch = MatrixSyncBatchV2 {
            operation_id: format!("cursor-invalid-{index}"),
            expected_next_batch: Some(" ".to_string()),
            next_batch: token,
            observed_at_ms: 21,
            ..initial.clone()
        };
        assert_eq!(
            fixture.commit(batch.clone()).await,
            Err(MatrixDurableError::Invalid)
        );
        assert_eq!(
            fixture
                .store
                .lookup_sync_decision_v2(&batch.operation_id)
                .await?,
            None
        );
        assert_eq!(fixture.checkpoint().await?, before);
    }
    let stale = MatrixSyncBatchV2 {
        operation_id: "cursor-stale-token".to_string(),
        expected_next_batch: Some("different".to_string()),
        next_batch: "next".to_string(),
        observed_at_ms: 21,
        ..initial.clone()
    };
    assert_eq!(
        fixture.commit(stale).await,
        Err(MatrixDurableError::Conflict)
    );
    for (name, checkpoint_revision, checkpoint_generation) in
        [("revision", 2, 1), ("generation", 1, 2)]
    {
        let batch = MatrixSyncBatchV2 {
            operation_id: format!("cursor-stale-{name}"),
            checkpoint_revision,
            checkpoint_generation,
            expected_next_batch: Some(" ".to_string()),
            next_batch: "next".to_string(),
            observed_at_ms: 21,
            ..initial.clone()
        };
        assert_eq!(
            fixture.commit(batch).await,
            Err(MatrixDurableError::AccessDenied)
        );
    }
    assert_eq!(fixture.checkpoint().await?, before);
    let last_token = format!(" {} ", "x".repeat(/*n*/ 4_094));
    let last = MatrixSyncBatchV2 {
        operation_id: "cursor-max-length".to_string(),
        expected_next_batch: Some(" ".to_string()),
        next_batch: last_token.clone(),
        observed_at_ms: 22,
        ..initial
    };
    fixture.commit(last).await?;
    assert_eq!(
        fixture.checkpoint().await?,
        Some(MatrixSyncCheckpoint {
            owner_agent_id: fixture.agent_id.clone(),
            binding_revision: 1,
            generation: 1,
            next_batch: last_token,
            updated_at_ms: 22,
        })
    );
    fixture.store.close().await;
    Ok(())
}
