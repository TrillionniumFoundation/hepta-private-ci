use std::error::Error;
use std::fs;

use codex_hepta_contracts::AgentId;
use codex_hepta_matrix_protocol::LocalApprovalDecision;
use codex_hepta_matrix_protocol::MatrixEventId;
use codex_hepta_matrix_protocol::MatrixRoomId;
use codex_hepta_matrix_protocol::MatrixTransactionId;
use codex_hepta_matrix_protocol::MatrixUserId;
use codex_hepta_matrix_protocol::MatrixdEventKind;
use codex_hepta_matrix_protocol::PendingApproval;
use codex_hepta_matrix_protocol::client_user_message_id;
use codex_hepta_matrix_protocol::outbox_id as protocol_outbox_id;
use codex_hepta_matrix_protocol::room_project_idempotency_key;
use codex_hepta_matrix_protocol::transaction_id;
use codex_hepta_matrix_store::InboxAdmissionDraft;
use codex_hepta_matrix_store::InboxDispatchState;
use codex_hepta_matrix_store::InboxDisposition;
use codex_hepta_matrix_store::InboxDraft;
use codex_hepta_matrix_store::InboxQueuedDraft;
use codex_hepta_matrix_store::MatrixDurableConfig;
use codex_hepta_matrix_store::MatrixDurableError;
use codex_hepta_matrix_store::MatrixDurableStore;
use codex_hepta_matrix_store::OutboxDisposition;
use codex_hepta_matrix_store::OutboxDraft;
use codex_hepta_matrix_store::OutboxKind;
use codex_hepta_matrix_store::OutboxState;
use codex_hepta_matrix_store::PendingApprovalDraft;
use codex_hepta_matrix_store::PendingApprovalKind;
use codex_hepta_matrix_store::RoomBindingDraft;
use codex_hepta_matrix_store::RoomThreadBindingDraft;
use codex_hepta_paths::HeptaAgentLayout;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;
use tempfile::TempDir;

type TestResult<T = ()> = Result<T, Box<dyn Error>>;

const FIRST_AGENT: &str = "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12";
const SECOND_AGENT: &str = "019153a4-3088-7e03-a56a-9b1964f75dd3";
const THIRD_AGENT: &str = "019153a4-3088-7e03-a56a-9b1964f75dd4";

fn agent(value: &str) -> TestResult<AgentId> {
    Ok(AgentId::parse(value)?)
}

fn layout(temp: &TempDir, agent_id: &AgentId) -> TestResult<HeptaAgentLayout> {
    let fleet_root = temp.path().join("fleet");
    fs::create_dir_all(&fleet_root)?;
    let canonical = fleet_root.canonicalize()?;
    Ok(HeptaFleetRoot::parse(canonical)?.layout().agent(agent_id))
}

#[tokio::test]
async fn open_rejects_non_regular_path_in_database_family_without_initializing() -> TestResult {
    let temp = TempDir::new()?;
    let layout = layout(&temp, &agent(FIRST_AGENT)?)?;
    fs::create_dir_all(layout.matrix_root())?;
    let journal = layout.matrix_root().join("matrix_1.sqlite3-journal");
    fs::create_dir(&journal)?;
    assert!(matches!(
        MatrixDurableStore::open(&layout, MatrixDurableConfig::default()).await,
        Err(MatrixDurableError::AccessDenied)
    ));
    assert!(journal.is_dir());
    assert_eq!(fs::read_dir(layout.matrix_root())?.count(), 1);
    Ok(())
}

fn room(value: &str) -> TestResult<MatrixRoomId> {
    Ok(MatrixRoomId::parse(value)?)
}

fn user(value: &str) -> TestResult<MatrixUserId> {
    Ok(MatrixUserId::parse(value)?)
}

fn event(value: &str) -> TestResult<MatrixEventId> {
    Ok(MatrixEventId::parse(value)?)
}

async fn bind_room(
    store: &MatrixDurableStore,
    room_id: &MatrixRoomId,
    agent_user_id: &MatrixUserId,
    at_ms: u64,
) -> TestResult {
    let binding = store
        .bind_room(&RoomBindingDraft {
            room_id: room_id.clone(),
            agent_user_id: agent_user_id.clone(),
            expected_revision: None,
            generation: 1,
            changed_at_ms: at_ms,
        })
        .await?;
    assert_eq!(binding.revision, 1);
    assert_eq!(binding.generation, 1);
    Ok(())
}

async fn prepare_room_project(
    store: &MatrixDurableStore,
    agent_id: &AgentId,
    room_id: &MatrixRoomId,
    thread_id: Option<&str>,
    at_ms: u64,
) -> TestResult<String> {
    let project_id = room_project_idempotency_key(agent_id, room_id);
    let binding = store
        .bind_room_thread(&RoomThreadBindingDraft {
            room_id: room_id.clone(),
            binding_revision: 1,
            generation: 1,
            project_id: project_id.clone(),
            thread_id: thread_id.map(ToOwned::to_owned),
            changed_at_ms: at_ms,
        })
        .await?;
    assert_eq!(binding.project_id, project_id);
    Ok(project_id)
}

fn inbox_draft(
    event_id: MatrixEventId,
    room_id: MatrixRoomId,
    payload: &[u8],
    at_ms: u64,
) -> TestResult<InboxDraft> {
    Ok(InboxDraft {
        event_id,
        room_id,
        sender: user("@owner:example.test")?,
        event_type: "m.room.message".to_string(),
        payload: payload.to_vec(),
        binding_revision: 1,
        generation: 1,
        origin_server_ts_ms: at_ms,
        received_at_ms: at_ms + 1,
    })
}

fn outbox_draft(
    agent_id: &AgentId,
    room_id: &MatrixRoomId,
    item_id: &str,
    kind: OutboxKind,
    payload: &[u8],
    created_at_ms: u64,
) -> TestResult<OutboxDraft> {
    let kind_name = match kind {
        OutboxKind::TextDelta => "text_delta",
        OutboxKind::Final => "final",
        OutboxKind::ToolTransition => "tool_transition",
        OutboxKind::Approval => "approval",
        OutboxKind::Terminal => "terminal",
    };
    let logical_outbox_id =
        protocol_outbox_id(agent_id, room_id, "thread-1", "turn-1", item_id, kind_name);
    let txn_id = transaction_id(&logical_outbox_id, /*revision*/ 1)?;
    Ok(OutboxDraft {
        logical_outbox_id,
        revision: 1,
        txn_id,
        room_id: room_id.clone(),
        kind,
        payload: payload.to_vec(),
        binding_revision: 1,
        generation: 1,
        created_at_ms,
    })
}

fn pending_approval_draft(
    approval_key: &str,
    generation: u64,
    process_incarnation: &str,
    created_at_ms: u64,
) -> PendingApprovalDraft {
    PendingApprovalDraft {
        approval: PendingApproval {
            approval_key: approval_key.to_string(),
            kind: "command_execution".to_string(),
            thread_id: "thread-control".to_string(),
            turn_id: "turn-control".to_string(),
            summary: "Run a local command".to_string(),
            created_at_ms,
            allowed_decisions: vec![
                LocalApprovalDecision::Accept,
                LocalApprovalDecision::AcceptForSession,
                LocalApprovalDecision::Decline,
                LocalApprovalDecision::Cancel,
            ],
        },
        request_id_json: "17".to_string(),
        request_kind: PendingApprovalKind::CommandExecution,
        attached_agent_generation: generation,
        process_incarnation: process_incarnation.to_string(),
    }
}

