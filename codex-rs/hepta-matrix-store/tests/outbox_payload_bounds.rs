use std::error::Error;
use std::fs;

use codex_hepta_contracts::AgentId;
use codex_hepta_matrix_protocol::MatrixRoomId;
use codex_hepta_matrix_protocol::MatrixUserId;
use codex_hepta_matrix_protocol::transaction_id;
use codex_hepta_matrix_store::MatrixDurableConfig;
use codex_hepta_matrix_store::MatrixDurableError;
use codex_hepta_matrix_store::MatrixDurableStore;
use codex_hepta_matrix_store::OutboxDisposition;
use codex_hepta_matrix_store::OutboxDraft;
use codex_hepta_matrix_store::OutboxKind;
use codex_hepta_matrix_store::RoomBindingDraft;
use codex_hepta_paths::HeptaAgentLayout;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;
use tempfile::TempDir;

type TestResult<T = ()> = Result<T, Box<dyn Error>>;

fn payload_config() -> MatrixDurableConfig {
    // Preserve the original 64 KiB fragment workload while selecting its
    // supported batch size explicitly. The default now rejects fragments
    // larger than 16 KiB before cumulative-prefix coalescing is reached.
    MatrixDurableConfig {
        max_delta_batch_bytes: 64 * 1024,
        ..MatrixDurableConfig::default()
    }
}

async fn fixture() -> TestResult<(TempDir, HeptaAgentLayout, MatrixDurableStore, MatrixRoomId)> {
    let temp = TempDir::new()?;
    let root = temp.path().join("fleet");
    fs::create_dir_all(&root)?;
    let agent = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?;
    let layout = HeptaFleetRoot::parse(root.canonicalize()?)?
        .layout()
        .agent(&agent);
    let store = MatrixDurableStore::open(&layout, payload_config()).await?;
    let room = MatrixRoomId::parse("!adversarial-outbox:example.test")?;
    store
        .bind_room(&RoomBindingDraft {
            room_id: room.clone(),
            agent_user_id: MatrixUserId::parse("@agent:example.test")?,
            expected_revision: None,
            generation: 1,
            changed_at_ms: 1,
        })
        .await?;
    Ok((temp, layout, store, room))
}

fn draft(
    room: &MatrixRoomId,
    stream: &str,
    revision: u64,
    kind: OutboxKind,
    payload: Vec<u8>,
    created_at_ms: u64,
) -> TestResult<OutboxDraft> {
    Ok(OutboxDraft {
        logical_outbox_id: stream.to_string(),
        revision,
        txn_id: transaction_id(stream, revision)?,
        room_id: room.clone(),
        kind,
        payload,
        binding_revision: 1,
        generation: 1,
        created_at_ms,
    })
}

#[tokio::test]
async fn coalescing_checks_the_full_prefix_and_rolls_back_an_oversize_fragment() -> TestResult {
    let (_temp, layout, store, room) = fixture().await?;
    let chunk_bytes = 64 * 1024;
    let max_payload_bytes = 1024 * 1024;
    for revision in 1..=17 {
        let bytes = match revision {
            1..=15 => chunk_bytes,
            16 => chunk_bytes / 2,
            17 => 1,
            _ => unreachable!(),
        };
        store
            .enqueue_outbox(&draft(
                &room,
                "bounded-prefix",
                revision,
                OutboxKind::TextDelta,
                vec![b'x'; bytes],
                revision * 1_000,
            )?)
            .await?;
    }
    let before = store
        .snapshot(/*now_ms*/ 17_001, /*queue_limit*/ 20)
        .await?;
    let mut next = draft(
        &room,
        "bounded-prefix",
        /*revision*/ 18,
        OutboxKind::TextDelta,
        vec![b'x'; chunk_bytes / 2],
        /*created_at_ms*/ 17_001,
    )?;
    assert_eq!(
        store.enqueue_outbox(&next).await,
        Err(MatrixDurableError::Invalid)
    );
    assert_eq!(
        store
            .snapshot(/*now_ms*/ 17_001, /*queue_limit*/ 20)
            .await?,
        before
    );
    assert_eq!(store.next_outbox_revision("bounded-prefix").await?, 18);

    next.payload.pop();
    let OutboxDisposition::Coalesced(full) = store.enqueue_outbox(&next).await? else {
        return Err("exactly bounded prefix was not coalesced".into());
    };
    assert_eq!(full.payload, vec![b'x'; max_payload_bytes]);
    let committed = store
        .snapshot(/*now_ms*/ 17_001, /*queue_limit*/ 20)
        .await?;
    store.close().await;
    let reopened = MatrixDurableStore::open(&layout, payload_config()).await?;
    assert_eq!(
        reopened
            .snapshot(/*now_ms*/ 17_001, /*queue_limit*/ 20)
            .await?,
        committed
    );
    assert_eq!(
        reopened
            .enqueue_outbox(&draft(
                &room,
                "bounded-prefix",
                /*revision*/ 19,
                OutboxKind::TextDelta,
                vec![b'x'],
                /*created_at_ms*/ 17_002,
            )?)
            .await,
        Err(MatrixDurableError::Invalid)
    );
    assert_eq!(
        reopened
            .snapshot(/*now_ms*/ 17_001, /*queue_limit*/ 20)
            .await?,
        committed
    );
    Ok(())
}

