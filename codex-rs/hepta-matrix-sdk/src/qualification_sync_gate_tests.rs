use std::future::Future;
use std::future::poll_fn;
use std::io;
use std::task::Poll;

use codex_hepta_contracts::AgentId;
use codex_hepta_matrix_protocol::MatrixEventId;
use codex_hepta_matrix_protocol::MatrixRoomId;
use codex_hepta_matrix_protocol::MatrixTransactionId;
use codex_hepta_matrix_store::OutboxKind;
use codex_hepta_matrix_store::OutboxRecord;
use codex_hepta_matrix_store::OutboxState;
use codex_hepta_paths::HeptaFleetRoot;

use super::super::arm_post_send_pre_mark_ack_drop_once;
use super::super::consume_post_send_pre_mark_ack_drop;
use super::SyncAcknowledgementGate;

type TestResult = Result<(), Box<dyn std::error::Error>>;

struct Fixture {
    _temp: tempfile::TempDir,
    sdk_root: std::path::PathBuf,
    record: OutboxRecord,
    event_id: MatrixEventId,
}

fn new_fixture() -> Result<Fixture, Box<dyn std::error::Error>> {
    let temp = tempfile::TempDir::new()?;
    let fleet_path = temp.path().join("fleet");
    std::fs::create_dir(&fleet_path)?;
    let layout = HeptaFleetRoot::parse(fleet_path.canonicalize()?)?
        .layout()
        .agent(&AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?);
    let payload = b"qualification reply";
    arm_post_send_pre_mark_ack_drop_once(&layout, payload)?;
    Ok(Fixture {
        _temp: temp,
        sdk_root: layout.matrix_root().join("matrix-sdk-0.18"),
        record: OutboxRecord {
            outbox_id: 1,
            stable_txn_id: MatrixTransactionId::parse("hepta-v1-qualification-txn")?,
            room_id: MatrixRoomId::parse("!qualification:example.test")?,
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
        },
        event_id: MatrixEventId::parse("$qualification-event")?,
    })
}

#[tokio::test]
async fn exact_gate_holds_sync_until_the_second_matching_response() -> TestResult {
    let fixture = new_fixture()?;
    let gate = SyncAcknowledgementGate::default();
    let first = gate.before_send(&fixture.sdk_root, &fixture.record)?;
    let mut sync = Box::pin(gate.wait_for_second_response());
    assert!(matches!(
        poll_fn(|cx| Poll::Ready(sync.as_mut().poll(cx))).await,
        Poll::Pending
    ));
    assert!(consume_post_send_pre_mark_ack_drop(
        &fixture.sdk_root,
        &fixture.record,
        &fixture.event_id,
    )?);
    first.response(&fixture.record, &fixture.event_id, /*dropped*/ true)?;
    assert!(matches!(
        poll_fn(|cx| Poll::Ready(sync.as_mut().poll(cx))).await,
        Poll::Pending
    ));

    let mut retry = fixture.record.clone();
    retry.attempts = 2;
    retry.updated_at_ms = 2;
    retry.lease_until_ms = Some(20);
    let second = gate.before_send(&fixture.sdk_root, &retry)?;
    assert!(matches!(
        poll_fn(|cx| Poll::Ready(sync.as_mut().poll(cx))).await,
        Poll::Pending
    ));
    assert!(!consume_post_send_pre_mark_ack_drop(
        &fixture.sdk_root,
        &retry,
        &fixture.event_id,
    )?);
    second.response(&retry, &fixture.event_id, /*dropped*/ false)?;
    sync.await?;
    assert!(gate.state.lock().unwrap().pending.is_none());
    Ok(())
}