#[tokio::test]
async fn two_agents_never_share_stream_or_owner_database() -> TestResult {
    let temp = TempDir::new()?;
    let first = agent(FIRST_AGENT)?;
    let second = agent(SECOND_AGENT)?;
    let first_layout = layout(&temp, &first)?;
    let second_layout = layout(&temp, &second)?;
    let first_store =
        MatrixDurableStore::open(&first_layout, MatrixDurableConfig::default()).await?;
    let second_store =
        MatrixDurableStore::open(&second_layout, MatrixDurableConfig::default()).await?;
    let first_room = room("!first:example.test")?;
    let second_room = room("!second:example.test")?;
    bind_room(
        &first_store,
        &first_room,
        &user("@first-agent:example.test")?,
        /*at_ms*/ 10,
    )
    .await?;
    bind_room(
        &second_store,
        &second_room,
        &user("@second-agent:example.test")?,
        /*at_ms*/ 10,
    )
    .await?;
    let first_event = event("$first-event")?;
    first_store
        .ingest_inbox(&inbox_draft(
            first_event.clone(),
            first_room.clone(),
            b"only first",
            /*at_ms*/ 20,
        )?)
        .await?;

    assert_eq!(first_store.pending_inbox(/*limit*/ 10).await?.len(), 1);
    assert!(second_store.pending_inbox(/*limit*/ 10).await?.is_empty());
    assert!(second_store.room_binding(&first_room).await?.is_none());
    assert!(first_store.room_binding(&second_room).await?.is_none());

    first_store.close().await;
    second_store.close().await;
    let third = agent(THIRD_AGENT)?;
    let third_layout = layout(&temp, &third)?;
    fs::create_dir_all(third_layout.matrix_root())?;
    fs::copy(
        first_layout.matrix_root().join("matrix_1.sqlite3"),
        third_layout.matrix_root().join("matrix_1.sqlite3"),
    )?;
    let foreign = MatrixDurableStore::open(&third_layout, MatrixDurableConfig::default()).await;
    assert!(matches!(foreign, Err(MatrixDurableError::AccessDenied)));
    Ok(())
}

#[tokio::test]
async fn duplicate_event_and_transaction_are_exact_or_conflict() -> TestResult {
    let temp = TempDir::new()?;
    let agent_id = agent(FIRST_AGENT)?;
    let layout = layout(&temp, &agent_id)?;
    let store = MatrixDurableStore::open(&layout, MatrixDurableConfig::default()).await?;
    let room_id = room("!idempotent:example.test")?;
    bind_room(
        &store,
        &room_id,
        &user("@agent:example.test")?,
        /*at_ms*/ 10,
    )
    .await?;
    let event_id = event("$same-event")?;
    let inbox = inbox_draft(
        event_id,
        room_id.clone(),
        b"SECRET-INBOX",
        /*at_ms*/ 20,
    )?;
    assert!(matches!(
        store.ingest_inbox(&inbox).await?,
        InboxDisposition::Accepted(_)
    ));
    assert!(matches!(
        store.ingest_inbox(&inbox).await?,
        InboxDisposition::Duplicate(_)
    ));
    let mut conflicting_inbox = inbox.clone();
    conflicting_inbox.payload = b"different".to_vec();
    assert_eq!(
        store.ingest_inbox(&conflicting_inbox).await,
        Err(MatrixDurableError::Conflict)
    );

    let outbox = outbox_draft(
        &agent_id,
        &room_id,
        "same-item",
        OutboxKind::Final,
        b"SECRET-OUTBOX",
        /*created_at_ms*/ 30,
    )?;
    assert!(matches!(
        store.enqueue_outbox(&outbox).await?,
        OutboxDisposition::Enqueued(_)
    ));
    assert!(matches!(
        store.enqueue_outbox(&outbox).await?,
        OutboxDisposition::Duplicate(_)
    ));
    let mut conflicting_outbox = outbox.clone();
    conflicting_outbox.payload = b"different".to_vec();
    assert_eq!(
        store.enqueue_outbox(&conflicting_outbox).await,
        Err(MatrixDurableError::Conflict)
    );

    assert!(!format!("{inbox:?}").contains("SECRET-INBOX"));
    assert!(!format!("{outbox:?}").contains("SECRET-OUTBOX"));
    assert!(!MatrixDurableError::Conflict.to_string().contains("SECRET"));
    Ok(())
}

#[tokio::test]
async fn sync_checkpoint_and_inbox_batch_commit_atomically_with_exact_replay() -> TestResult {
    let temp = TempDir::new()?;
    let agent_id = agent(FIRST_AGENT)?;
    let layout = layout(&temp, &agent_id)?;
    let room_id = room("!sync-checkpoint:example.test")?;
    let store = MatrixDurableStore::open(&layout, MatrixDurableConfig::default()).await?;
    bind_room(
        &store,
        &room_id,
        &user("@agent:example.test")?,
        /*at_ms*/ 10,
    )
    .await?;

    let first = inbox_draft(
        event("$sync-first")?,
        room_id.clone(),
        b"first",
        /*at_ms*/ 20,
    )?;
    let second = inbox_draft(
        event("$sync-second")?,
        room_id.clone(),
        b"second",
        /*at_ms*/ 21,
    )?;
    let initial = store
        .commit_sync_batch(
            /*binding_revision*/ 1,
            /*generation*/ 1,
            /*expected_next_batch*/ None,
            "s-first",
            &[first.clone(), second],
            /*updated_at_ms*/ 22,
        )
        .await?;
    assert_eq!(initial.accepted, 2);
    assert_eq!(initial.duplicates, 0);
    assert_eq!(initial.checkpoint.next_batch, "s-first");

    let replay = store
        .commit_sync_batch(
            /*binding_revision*/ 1,
            /*generation*/ 1,
            Some("s-first"),
            "s-second",
            std::slice::from_ref(&first),
            /*updated_at_ms*/ 23,
        )
        .await?;
    assert_eq!(replay.accepted, 0);
    assert_eq!(replay.duplicates, 1);
    assert_eq!(store.pending_inbox(/*limit*/ 10).await?.len(), 2);
    assert_eq!(
        store
            .sync_checkpoint(/*binding_revision*/ 1, /*generation*/ 1)
            .await?
            .ok_or("missing sync checkpoint")?
            .next_batch,
        "s-second"
    );
    let idle = store
        .commit_sync_batch(
            /*binding_revision*/ 1,
            /*generation*/ 1,
            Some("s-second"),
            "s-second",
            &[],
            /*updated_at_ms*/ 24,
        )
        .await?;
    assert_eq!(idle.accepted, 0);
    assert_eq!(idle.duplicates, 0);
    assert_eq!(idle.checkpoint.next_batch, "s-second");
    let same_token_replay = store
        .commit_sync_batch(
            /*binding_revision*/ 1,
            /*generation*/ 1,
            Some("s-second"),
            "s-second",
            &[first],
            /*updated_at_ms*/ 25,
        )
        .await?;
    assert_eq!(same_token_replay.accepted, 0);
    assert_eq!(same_token_replay.duplicates, 1);
    assert_eq!(
        store
            .commit_sync_batch(
                /*binding_revision*/ 1,
                /*generation*/ 1,
                Some("s-first"),
                "s-third",
                &[],
                /*updated_at_ms*/ 26
            )
            .await,
        Err(MatrixDurableError::Conflict),
        "a stale sync worker must not advance the cursor"
    );
    assert_eq!(
        store
            .sync_checkpoint(/*binding_revision*/ 1, /*generation*/ 2)
            .await,
        Err(MatrixDurableError::AccessDenied)
    );
    store.close().await;

    let reopened = MatrixDurableStore::open(&layout, MatrixDurableConfig::default()).await?;
    assert_eq!(
        reopened
            .sync_checkpoint(/*binding_revision*/ 1, /*generation*/ 1)
            .await?
            .ok_or("missing reopened sync checkpoint")?
            .next_batch,
        "s-second"
    );
    Ok(())
}

