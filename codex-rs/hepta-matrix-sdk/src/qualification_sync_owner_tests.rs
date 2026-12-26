//! Exercise the real SDK entry when another sync call already owns its fence.

use std::future::Future;
use std::future::poll_fn;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use std::task::Poll;
use std::time::Duration;

use codex_hepta_contracts::AgentId;
use codex_hepta_matrix_protocol::MATRIX_BINDING_SCHEMA_VERSION;
use codex_hepta_matrix_protocol::MatrixBindingV1;
use codex_hepta_matrix_protocol::MatrixDeviceId;
use codex_hepta_matrix_protocol::MatrixEventId;
use codex_hepta_matrix_protocol::MatrixHomeserverUrl;
use codex_hepta_matrix_protocol::MatrixRoomId;
use codex_hepta_matrix_protocol::MatrixTransactionId;
use codex_hepta_matrix_protocol::MatrixUserId;
use codex_hepta_matrix_store::MatrixDurableConfig;
use codex_hepta_matrix_store::MatrixDurableStore;
use codex_hepta_matrix_store::OutboxKind;
use codex_hepta_matrix_store::OutboxRecord;
use codex_hepta_matrix_store::OutboxState;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;

use super::MatrixSdkClient;
use super::MatrixSdkError;
use crate::MatrixIngress;
use crate::MatrixSdkPaths;
use crate::MatrixSidecarConfig;
use crate::qualification::SyncAcknowledgementGate;
use crate::qualification::arm_post_send_pre_mark_ack_drop_once;
use crate::qualification::consume_post_send_pre_mark_ack_drop;

#[tokio::test]
async fn rejected_concurrent_sync_cannot_release_the_owning_cycles_barrier()
-> Result<(), Box<dyn std::error::Error>> {
    let temp = tempfile::tempdir()?;
    let agent_id = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?;
    let layout = HeptaFleetRoot::parse(temp.path().canonicalize()?)?
        .layout()
        .agent(&agent_id);
    let room_id = MatrixRoomId::parse("!qualification:example.test")?;
    let config = MatrixSidecarConfig {
        binding: MatrixBindingV1 {
            schema_version: MATRIX_BINDING_SCHEMA_VERSION,
            agent_id,
            revision: 1,
            homeserver: MatrixHomeserverUrl::parse("https://example.test")?,
            expected_mxid: MatrixUserId::parse("@qualification:example.test")?,
            expected_device_id: MatrixDeviceId::parse("QUALIFICATION")?,
            allowed_rooms: vec![room_id.clone()],
            allowed_senders: vec![MatrixUserId::parse("@owner:example.test")?],
            require_explicit_mention: true,
        },
        matrix_generation: 1,
        sync_timeline_limit: 32,
        sync_timeout: Duration::from_secs(1),
    };
    #[cfg(windows)]
    let (paths, session) = MatrixSdkPaths::prepare_retained(&layout, &config)?;
    #[cfg(windows)]
    let session = std::sync::Arc::new(session);
    #[cfg(not(windows))]
    let paths = MatrixSdkPaths::prepare(&layout, &config)?;
    #[cfg(not(windows))]
    let session = paths.session().to_path_buf();
    // An in-memory, unauthenticated SDK client suffices: a rejected concurrent
    // call must return before identity verification or any network request.
    let client = matrix_sdk::Client::builder()
        .homeserver_url(config.binding.homeserver.as_str())
        .build()
        .await?;
    let sidecar = MatrixSdkClient {
        client,
        config: config.clone(),
        paths,
        session,
        sync_fenced: AtomicBool::new(/*v*/ false),
        qualification_sync_gate: SyncAcknowledgementGate::default(),
    };
    let store = MatrixDurableStore::open(&layout, MatrixDurableConfig::default()).await?;
    let ingress = MatrixIngress::new(config, store.clone());
    let payload = b"qualification reply";
    arm_post_send_pre_mark_ack_drop_once(&layout, payload)?;
    let record = OutboxRecord {
        outbox_id: 1,
        stable_txn_id: MatrixTransactionId::parse("hepta-v1-qualification-txn")?,
        room_id,
        kind: OutboxKind::Final,
        payload: payload.to_vec(),
        logical_txn_count: 1,
        binding_revision: 1,
        generation: 1,
        state: OutboxState::InFlight,
        attempts: 1,
        next_attempt_at_ms: 0,
        lease_until_ms: Some(10),
        created_at_ms: 1,
        updated_at_ms: 1,
        sent_event_id: None,
        replaces_event_id: None,
    };
    let event_id = MatrixEventId::parse("$qualification-event")?;

    // Model the first call's successful acquisition of the actual SDK fence.
    // The second call below invokes the real method while that owner remains.
    assert_eq!(
        sidecar.sync_fenced.compare_exchange(
            /*current*/ false,
            /*new*/ true,
            Ordering::AcqRel,
            Ordering::Acquire,
        ),
        Ok(false)
    );
    let owner_cycle = sidecar.qualification_sync_gate.sync_cycle();
    let first = sidecar
        .qualification_sync_gate
        .before_send(sidecar.paths.root(), &record)?;
    assert!(consume_post_send_pre_mark_ack_drop(
        sidecar.paths.root(),
        &record,
        &event_id,
    )?);
    first.response(&record, &event_id, /*dropped*/ true)?;
    let mut waiting = Box::pin(sidecar.qualification_sync_gate.wait_for_second_response());
    assert!(matches!(
        poll_fn(|cx| Poll::Ready(waiting.as_mut().poll(cx))).await,
        Poll::Pending
    ));
    assert!(!ingress.fatal());

    assert_eq!(
        sidecar.sync_durable_once(&store, &ingress).await,
        Err(MatrixSdkError::Sync)
    );
    assert!(sidecar.sync_fenced.load(Ordering::Acquire));
    assert!(!ingress.fatal());
    assert!(matches!(
        poll_fn(|cx| Poll::Ready(waiting.as_mut().poll(cx))).await,
        Poll::Pending
    ));

    // Only the owner can now release this barrier through cancellation.
    drop(owner_cycle);
    waiting.await?;
    store.close().await;
    Ok(())
}