#[tokio::test]
async fn unrelated_sends_neither_arm_nor_release_the_exact_gate() -> TestResult {
    let fixture = new_fixture()?;
    let gate = SyncAcknowledgementGate::default();
    let mut unrelated = fixture.record.clone();
    unrelated.stable_txn_id = MatrixTransactionId::parse("hepta-v1-unrelated-txn")?;
    unrelated.payload = b"another reply".to_vec();
    gate.before_send(&fixture.sdk_root, &unrelated)?.response(
        &unrelated,
        &fixture.event_id,
        /*dropped*/ false,
    )?;
    assert_eq!(*gate.held.borrow(), 0);

    let first = gate.before_send(&fixture.sdk_root, &fixture.record)?;
    assert!(consume_post_send_pre_mark_ack_drop(
        &fixture.sdk_root,
        &fixture.record,
        &fixture.event_id,
    )?);
    first.response(&fixture.record, &fixture.event_id, /*dropped*/ true)?;
    let token = *gate.held.borrow();
    assert_ne!(token, 0);
    gate.before_send(&fixture.sdk_root, &unrelated)?.response(
        &unrelated,
        &fixture.event_id,
        /*dropped*/ false,
    )?;
    assert_eq!(*gate.held.borrow(), token);
    let other_instance = SyncAcknowledgementGate::default();
    other_instance.wait_for_second_response().await?;
    assert_eq!(*gate.held.borrow(), token);

    // The first response consumed the real arm. An unrelated record encountering
    // a malformed replacement must fail without releasing the exact pending one.
    let marker = fixture
        .sdk_root
        .parent()
        .expect("fixture has its Matrix parent")
        .join(super::super::ROOT_NAME)
        .join(super::super::ARM_NAME);
    std::fs::write(&marker, b"{}")?;
    let rejected = gate.before_send(&fixture.sdk_root, &unrelated);
    assert!(matches!(rejected, Err(ref error) if error.kind() == io::ErrorKind::InvalidData));
    assert_eq!(*gate.held.borrow(), token);
    let mut sync = Box::pin(gate.wait_for_second_response());
    assert!(matches!(
        poll_fn(|cx| Poll::Ready(sync.as_mut().poll(cx))).await,
        Poll::Pending
    ));
    std::fs::remove_file(marker)?;
    let mut retry = fixture.record.clone();
    retry.attempts = 2;
    gate.before_send(&fixture.sdk_root, &retry)?.response(
        &retry,
        &fixture.event_id,
        /*dropped*/ false,
    )?;
    sync.await?;
    Ok(())
}

#[tokio::test]
async fn changed_retry_identity_cannot_release_and_owned_event_error_does_release() -> TestResult {
    let fixture = new_fixture()?;
    let gate = SyncAcknowledgementGate::default();
    let first = gate.before_send(&fixture.sdk_root, &fixture.record)?;
    assert!(consume_post_send_pre_mark_ack_drop(
        &fixture.sdk_root,
        &fixture.record,
        &fixture.event_id,
    )?);
    first.response(&fixture.record, &fixture.event_id, /*dropped*/ true)?;
    let mut retry = fixture.record.clone();
    retry.attempts = 2;
    retry.generation += 1;
    let token = *gate.held.borrow();
    let rejected = gate.before_send(&fixture.sdk_root, &retry);
    assert!(matches!(rejected, Err(ref error) if error.kind() == io::ErrorKind::InvalidData));
    assert_eq!(*gate.held.borrow(), token);
    let mut sync = Box::pin(gate.wait_for_second_response());
    assert!(matches!(
        poll_fn(|cx| Poll::Ready(sync.as_mut().poll(cx))).await,
        Poll::Pending
    ));
    retry.generation = fixture.record.generation;
    gate.before_send(&fixture.sdk_root, &retry)?.response(
        &retry,
        &fixture.event_id,
        /*dropped*/ false,
    )?;
    sync.await?;

    let fixture = new_fixture()?;
    let gate = SyncAcknowledgementGate::default();
    let first = gate.before_send(&fixture.sdk_root, &fixture.record)?;
    assert!(consume_post_send_pre_mark_ack_drop(
        &fixture.sdk_root,
        &fixture.record,
        &fixture.event_id,
    )?);
    first.response(&fixture.record, &fixture.event_id, /*dropped*/ true)?;
    let mut retry = fixture.record.clone();
    retry.attempts = 2;
    let second = gate.before_send(&fixture.sdk_root, &retry)?;
    let error = second
        .response(
            &retry,
            &MatrixEventId::parse("$different-event")?,
            /*dropped*/ false,
        )
        .expect_err("a different homeserver event is not the same acknowledgement");
    assert_eq!(error.kind(), io::ErrorKind::InvalidData);
    gate.wait_for_second_response().await?;
    assert!(gate.state.lock().unwrap().pending.is_none());
    Ok(())
}

#[tokio::test]
async fn cancelled_send_or_sync_releases_the_instance_barrier() -> TestResult {
    let fixture = new_fixture()?;
    let gate = SyncAcknowledgementGate::default();
    let first = gate.before_send(&fixture.sdk_root, &fixture.record)?;
    assert_ne!(*gate.held.borrow(), 0);
    drop(first);
    gate.wait_for_second_response().await?;

    let first = gate.before_send(&fixture.sdk_root, &fixture.record)?;
    assert!(consume_post_send_pre_mark_ack_drop(
        &fixture.sdk_root,
        &fixture.record,
        &fixture.event_id,
    )?);
    first.response(&fixture.record, &fixture.event_id, /*dropped*/ true)?;
    let mut sync = Box::pin(async {
        let cycle = gate.sync_cycle();
        gate.wait_for_second_response().await?;
        cycle.complete();
        Ok::<(), io::Error>(())
    });
    assert!(matches!(
        poll_fn(|cx| Poll::Ready(sync.as_mut().poll(cx))).await,
        Poll::Pending
    ));
    drop(sync);
    gate.wait_for_second_response().await?;
    assert!(gate.state.lock().unwrap().pending.is_none());
    Ok(())
}