#[tokio::test]
async fn token_burst_is_one_bounded_final_and_later_updates_replace_the_root() -> TestResult {
    let temp = TempDir::new()?;
    let agent_id = agent(FIRST_AGENT)?;
    let layout = layout(&temp, &agent_id)?;
    let store = MatrixDurableStore::open(&layout, MatrixDurableConfig::default()).await?;
    let room_id = room("!stream:example.test")?;
    bind_room(
        &store,
        &room_id,
        &user("@agent:example.test")?,
        /*at_ms*/ 10,
    )
    .await?;
    let logical_stream = protocol_outbox_id(
        &agent_id,
        &room_id,
        "thread-1",
        "turn-1",
        "message-1",
        "agent_message",
    );

    for revision in 1..=128_u64 {
        store
            .enqueue_outbox(&OutboxDraft {
                logical_outbox_id: logical_stream.clone(),
                revision,
                txn_id: transaction_id(&logical_stream, revision)?,
                room_id: room_id.clone(),
                kind: OutboxKind::TextDelta,
                payload: b"x".to_vec(),
                binding_revision: 1,
                generation: 1,
                created_at_ms: 20 + revision,
            })
            .await?;
    }
    let final_revision = 129;
    let finalized = store
        .enqueue_outbox(&OutboxDraft {
            logical_outbox_id: logical_stream.clone(),
            revision: final_revision,
            txn_id: transaction_id(&logical_stream, final_revision)?,
            room_id: room_id.clone(),
            kind: OutboxKind::Final,
            payload: b"EXACT-BURST-FINAL".to_vec(),
            binding_revision: 1,
            generation: 1,
            created_at_ms: 149,
        })
        .await?;
    let OutboxDisposition::Coalesced(finalized) = finalized else {
        return Err("burst final did not close the pending stream".into());
    };
    assert_eq!(finalized.kind, OutboxKind::Final);
    assert_eq!(finalized.payload, b"EXACT-BURST-FINAL");
    assert_eq!(finalized.logical_txn_count, 129);
    assert_eq!(store.pending_outbox(/*limit*/ 10).await?.len(), 1);

    let claimed = store
        .claim_outbox(/*now_ms*/ 149, /*lease_ms*/ 30, /*limit*/ 10)
        .await?;
    assert_eq!(claimed.len(), 1);
    assert!(claimed[0].replaces_event_id.is_none());
    let root_event = event("$matrix-stream-root")?;
    store
        .mark_outbox_sent(
            &claimed[0].stable_txn_id,
            claimed[0].attempts,
            &root_event,
            /*now_ms*/ 150,
        )
        .await?;

    let edit_revision = 130;
    store
        .enqueue_outbox(&OutboxDraft {
            logical_outbox_id: logical_stream.clone(),
            revision: edit_revision,
            txn_id: transaction_id(&logical_stream, edit_revision)?,
            room_id: room_id.clone(),
            kind: OutboxKind::Final,
            payload: b"EXACT-CORRECTED-FINAL".to_vec(),
            binding_revision: 1,
            generation: 1,
            created_at_ms: 160,
        })
        .await?;
    let edit = store
        .claim_outbox(/*now_ms*/ 160, /*lease_ms*/ 30, /*limit*/ 10)
        .await?;
    assert_eq!(edit.len(), 1);
    assert_eq!(edit[0].payload, b"EXACT-CORRECTED-FINAL");
    assert_eq!(edit[0].replaces_event_id.as_ref(), Some(&root_event));
    Ok(())
}

#[tokio::test]
async fn ten_thousand_deltas_are_bounded_and_final_is_exact() -> TestResult {
    let diagnostic_started = std::time::Instant::now();
    let diagnostic = |phase: &str, completed: u64| {
        use std::io::Write as _;

        let _ = writeln!(
            std::io::stderr(),
            "matrix_10k phase={phase} completed_deltas={completed} elapsed_ms={}",
            diagnostic_started.elapsed().as_millis()
        );
    };
    diagnostic("start", /*completed*/ 0);
    let temp = TempDir::new()?;
    let agent_id = agent(FIRST_AGENT)?;
    let layout = layout(&temp, &agent_id)?;
    diagnostic("open_before", /*completed*/ 0);
    let store = MatrixDurableStore::open(
        &layout,
        MatrixDurableConfig {
            delta_coalesce_window_ms: 150,
            max_delta_batch_bytes: 256,
            event_capacity: 65_536,
        },
    )
    .await?;
    diagnostic("open_after", /*completed*/ 0);
    let room_id = room("!bounded:example.test")?;
    diagnostic("bind_before", /*completed*/ 0);
    bind_room(
        &store,
        &room_id,
        &user("@agent:example.test")?,
        /*at_ms*/ 10,
    )
    .await?;
    diagnostic("bind_after", /*completed*/ 0);

    let logical_delta = protocol_outbox_id(
        &agent_id,
        &room_id,
        "thread-1",
        "turn-1",
        "delta-stream",
        "text_delta",
    );
    diagnostic("loop_before", /*completed*/ 0);
    for index in 0..10_000_u64 {
        let revision = index + 1;
        let draft = OutboxDraft {
            logical_outbox_id: logical_delta.clone(),
            revision,
            txn_id: transaction_id(&logical_delta, revision)?,
            room_id: room_id.clone(),
            kind: OutboxKind::TextDelta,
            payload: vec![b'x'],
            binding_revision: 1,
            generation: 1,
            created_at_ms: 20,
        };
        store.enqueue_outbox(&draft).await?;
        if revision.is_multiple_of(/*rhs*/ 1_000) {
            diagnostic("deltas_completed", revision);
        }
    }
    diagnostic("loop_after", /*completed*/ 10_000);
    let final_draft = outbox_draft(
        &agent_id,
        &room_id,
        "final",
        OutboxKind::Final,
        b"EXACT-FINAL",
        /*created_at_ms*/ 21,
    )?;
    diagnostic("final_before", /*completed*/ 10_000);
    store.enqueue_outbox(&final_draft).await?;
    diagnostic("final_after", /*completed*/ 10_000);

    diagnostic("pending_before", /*completed*/ 10_000);
    let records = store.pending_outbox(/*limit*/ 100).await?;
    diagnostic("pending_after", /*completed*/ 10_000);
    let deltas: Vec<_> = records
        .iter()
        .filter(|record| record.kind == OutboxKind::TextDelta)
        .collect();
    assert_eq!(deltas.len(), 40);
    assert!(deltas.iter().all(|record| record.logical_txn_count <= 256));
    assert_eq!(
        deltas
            .iter()
            .map(|record| record.logical_txn_count)
            .sum::<u64>(),
        10_000
    );
    assert_eq!(
        deltas.last().expect("last cumulative delta").payload,
        vec![b'x'; 10_000]
    );
    let finals: Vec<_> = records
        .iter()
        .filter(|record| record.kind == OutboxKind::Final)
        .collect();
    assert_eq!(finals.len(), 1);
    assert_eq!(finals[0].payload, b"EXACT-FINAL");
    assert!(OutboxKind::Final.is_critical());
    diagnostic("done", /*completed*/ 10_000);
    Ok(())
}

