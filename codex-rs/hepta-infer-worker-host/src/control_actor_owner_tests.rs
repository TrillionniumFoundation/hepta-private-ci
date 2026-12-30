use super::*;
use codex_hepta_infer_core::durable_control::native::NativeReservationState;
use pretty_assertions::assert_eq;

fn request(id: &str) -> NativeRequest {
    NativeRequest {
        request_id: id.to_string(),
        principal_id: "owner-bound-actor".to_string(),
        worker_generation: 1,
        model: "model".to_string(),
        payload_digest: "1".repeat(/*n*/ 64),
    }
}

fn binding() -> NativeOwnerBinding {
    NativeOwnerBinding {
        run_id: "owner.run".to_string(),
        generation: 2,
        expected_revision: 2,
        request_digest: "c".repeat(/*n*/ 64),
        context_digest: "7".repeat(/*n*/ 64),
        compilation_receipt_digest: "8".repeat(/*n*/ 64),
    }
}

fn dispatch() -> NativeDispatch {
    NativeDispatch {
        thread_id: "owner.thread".to_string(),
        model_provider: "provider".to_string(),
        context_digest: "b".repeat(/*n*/ 64),
        owner_context_digest: Some("c".repeat(/*n*/ 64)),
        codex_payload_digest: Some("e".repeat(/*n*/ 64)),
        codex_request_digest: Some(binding().request_digest),
        app_server_version: Some("1.2.3".to_string()),
        protocol_id: Some("codex.app-server.v2".to_string()),
        codex_source_admission_digest: Some(request("one").payload_digest),
        codex_home_digest: Some("1".repeat(/*n*/ 64)),
        codex_connection_id: Some(7),
        codex_session_id: Some("session".to_string()),
        codex_deadline_ms: Some(10_000),
        codex_authority_epoch: Some(9),
        codex_revocation_revision: Some(3),
        codex_revocation_head_sha256: Some("3".repeat(/*n*/ 64)),
        codex_authority_witness_sha256: Some("2".repeat(/*n*/ 64)),
    }
}

#[tokio::test]
async fn owner_abort_ack_lost_reply_keeps_the_single_writer_result_and_reopens() {
    let directory = tempfile::tempdir().unwrap();
    let journal = directory.path().join("owner.journal");
    let actor = NativeJournalWriterActor::spawn(journal.clone(), /*capacity*/ 8).unwrap();
    let writer = actor.handle();
    writer
        .reserve(request("one"), /*maximum_in_flight*/ 1)
        .await
        .unwrap();
    writer
        .bind_owner("one".to_string(), binding())
        .await
        .unwrap();
    let prepared = writer
        .prepare_dispatch("one".to_string(), dispatch())
        .await
        .unwrap();
    let pending = prepared
        .abort_before_effect("preflight denied".to_string())
        .await
        .unwrap();
    assert_eq!(pending.state, NativeReservationState::AbortPendingOwner);
    assert!(pending.observation.is_none());
    assert!(
        writer
            .reserve(request("two"), /*maximum_in_flight*/ 1)
            .await
            .is_err()
    );
    assert!(DurableInferenceControl::open(&journal, /*capacity*/ 8).is_err());
    let (reply, response) = oneshot::channel();
    drop(response);
    writer
        .send(Command::AcknowledgeOwnerAbort {
            request_id: "one".to_string(),
            binding: binding(),
            reason: "preflight denied".to_string(),
            owner_revision: 3,
            reply,
        })
        .unwrap();
    let released = writer.record("one".to_string()).await.unwrap().unwrap();
    assert_eq!(released.state, NativeReservationState::Released);
    assert!(released.observation.is_none());
    assert_eq!(writer.queue_metrics().unwrap().successful_replies_lost, 1);
    assert_eq!(writer.published_record("one").unwrap().record, released);
    assert_eq!(
        writer
            .acknowledge_owner_abort(
                "one".to_string(),
                binding(),
                "preflight denied".to_string(),
                /*owner_revision*/ 3,
            )
            .await
            .unwrap(),
        released
    );
    writer
        .reserve(request("two"), /*maximum_in_flight*/ 1)
        .await
        .unwrap();
    actor.shutdown().await.unwrap();
    let reopened = DurableInferenceControl::open(&journal, /*capacity*/ 8).unwrap();
    assert_eq!(reopened.native_record("one"), Some(&released));
}

#[tokio::test]
async fn a_full_ordinary_queue_cannot_discard_an_exact_owner_abort_ack() {
    let directory = tempfile::tempdir().unwrap();
    let journal = directory.path().join("owner-queue.journal");
    let limits = NativeWriterLimits {
        ordinary_queue_capacity: 1,
        terminal_queue_capacity: 1,
        ..Default::default()
    };
    let actor =
        NativeJournalWriterActor::spawn_with_limits(journal.clone(), /*capacity*/ 8, limits)
            .unwrap();
    let writer = actor.handle();
    writer
        .reserve(request("one"), /*maximum_in_flight*/ 1)
        .await
        .unwrap();
    writer
        .stop_with_owner("one".to_string(), binding(), "preflight denied".to_string())
        .await
        .unwrap();
    let (entered, entry) = std::sync::mpsc::sync_channel(/*bound*/ 1);
    let (release, blocked) = std::sync::mpsc::sync_channel(/*bound*/ 1);
    writer
        .send(Command::TestPause {
            entered,
            release: blocked,
        })
        .unwrap();
    entry.recv_timeout(Duration::from_secs(/*secs*/ 5)).unwrap();
    let (read_reply, read_response) = oneshot::channel();
    writer
        .send(Command::Record {
            request_id: "one".to_string(),
            reply: read_reply,
        })
        .unwrap();
    let (extra_reply, _extra_response) = oneshot::channel();
    assert_eq!(
        writer.send(Command::Record {
            request_id: "one".to_string(),
            reply: extra_reply,
        }),
        Err(NativeControlActorError::Overloaded)
    );
    let (reply, response) = oneshot::channel();
    writer
        .send(Command::AcknowledgeOwnerAbort {
            request_id: "one".to_string(),
            binding: binding(),
            reason: "preflight denied".to_string(),
            owner_revision: 3,
            reply,
        })
        .unwrap();
    release.send(()).unwrap();
    let _prior = read_response.await.unwrap().unwrap();
    let released = response.await.unwrap().unwrap();
    assert_eq!(released.state, NativeReservationState::Released);
    assert!(released.observation.is_none());
    actor.shutdown().await.unwrap();
    let reopened = DurableInferenceControl::open(&journal, /*capacity*/ 8).unwrap();
    assert_eq!(reopened.native_record("one"), Some(&released));
}