#[tokio::test]
async fn capped_delta_replacement_renders_the_complete_prefix() -> TestResult {
    let temp = TempDir::new()?;
    let agent_id = agent(FIRST_AGENT)?;
    let layout = layout(&temp, &agent_id)?;
    let store = MatrixDurableStore::open(
        &layout,
        MatrixDurableConfig {
            delta_coalesce_window_ms: 150,
            max_delta_batch_bytes: 256,
            event_capacity: 1_024,
        },
    )
    .await?;
    let room_id = room("!complete-prefix:example.test")?;
    bind_room(
        &store,
        &room_id,
        &user("@agent:example.test")?,
        /*at_ms*/ 10,
    )
    .await?;
    let logical_delta = protocol_outbox_id(
        &agent_id,
        &room_id,
        "thread-1",
        "turn-1",
        "delta-stream",
        "text_delta",
    );

    for revision in 1..=300_u64 {
        store
            .enqueue_outbox(&OutboxDraft {
                logical_outbox_id: logical_delta.clone(),
                revision,
                txn_id: transaction_id(&logical_delta, revision)?,
                room_id: room_id.clone(),
                kind: OutboxKind::TextDelta,
                payload: vec![b'x'],
                binding_revision: 1,
                generation: 1,
                created_at_ms: 20,
            })
            .await?;
    }

    let pending = store.pending_outbox(/*limit*/ 10).await?;
    assert_eq!(pending.len(), 2);
    assert_eq!(pending[0].payload, vec![b'x'; 256]);
    assert_eq!(pending[0].logical_txn_count, 256);
    assert_eq!(pending[1].payload, vec![b'x'; 300]);
    assert_eq!(pending[1].logical_txn_count, 44);

    let root = store
        .claim_outbox(/*now_ms*/ 170, /*lease_ms*/ 30, /*limit*/ 10)
        .await?;
    assert_eq!(root.len(), 1);
    assert!(root[0].replaces_event_id.is_none());
    let root_event_id = event("$complete-prefix-root")?;
    store
        .mark_outbox_sent(
            &root[0].stable_txn_id,
            root[0].attempts,
            &root_event_id,
            /*now_ms*/ 171,
        )
        .await?;

    let replacement = store
        .claim_outbox(/*now_ms*/ 171, /*lease_ms*/ 30, /*limit*/ 10)
        .await?;
    assert_eq!(replacement.len(), 1);
    assert_eq!(replacement[0].payload, vec![b'x'; 300]);
    assert_eq!(
        replacement[0].replaces_event_id.as_ref(),
        Some(&root_event_id)
    );
    Ok(())
}

#[tokio::test]
async fn stable_matrix_plane_recovers_across_agentd_generation_rollover() -> TestResult {
    let temp = TempDir::new()?;
    let agent_id = agent(FIRST_AGENT)?;
    let layout = layout(&temp, &agent_id)?;
    let room_id = room("!rollover:example.test")?;
    let committed_event = event("$committed-before-dispatch")?;
    let store = MatrixDurableStore::open(&layout, MatrixDurableConfig::default()).await?;
    bind_room(
        &store,
        &room_id,
        &user("@agent:example.test")?,
        /*at_ms*/ 10,
    )
    .await?;

    // agentd spawn generation 1 dies after Matrix commit but before Core
    // dispatch. The Matrix plane remains generation 1 by design.
    store
        .ingest_inbox(&inbox_draft(
            committed_event.clone(),
            room_id.clone(),
            b"committed before dispatch",
            /*at_ms*/ 20,
        )?)
        .await?;

    // It also dies after claiming a stable outbound transaction but before
    // the Matrix send acknowledgement is committed.
    let outbox = outbox_draft(
        &agent_id,
        &room_id,
        "rollover-outbox",
        OutboxKind::Terminal,
        b"terminal survives rollover",
        /*created_at_ms*/ 22,
    )?;
    store.enqueue_outbox(&outbox).await?;
    let first_claim = store
        .claim_outbox(/*now_ms*/ 23, /*lease_ms*/ 5, /*limit*/ 10)
        .await?;
    assert_eq!(first_claim.len(), 1);
    let stable_txn_id = first_claim[0].stable_txn_id.clone();
    store.close().await;

    // agentd spawn generation 2 attaches to the same stable Matrix plane.
    // Neither cursor nor durable work is rebound to the execution lease.
    let reopened = MatrixDurableStore::open(&layout, MatrixDurableConfig::default()).await?;
    let pending = reopened.pending_inbox(/*limit*/ 10).await?;
    assert_eq!(pending.len(), 1);
    assert_eq!(pending[0].event_id, committed_event);
    assert_eq!(pending[0].generation, 1);
    let retry = reopened
        .claim_outbox(/*now_ms*/ 28, /*lease_ms*/ 5, /*limit*/ 10)
        .await?;
    assert_eq!(retry.len(), 1);
    assert_eq!(retry[0].stable_txn_id, stable_txn_id);
    assert_eq!(retry[0].attempts, 2);
    assert_eq!(retry[0].generation, 1);
    Ok(())
}

#[tokio::test]
async fn crash_reopen_reconciles_dispatch_and_expired_outbox_lease() -> TestResult {
    let temp = TempDir::new()?;
    let agent_id = agent(FIRST_AGENT)?;
    let layout = layout(&temp, &agent_id)?;
    let room_id = room("!recovery:example.test")?;
    let event_id = event("$recover-event")?;
    let store = MatrixDurableStore::open(&layout, MatrixDurableConfig::default()).await?;
    bind_room(
        &store,
        &room_id,
        &user("@agent:example.test")?,
        /*at_ms*/ 10,
    )
    .await?;
    let project_id = prepare_room_project(
        &store, &agent_id, &room_id, /*thread_id*/ None, /*at_ms*/ 11,
    )
    .await?;
    store
        .ingest_inbox(&inbox_draft(
            event_id.clone(),
            room_id.clone(),
            b"recover me",
            /*at_ms*/ 20,
        )?)
        .await?;
    let begun = store
        .begin_inbox_dispatch(&event_id, /*begun_at_ms*/ 22)
        .await?;
    assert_eq!(
        begun.client_user_message_id,
        client_user_message_id(&agent_id, &room_id, &event_id)
    );
    assert_eq!(begun.state, InboxDispatchState::Begun);
    assert_eq!(begun.project_id, project_id);
    assert!(begun.thread_id.is_none());

    let outbox = outbox_draft(
        &agent_id,
        &room_id,
        "recover-outbox",
        OutboxKind::Terminal,
        b"terminal",
        /*created_at_ms*/ 23,
    )?;
    store.enqueue_outbox(&outbox).await?;
    let first_claim = store
        .claim_outbox(/*now_ms*/ 24, /*lease_ms*/ 5, /*limit*/ 10)
        .await?;
    assert_eq!(first_claim.len(), 1);
    assert_eq!(first_claim[0].attempts, 1);
    store.close().await;

    let reopened = MatrixDurableStore::open(&layout, MatrixDurableConfig::default()).await?;
    let pending = reopened.pending_dispatches(/*limit*/ 10).await?;
    assert_eq!(pending.len(), 1);
    assert_eq!(pending[0], begun);
    let queued = InboxQueuedDraft {
        event_id: event_id.clone(),
        client_user_message_id: begun.client_user_message_id.clone(),
        project_id: project_id.clone(),
        thread_id: "thread-recovered".to_string(),
        queued_submission_id: "queued-recovered".to_string(),
        queued_at_ms: 30,
    };
    let queued_record = reopened.record_inbox_queued(&queued).await?;
    assert_eq!(queued_record.state, InboxDispatchState::Queued);
    assert_eq!(
        reopened.record_inbox_queued(&queued).await?.state,
        InboxDispatchState::Queued
    );
    let admission = InboxAdmissionDraft {
        event_id: event_id.clone(),
        client_user_message_id: begun.client_user_message_id.clone(),
        project_id: project_id.clone(),
        thread_id: "thread-recovered".to_string(),
        queued_submission_id: Some("queued-recovered".to_string()),
        turn_id: "turn-recovered".to_string(),
        admitted_at_ms: 40,
    };
    assert_eq!(
        reopened
            .complete_inbox_dispatch(&admission, /*completed_at_ms*/ 41)
            .await,
        Err(MatrixDurableError::Conflict),
        "queued work must never masquerade as an admitted turn"
    );
    let mut conflicting_queued = queued.clone();
    conflicting_queued.thread_id = "other-thread".to_string();
    assert_eq!(
        reopened.record_inbox_queued(&conflicting_queued).await,
        Err(MatrixDurableError::Conflict)
    );
    assert_eq!(
        reopened
            .room_thread(&room_id, /*binding_revision*/ 1, /*generation*/ 1)
            .await?
            .ok_or("missing room thread")?
            .thread_id
            .as_deref(),
        Some("thread-recovered")
    );
    let second_claim = reopened
        .claim_outbox(/*now_ms*/ 30, /*lease_ms*/ 5, /*limit*/ 10)
        .await?;
    assert_eq!(second_claim.len(), 1);
    assert_eq!(second_claim[0].attempts, 2);
    reopened
        .mark_outbox_retry(
            &outbox.txn_id,
            /*expected_attempt*/ 2,
            /*now_ms*/ 31,
            /*next_attempt_at_ms*/ 40,
        )
        .await?;
    reopened.close().await;

    let reopened = MatrixDurableStore::open(&layout, MatrixDurableConfig::default()).await?;
    assert_eq!(
        reopened.pending_dispatches(/*limit*/ 10).await?[0].state,
        InboxDispatchState::Queued
    );
    let admitted = reopened.record_inbox_admitted(&admission).await?;
    assert_eq!(admitted.state, InboxDispatchState::Admitted);
    reopened
        .advance_turn_recovery_cursor(&admitted, /*expected*/ None, Some("live-turn-cursor"))
        .await?;
    reopened.close().await;

    let reopened = MatrixDurableStore::open(&layout, MatrixDurableConfig::default()).await?;
    assert_eq!(
        reopened.pending_dispatches(/*limit*/ 10).await?[0].state,
        InboxDispatchState::Admitted
    );
    let completed = reopened
        .complete_inbox_dispatch(&admission, /*completed_at_ms*/ 42)
        .await?;
    assert_eq!(completed.state, InboxDispatchState::Completed);
    let fixture_pool = codex_state::SqliteConfig::new_for_testing(
        codex_utils_absolute_path::AbsolutePathBuf::try_from(temp.path())?,
    )
    .open_read_only_pool(reopened.path())
    .await?;
    assert_eq!(
        sqlx::query_scalar::<_, i64>("SELECT COUNT(*) FROM matrix_turn_recovery")
            .fetch_one(&fixture_pool)
            .await?,
        0
    );
    fixture_pool.close().await;
    assert!(reopened.pending_dispatches(/*limit*/ 10).await?.is_empty());
    assert!(reopened.pending_inbox(/*limit*/ 10).await?.is_empty());
    let persisted = reopened
        .inbox_dispatch(&event_id)
        .await?
        .ok_or("missing completed dispatch")?;
    assert_eq!(persisted, completed);
    let retried = reopened
        .outbox_for_txn(&outbox.txn_id)
        .await?
        .ok_or("missing retry outbox")?;
    assert_eq!(retried.state, OutboxState::RetryScheduled);
    assert_eq!(retried.attempts, 2);
    let metrics = reopened.queue_metrics(/*now_ms*/ 50).await?;
    assert_eq!(metrics.pending_dispatch_depth, 0);
    assert_eq!(metrics.pending_outbox_depth, 1);
    assert_eq!(metrics.oldest_outbox_age_ms, Some(27));
    Ok(())
}

#[tokio::test]
async fn cursor_gap_requires_snapshot_then_resumes_exactly() -> TestResult {
    let temp = TempDir::new()?;
    let agent_id = agent(FIRST_AGENT)?;
    let layout = layout(&temp, &agent_id)?;
    let store = MatrixDurableStore::open(
        &layout,
        MatrixDurableConfig {
            delta_coalesce_window_ms: 150,
            max_delta_batch_bytes: 256,
            event_capacity: 4,
        },
    )
    .await?;
    let room_id = room("!cursor:example.test")?;
    bind_room(
        &store,
        &room_id,
        &user("@agent:example.test")?,
        /*at_ms*/ 10,
    )
    .await?;
    prepare_room_project(
        &store,
        &agent_id,
        &room_id,
        Some("thread-1"),
        /*at_ms*/ 11,
    )
    .await?;
    for index in 0..5_u64 {
        store
            .ingest_inbox(&inbox_draft(
                event(format!("$cursor-{index}").as_str())?,
                room_id.clone(),
                b"event",
                20 + index,
            )?)
            .await?;
    }
    let gap = store
        .read_changes(/*after_cursor*/ 0, /*limit*/ 100)
        .await?;
    assert!(gap.gap);
    assert!(gap.events.is_empty());

    let snapshot = store.snapshot(/*now_ms*/ 100, /*queue_limit*/ 100).await?;
    assert_eq!(snapshot.pending_inbox.len(), 5);
    assert_eq!(snapshot.room_threads.len(), 1);
    let final_draft = outbox_draft(
        &agent_id,
        &room_id,
        "after-snapshot",
        OutboxKind::Final,
        b"after",
        /*created_at_ms*/ 101,
    )?;
    store.enqueue_outbox(&final_draft).await?;
    let resumed = store.read_changes(snapshot.cursor, /*limit*/ 100).await?;
    assert!(!resumed.gap);
    assert_eq!(resumed.events.len(), 1);
    assert_eq!(resumed.events[0].txn_id, Some(final_draft.txn_id));
    Ok(())
}

#[tokio::test]
async fn pending_approval_is_owner_local_fenced_and_restart_safe() -> TestResult {
    let temp = TempDir::new()?;
    let first = agent(FIRST_AGENT)?;
    let second = agent(SECOND_AGENT)?;
    let first_store =
        MatrixDurableStore::open(&layout(&temp, &first)?, MatrixDurableConfig::default()).await?;
    let second_store =
        MatrixDurableStore::open(&layout(&temp, &second)?, MatrixDurableConfig::default()).await?;
    let draft = pending_approval_draft(
        "approval-control",
        /*generation*/ 7,
        "matrixd-incarnation-1",
        /*created_at_ms*/ 100,
    );
    let stored = first_store.store_pending_approval(&draft).await?;
    assert_eq!(stored.approval, draft.approval);
    assert_eq!(
        first_store.store_pending_approval(&draft).await?,
        stored,
        "an exact projector replay is idempotent"
    );
    assert!(
        second_store
            .control_snapshot()
            .await?
            .pending_approvals
            .is_empty()
    );

    assert_eq!(
        first_store
            .begin_pending_approval_resolution(
                "approval-control",
                /*attached_agent_generation*/ 8,
                "matrixd-incarnation-1",
                LocalApprovalDecision::Accept,
                /*resolving_at_ms*/ 101,
            )
            .await,
        Err(MatrixDurableError::Conflict),
        "another attached Agent generation cannot resolve the request"
    );
    let resolving = first_store
        .begin_pending_approval_resolution(
            "approval-control",
            /*attached_agent_generation*/ 7,
            "matrixd-incarnation-1",
            LocalApprovalDecision::Accept,
            /*resolving_at_ms*/ 101,
        )
        .await?;
    assert_eq!(
        resolving.resolution_decision,
        Some(LocalApprovalDecision::Accept)
    );
    first_store.close().await;
    let first_store =
        MatrixDurableStore::open(&layout(&temp, &first)?, MatrixDurableConfig::default()).await?;
    assert_eq!(
        first_store
            .pending_approval("approval-control")
            .await?
            .ok_or("missing durable approval")?,
        resolving
    );
    assert_eq!(
        first_store
            .begin_pending_approval_resolution(
                "approval-control",
                /*attached_agent_generation*/ 7,
                "matrixd-incarnation-1",
                LocalApprovalDecision::Accept,
                /*resolving_at_ms*/ 102,
            )
            .await?,
        resolving,
        "a crash-window retry may only repeat the already-persisted decision"
    );
    assert_eq!(
        first_store
            .begin_pending_approval_resolution(
                "approval-control",
                /*attached_agent_generation*/ 7,
                "matrixd-incarnation-1",
                LocalApprovalDecision::Decline,
                /*resolving_at_ms*/ 102,
            )
            .await,
        Err(MatrixDurableError::Conflict)
    );
    first_store
        .complete_pending_approval_resolution(
            "approval-control",
            /*attached_agent_generation*/ 7,
            "matrixd-incarnation-1",
            LocalApprovalDecision::Accept,
            /*resolved_at_ms*/ 102,
        )
        .await?;
    let stale = pending_approval_draft(
        "approval-stale",
        /*generation*/ 7,
        "matrixd-incarnation-1",
        /*created_at_ms*/ 103,
    );
    first_store.store_pending_approval(&stale).await?;
    first_store
        .begin_pending_approval_resolution(
            "approval-stale",
            /*attached_agent_generation*/ 7,
            "matrixd-incarnation-1",
            LocalApprovalDecision::Accept,
            /*resolving_at_ms*/ 103,
        )
        .await?;
    assert_eq!(
        first_store
            .fence_stale_pending_approvals(
                /*attached_agent_generation*/ 7,
                "matrixd-incarnation-2",
                /*fenced_at_ms*/ 104
            )
            .await?,
        0,
        "same-generation restart must transfer rather than discard pending authority"
    );
    let rebound = first_store
        .pending_approval("approval-stale")
        .await?
        .ok_or("missing rebound approval")?;
    assert_eq!(rebound.process_incarnation, "matrixd-incarnation-2");
    assert_eq!(
        rebound.resolution_decision,
        Some(LocalApprovalDecision::Accept),
        "crash-before-remote-send must preserve the only retryable decision"
    );
    assert_eq!(
        first_store
            .begin_pending_approval_resolution(
                "approval-stale",
                /*attached_agent_generation*/ 7,
                "matrixd-incarnation-1",
                LocalApprovalDecision::Accept,
                /*resolving_at_ms*/ 105,
            )
            .await,
        Err(MatrixDurableError::Conflict),
        "the old incarnation must be fenced after transfer"
    );
    assert_eq!(
        first_store
            .begin_pending_approval_resolution(
                "approval-stale",
                /*attached_agent_generation*/ 7,
                "matrixd-incarnation-2",
                LocalApprovalDecision::Decline,
                /*resolving_at_ms*/ 105,
            )
            .await,
        Err(MatrixDurableError::Conflict),
        "a restart cannot change the persisted crash-window decision"
    );
    first_store
        .complete_pending_approval_resolution(
            "approval-stale",
            /*attached_agent_generation*/ 7,
            "matrixd-incarnation-2",
            LocalApprovalDecision::Accept,
            /*resolved_at_ms*/ 105,
        )
        .await?;

    let old_generation = pending_approval_draft(
        "approval-old-generation",
        /*generation*/ 6,
        "matrixd-incarnation-old",
        /*created_at_ms*/ 106,
    );
    first_store.store_pending_approval(&old_generation).await?;
    assert_eq!(
        first_store
            .fence_stale_pending_approvals(
                /*attached_agent_generation*/ 7,
                "matrixd-incarnation-2",
                /*fenced_at_ms*/ 107
            )
            .await?,
        1,
        "a request attached to another Agent generation must be terminated"
    );
    assert!(
        first_store
            .pending_approval("approval-old-generation")
            .await?
            .is_none()
    );
    let events = first_store
        .read_control_events(/*after_cursor*/ 0, /*limit*/ 16)
        .await?
        .batch;
    assert_eq!(events.events.len(), 7);
    assert!(matches!(
        events.events[0].kind,
        MatrixdEventKind::ApprovalPending { .. }
    ));
    assert!(matches!(
        events.events[1].kind,
        MatrixdEventKind::ApprovalResolved { .. }
    ));
    assert!(matches!(
        events.events[2].kind,
        MatrixdEventKind::ApprovalPending { .. }
    ));
    assert!(matches!(
        events.events[3].kind,
        MatrixdEventKind::ApprovalPending { .. }
    ));
    assert!(matches!(
        events.events[4].kind,
        MatrixdEventKind::ApprovalResolved { .. }
    ));
    assert!(matches!(
        events.events[5].kind,
        MatrixdEventKind::ApprovalPending { .. }
    ));
    assert!(matches!(
        events.events[6].kind,
        MatrixdEventKind::ApprovalResolved { .. }
    ));
    Ok(())
}

#[tokio::test]
async fn server_resolved_notification_closes_local_completion_crash_window() -> TestResult {
    let temp = TempDir::new()?;
    let agent_id = agent(FIRST_AGENT)?;
    let store =
        MatrixDurableStore::open(&layout(&temp, &agent_id)?, MatrixDurableConfig::default())
            .await?;
    let mut draft = pending_approval_draft(
        "approval-server-resolved",
        /*generation*/ 7,
        "matrixd-incarnation-1",
        /*created_at_ms*/ 100,
    );
    draft.request_id_json = "18".to_string();
    store.store_pending_approval(&draft).await?;
    store
        .begin_pending_approval_resolution(
            "approval-server-resolved",
            /*attached_agent_generation*/ 7,
            "matrixd-incarnation-1",
            LocalApprovalDecision::Accept,
            /*resolving_at_ms*/ 101,
        )
        .await?;
    assert_eq!(
        store
            .fence_stale_pending_approvals(
                /*attached_agent_generation*/ 7,
                "matrixd-incarnation-2",
                /*fenced_at_ms*/ 102
            )
            .await?,
        0,
        "same-generation restart must inherit remote-success reconciliation state"
    );

    assert_eq!(
        store
            .reconcile_server_request_resolved(
                "18",
                "wrong-thread",
                /*attached_agent_generation*/ 7,
                "matrixd-incarnation-2",
                /*resolved_at_ms*/ 103,
            )
            .await,
        Err(MatrixDurableError::Conflict),
        "a resolved notification cannot terminalize another thread's request"
    );
    assert_eq!(
        store
            .reconcile_server_request_resolved(
                "18",
                "thread-control",
                /*attached_agent_generation*/ 7,
                "matrixd-incarnation-1",
                /*resolved_at_ms*/ 103,
            )
            .await,
        Err(MatrixDurableError::Conflict),
        "the crashed incarnation cannot reconcile after authority transfer"
    );
    let reconciled = store
        .reconcile_server_request_resolved(
            "18",
            "thread-control",
            /*attached_agent_generation*/ 7,
            "matrixd-incarnation-2",
            /*resolved_at_ms*/ 104,
        )
        .await?
        .ok_or("resolved notification did not find pending request")?;
    assert_eq!(
        reconciled.resolution_decision,
        Some(LocalApprovalDecision::Accept)
    );
    assert!(
        store
            .pending_approval("approval-server-resolved")
            .await?
            .is_none()
    );
    assert!(
        store
            .reconcile_server_request_resolved(
                "18",
                "thread-control",
                /*attached_agent_generation*/ 7,
                "matrixd-incarnation-2",
                /*resolved_at_ms*/ 105,
            )
            .await?
            .is_none(),
        "duplicate authoritative resolution must be an idempotent no-op"
    );
    Ok(())
}

#[tokio::test]
async fn control_cursor_gap_resets_to_snapshot_and_active_turn_is_paired() -> TestResult {
    let temp = TempDir::new()?;
    let agent_id = agent(FIRST_AGENT)?;
    let store = MatrixDurableStore::open(
        &layout(&temp, &agent_id)?,
        MatrixDurableConfig {
            event_capacity: 2,
            ..MatrixDurableConfig::default()
        },
    )
    .await?;
    store
        .record_turn_started("thread-1", "turn-1", /*recorded_at_ms*/ 10)
        .await?;
    store
        .record_turn_completed("thread-1", "turn-1", /*recorded_at_ms*/ 11)
        .await?;
    store
        .record_turn_started("thread-2", "turn-2", /*recorded_at_ms*/ 12)
        .await?;
    let gap = store
        .read_control_events(/*after_cursor*/ 0, /*limit*/ 16)
        .await?
        .batch;
    assert!(gap.gap);
    assert!(gap.events.is_empty());
    assert_eq!(gap.next_cursor, 0);

    let snapshot = store.control_snapshot().await?;
    assert_eq!(snapshot.cursor, 3);
    assert_eq!(snapshot.active_thread_id.as_deref(), Some("thread-2"));
    assert_eq!(snapshot.active_turn_id.as_deref(), Some("turn-2"));
    store
        .record_turn_completed("thread-2", "turn-2", /*recorded_at_ms*/ 13)
        .await?;
    let resumed = store
        .read_control_events(snapshot.cursor, /*limit*/ 16)
        .await?
        .batch;
    assert!(!resumed.gap);
    assert_eq!(resumed.events.len(), 1);
    assert_eq!(resumed.events[0].cursor, 4);
    let snapshot = store.control_snapshot().await?;
    assert!(snapshot.active_thread_id.is_none());
    assert!(snapshot.active_turn_id.is_none());
    Ok(())
}

#[test]
fn canonical_transaction_type_is_used_by_public_store_models() -> TestResult {
    let txn = MatrixTransactionId::parse("hepta-v1-0123456789abcdef")?;
    let _: MatrixTransactionId = txn;
    Ok(())
}

#[tokio::test]
async fn enqueue_checks_current_binding_after_exact_historical_duplicates() -> TestResult {
    let temp = TempDir::new()?;
    let agent_id = agent(FIRST_AGENT)?;
    let layout = layout(&temp, &agent_id)?;
    let store = MatrixDurableStore::open(&layout, MatrixDurableConfig::default()).await?;
    let room_id = room("!enqueue-binding:example.test")?;
    let draft = outbox_draft(
        &agent_id,
        &room_id,
        "retained-item",
        OutboxKind::Final,
        b"retained",
        20,
    )?;
    assert_eq!(
        store.enqueue_outbox(&draft).await,
        Err(MatrixDurableError::AccessDenied)
    );
    bind_room(&store, &room_id, &user("@agent:example.test")?, 10).await?;
    for (revision, generation, expected) in [
        (2, 1, MatrixDurableError::AccessDenied),
        (1, 2, MatrixDurableError::AccessDenied),
        (u64::MAX, 1, MatrixDurableError::Invalid),
        (1, u64::MAX, MatrixDurableError::Invalid),
    ] {
        let mut rejected = draft.clone();
        rejected.binding_revision = revision;
        rejected.generation = generation;
        assert_eq!(store.enqueue_outbox(&rejected).await, Err(expected));
    }
    assert!(store.pending_outbox(10).await?.is_empty());
    assert!(matches!(
        store.enqueue_outbox(&draft).await?,
        OutboxDisposition::Enqueued(_)
    ));
    let rebind = RoomBindingDraft {
        room_id: room_id.clone(),
        agent_user_id: user("@agent:example.test")?,
        expected_revision: Some(1),
        generation: 2,
        changed_at_ms: 30,
    };
    assert_eq!(
        store.bind_room(&rebind).await,
        Err(MatrixDurableError::Conflict)
    );
    let claimed = store.claim_outbox(21, 30, 1).await?;
    assert_eq!(claimed.len(), 1);
    store
        .mark_outbox_sent(
            &claimed[0].stable_txn_id,
            claimed[0].attempts,
            &event("$retained-enqueue-item")?,
            22,
        )
        .await?;
    let binding = store.bind_room(&rebind).await?;
    assert_eq!((binding.revision, binding.generation), (2, 2));
    assert!(matches!(
        store.enqueue_outbox(&draft).await?,
        OutboxDisposition::Duplicate(_)
    ));
    let mut conflicting = draft.clone();
    conflicting.payload = b"different".to_vec();
    assert_eq!(
        store.enqueue_outbox(&conflicting).await,
        Err(MatrixDurableError::Conflict)
    );
    let mut next = outbox_draft(
        &agent_id,
        &room_id,
        "current-item",
        OutboxKind::Final,
        b"current",
        40,
    )?;
    assert_eq!(
        store.enqueue_outbox(&next).await,
        Err(MatrixDurableError::AccessDenied)
    );
    next.binding_revision = binding.revision;
    next.generation = binding.generation;
    assert!(matches!(
        store.enqueue_outbox(&next).await?,
        OutboxDisposition::Enqueued(_)
    ));
    store.close().await;
    Ok(())
}

#[tokio::test]
async fn legacy_message_index_upgrade_preserves_fragments_and_reopen() -> TestResult {
    let temp = TempDir::new()?;
    let agent_id = agent(FIRST_AGENT)?;
    let layout = layout(&temp, &agent_id)?;
    fs::create_dir_all(layout.matrix_root())?;
    let database_path = layout.matrix_root().join("matrix_1.sqlite3");
    let sqlite_home =
        codex_utils_absolute_path::AbsolutePathBuf::try_from(layout.matrix_root().to_path_buf())?;
    let sqlite = codex_state::SqliteConfig::from_sqlite_home(sqlite_home);
    let pool = sqlite.open_durable_evidence_pool(&database_path).await?;
    // Construct the actual pre-upgrade schema through its original checksummed migrations.
    sqlx::migrate!("./migrations").run_to(16, &pool).await?;
    let room_id = room("!index-upgrade:example.test")?;
    let draft = outbox_draft(
        &agent_id,
        &room_id,
        "retained-stream",
        OutboxKind::TextDelta,
        b"before",
        20,
    )?;
    let payload_sha256 = codex_hepta_contracts::Sha256Digest::for_bytes(&draft.payload);
    let mut transaction = pool.begin_with("BEGIN IMMEDIATE").await?;
    sqlx::query(
        "INSERT INTO matrix_meta (singleton, schema_version, owner_agent_id) VALUES (1, 1, ?)",
    )
    .bind(agent_id.as_str())
    .execute(&mut *transaction)
    .await?;
    sqlx::query(
        "INSERT INTO room_bindings (
            room_id, owner_agent_id, agent_user_id, revision, generation, changed_at_ms
         ) VALUES (?, ?, '@agent:example.test', 1, 1, 10)",
    )
    .bind(room_id.as_str())
    .bind(agent_id.as_str())
    .execute(&mut *transaction)
    .await?;
    let outbox_id = sqlx::query(
        "INSERT INTO outbox_messages (
            stable_txn_id, room_id, kind, payload, payload_sha256, logical_txn_count,
            binding_revision, generation, state, attempts, next_attempt_at_ms,
            lease_until_ms, created_at_ms, updated_at_ms, sent_event_id, logical_outbox_id
         ) VALUES (?, ?, 'text_delta', ?, ?, 1, 1, 1, 'pending', 0, 20, NULL, 20, 20, NULL, ?)",
    )
    .bind(draft.txn_id.as_str())
    .bind(room_id.as_str())
    .bind(&draft.payload)
    .bind(payload_sha256.as_str())
    .bind(&draft.logical_outbox_id)
    .execute(&mut *transaction)
    .await?
    .last_insert_rowid();
    sqlx::query(
        "INSERT INTO outbox_txns (
            txn_id, logical_outbox_id, revision, outbox_id, room_id, kind,
            fragment, fragment_sha256, binding_revision, generation
         ) VALUES (?, ?, 1, ?, ?, 'text_delta', ?, ?, 1, 1)",
    )
    .bind(draft.txn_id.as_str())
    .bind(&draft.logical_outbox_id)
    .bind(outbox_id)
    .bind(room_id.as_str())
    .bind(&draft.payload)
    .bind(payload_sha256.as_str())
    .execute(&mut *transaction)
    .await?;
    sqlx::query(
        "INSERT INTO change_log (kind, room_id, event_id, txn_id, recorded_at_ms)
         VALUES ('outbox_enqueued', ?, NULL, ?, 20)",
    )
    .bind(room_id.as_str())
    .bind(draft.txn_id.as_str())
    .execute(&mut *transaction)
    .await?;
    transaction.commit().await?;
    let old_index_count: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM sqlite_schema WHERE name = 'outbox_txns_by_message'",
    )
    .fetch_one(&pool)
    .await?;
    assert_eq!(old_index_count, 1);
    let previous_version: i64 = sqlx::query_scalar("SELECT MAX(version) FROM _sqlx_migrations")
        .fetch_one(&pool)
        .await?;
    assert_eq!(previous_version, 16);
    pool.close().await;

    let store = MatrixDurableStore::open(&layout, MatrixDurableConfig::default()).await?;
    let retained = store
        .outbox_for_txn(&draft.txn_id)
        .await?
        .ok_or("missing pre-upgrade fragment")?;
    assert_eq!(retained.payload, draft.payload);
    assert_eq!(retained.stable_txn_id, draft.txn_id);
    assert_eq!(retained.logical_txn_count, 1);
    assert_eq!(
        store.enqueue_outbox(&draft).await?,
        OutboxDisposition::Duplicate(retained)
    );
    let mut conflicting = draft.clone();
    conflicting.payload = b"changed".to_vec();
    assert_eq!(
        store.enqueue_outbox(&conflicting).await,
        Err(MatrixDurableError::Conflict)
    );
    assert_eq!(
        store.next_outbox_revision(&draft.logical_outbox_id).await?,
        2
    );
    let mut next = draft.clone();
    next.revision = 2;
    next.txn_id = transaction_id(&next.logical_outbox_id, next.revision)?;
    next.payload = b"after".to_vec();
    next.created_at_ms = 21;
    assert!(matches!(
        store.enqueue_outbox(&next).await?,
        OutboxDisposition::Coalesced(_)
    ));
    let combined = store
        .outbox_for_txn(&next.txn_id)
        .await?
        .ok_or("missing post-upgrade fragment")?;
    assert_eq!(combined.payload, b"beforeafter");
    assert_eq!(combined.logical_txn_count, 2);
    assert_eq!(combined.stable_txn_id, draft.txn_id);
    let changes = store.read_changes(0, 10).await?;
    assert!(!changes.gap);
    assert_eq!(changes.events.len(), 2);
    assert_eq!(changes.events[0].txn_id.as_ref(), Some(&draft.txn_id));
    assert_eq!(changes.events[1].txn_id.as_ref(), Some(&next.txn_id));
    store.close().await;

    let store = MatrixDurableStore::open(&layout, MatrixDurableConfig::default()).await?;
    assert_eq!(store.outbox_for_txn(&next.txn_id).await?, Some(combined));
    assert!(matches!(
        store.enqueue_outbox(&draft).await?,
        OutboxDisposition::Duplicate(_)
    ));
    assert_eq!(
        store.next_outbox_revision(&draft.logical_outbox_id).await?,
        3
    );
    store.close().await;
    let pool = sqlite.open_durable_evidence_pool(&database_path).await?;
    let old_index_count: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM sqlite_schema WHERE name = 'outbox_txns_by_message'",
    )
    .fetch_one(&pool)
    .await?;
    assert_eq!(old_index_count, 0);
    let length_index_count: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM sqlite_schema
         WHERE name = 'outbox_txns_fragment_bytes_by_message' AND type = 'index'",
    )
    .fetch_one(&pool)
    .await?;
    assert_eq!(length_index_count, 1);
    let unique_index_count: i64 = sqlx::query_scalar(
        "SELECT COUNT(*) FROM pragma_index_list('outbox_txns') WHERE \"unique\" = 1",
    )
    .fetch_one(&pool)
    .await?;
    assert_eq!(unique_index_count, 2);
    let fragment_bytes: i64 = sqlx::query_scalar(
        "SELECT COALESCE(SUM(length(fragment)), 0) FROM outbox_txns WHERE outbox_id = ?",
    )
    .bind(outbox_id)
    .fetch_one(&pool)
    .await?;
    assert_eq!(fragment_bytes, 11);
    let applied: i64 =
        sqlx::query_scalar("SELECT success FROM _sqlx_migrations WHERE version = 20")
            .fetch_one(&pool)
            .await?;
    assert_eq!(applied, 1);
    assert_eq!(
        sqlx::query_scalar::<_, i64>("PRAGMA synchronous")
            .fetch_one(&pool)
            .await?,
        2
    );
    assert_eq!(
        sqlx::query_scalar::<_, i64>("PRAGMA foreign_keys")
            .fetch_one(&pool)
            .await?,
        1
    );
    assert_eq!(
        sqlx::query_scalar::<_, String>("PRAGMA journal_mode")
            .fetch_one(&pool)
            .await?,
        "wal"
    );
    pool.close().await;
    Ok(())
}
