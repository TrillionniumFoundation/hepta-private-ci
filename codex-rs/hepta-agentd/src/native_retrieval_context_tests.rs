use super::*;
use codex_hepta_infer_core::durable_control::NativeRetrievalAdmissionV1;
use codex_hepta_infer_core::durable_control::native::NativeRequest;
use codex_hepta_infer_core::durable_control::native::NativeReservationState;
use codex_hepta_infer_worker_host::native_app_server::NativeAdmission;
use codex_hepta_infer_worker_host::native_app_server::NativeRetrievalFailureV1;
use codex_hepta_infer_worker_host::native_app_server::NativeRetrievalReplyV1;
use pretty_assertions::assert_eq;
use std::os::unix::fs::PermissionsExt;
use std::time::Duration;
use tokio::time::Instant;

#[path = "native_retrieval_context_test_support.rs"]
mod support;
use support::Mode;
use support::Pause;
use support::SocketFixture;
use support::input;

#[tokio::test]
async fn native_initial_ack_is_custodied_and_cold_status_keeps_original_identity_without_context() {
    let mut f = SocketFixture::new(Mode::Normal).await;
    let mut control = f.open();
    let cancellation = CancellationToken::new();
    let actual = f
        .driver
        .read_native_retrieval_v1(
            &mut control,
            NativeAdmission {
                request_id: "native.a".into(),
                maximum_in_flight: 8,
            },
            "original prompt",
            input(),
            Instant::now() + Duration::from_secs(10),
            &cancellation,
        )
        .await
        .expect("real native producer -> Agentd -> same ledger");
    let NativeRetrievalReplyV1::Initial(reply) = actual.reply() else {
        panic!("initial reply");
    };
    assert!(reply.failure.is_none());
    let wire::RetrievalCommitEvidenceV2::Committed {
        assignment: Some(assignment),
        append,
        witness_acknowledged: true,
    } = &reply.learning.evidence
    else {
        panic!("actual witnessed assignment");
    };
    let context = reply.context.as_ref().expect("fresh actual context");
    assert!(!context.items.is_empty());
    assert_eq!(
        actual.context_digest(),
        Some(Digest32::of_bytes(&serde_json::to_vec(context).unwrap()))
    );
    assert_eq!(
        assignment.published_context_digest.as_deref(),
        Some(actual.context_digest().unwrap().to_string().as_str())
    );
    assert_ne!(
        reply.learning.key.episode_id,
        actual.intent().input().run_id
    );
    assert_eq!(append.sequence, 2);
    let retained = control
        .native_retrieval_exchange_v1("native.a", 1)
        .unwrap()
        .unwrap()
        .clone();
    assert_eq!(
        serde_json::from_slice::<crate::AgentdRequest>(retained.request_bytes()).unwrap(),
        *actual.request()
    );
    assert_eq!(
        serde_json::from_slice::<wire::CognitiveContextWithLearningV2>(
            retained.reply_bytes().unwrap()
        )
        .unwrap(),
        *reply
    );
    let original_key = reply.learning.key.clone();
    let original_assignment = assignment.clone();
    let original_append = append.clone();
    let original_intent = actual.intent().clone();
    let calls = f.context.calls.load(Ordering::SeqCst);
    let learning = learning_bytes(f.root.path());
    let duplicate = f
        .driver
        .read_native_retrieval_v1(
            &mut control,
            NativeAdmission {
                request_id: "native.a".into(),
                maximum_in_flight: 8,
            },
            "original prompt",
            input(),
            Instant::now() + Duration::from_secs(10),
            &cancellation,
        )
        .await
        .expect("same original native call becomes status, never a new initial read");
    assert!(matches!(
        duplicate.reply(),
        NativeRetrievalReplyV1::History(_)
    ));
    assert_eq!(duplicate.context_digest(), None);
    assert_eq!(duplicate.sequence(), 2);
    assert_eq!(f.context.calls.load(Ordering::SeqCst), calls);
    assert_eq!(learning_bytes(f.root.path()), learning);
    let native_bytes = std::fs::read(&f.journal).unwrap();
    assert!(
        f.driver
            .read_native_retrieval_v1(
                &mut control,
                NativeAdmission {
                    request_id: "native.a".into(),
                    maximum_in_flight: 8
                },
                "changed original prompt",
                input(),
                Instant::now() + Duration::from_secs(10),
                &cancellation
            )
            .await
            .is_err()
    );
    assert_eq!(std::fs::read(&f.journal).unwrap(), native_bytes);
    assert_eq!(f.context.calls.load(Ordering::SeqCst), calls);
    drop(actual);
    drop(control);
    let mut reopened = f.open();
    let recovered = f
        .driver
        .recover_native_retrieval_v1(
            &mut reopened,
            "native.a",
            Instant::now() + Duration::from_secs(10),
            &cancellation,
        )
        .await
        .expect("status only after reopen");
    assert_eq!(recovered.intent(), &original_intent);
    assert_eq!(recovered.context_digest(), None);
    let NativeRetrievalReplyV1::History(history) = recovered.reply() else {
        panic!("no historical Context type");
    };
    assert_eq!(history.learning.key, original_key);
    let wire::RetrievalCommitEvidenceV2::Observed {
        assignment,
        append,
        witness_acknowledged: true,
        ..
    } = &history.learning.evidence
    else {
        panic!("same original history");
    };
    assert_eq!(assignment, &original_assignment);
    assert_eq!(append.sequence, original_append.sequence);
    assert_eq!(append.event_digest, original_append.event_digest);
    assert_eq!(append.chain_digest, original_append.chain_digest);
    assert_eq!(
        reopened
            .native_retrieval_exchange_v1("native.a", 1)
            .unwrap(),
        Some(&retained)
    );
    assert_eq!(
        reopened.native_record("native.a").unwrap().state,
        NativeReservationState::Reserved
    );
    assert_eq!(f.context.calls.load(Ordering::SeqCst), calls);
    assert_eq!(learning_bytes(f.root.path()), learning);
    f.close().await;
}

#[tokio::test]
async fn received_real_ack_survives_native_reply_custody_rejection_and_recovers_readonly() {
    let mut f = SocketFixture::new(Mode::RejectReplyCustody).await;
    let mut control = f.open();
    let cancellation = CancellationToken::new();
    let failed = f
        .driver
        .read_native_retrieval_v1(
            &mut control,
            NativeAdmission {
                request_id: "native.a".into(),
                maximum_in_flight: 8,
            },
            "original prompt",
            input(),
            Instant::now() + Duration::from_secs(10),
            &cancellation,
        )
        .await
        .expect_err("real original journal permission guard rejects custody");
    assert!(matches!(
        failed.cause(),
        NativeRetrievalFailureV1::Control(_)
    ));
    let NativeRetrievalReplyV1::Initial(reply) =
        failed.reply().expect("received typed reply retained")
    else {
        panic!("initial reply");
    };
    let wire::RetrievalCommitEvidenceV2::Committed {
        append,
        witness_acknowledged: true,
        ..
    } = &reply.learning.evidence
    else {
        panic!("actual ACK cannot disappear into control error");
    };
    assert_eq!(append.sequence, 2);
    assert_eq!(failed.sequence(), Some(1));
    assert!(failed.request().is_some());
    assert!(failed.intent().is_some());
    let pending = control
        .native_retrieval_exchange_v1("native.a", 1)
        .unwrap()
        .unwrap()
        .clone();
    assert_eq!(pending.reply_bytes(), None);
    let key = reply.learning.key.clone();
    let calls = f.context.calls.load(Ordering::SeqCst);
    let learning = learning_bytes(f.root.path());
    std::fs::set_permissions(&f.journal, std::fs::Permissions::from_mode(0o600)).unwrap();
    drop(control);
    let mut cold = f.open();
    let recovered = f
        .driver
        .recover_native_retrieval_v1(
            &mut cold,
            "native.a",
            Instant::now() + Duration::from_secs(10),
            &cancellation,
        )
        .await
        .expect("original status");
    let NativeRetrievalReplyV1::History(history) = recovered.reply() else {
        panic!("history");
    };
    assert_eq!(history.learning.key, key);
    assert!(matches!(
        history.learning.evidence,
        wire::RetrievalCommitEvidenceV2::Observed {
            witness_acknowledged: true,
            ..
        }
    ));
    assert_eq!(recovered.context_digest(), None);
    assert_eq!(
        cold.native_retrieval_exchange_v1("native.a", 1).unwrap(),
        Some(&pending)
    );
    assert_eq!(f.context.calls.load(Ordering::SeqCst), calls);
    assert_eq!(learning_bytes(f.root.path()), learning);
    f.close().await;
}

#[tokio::test]
async fn dropped_fresh_and_not_observed_status_never_trigger_memory_or_release() {
    let mut f = SocketFixture::new(Mode::Normal).await;
    let mut control = f.open();
    let request = NativeRequest {
        request_id: "lost-before-send".into(),
        principal_id: f.config.identity().agent_id.to_string(),
        worker_generation: f.config.identity().spawn_generation,
        model: "original".into(),
        payload_digest: digest("original-native-payload").to_string(),
    };
    let NativeRetrievalAdmissionV1::Fresh(first) = control
        .reserve_native_retrieval_v1(&request, &input(), 8)
        .unwrap()
    else {
        panic!("original first admission");
    };
    drop(first);
    let native = control.native_record(&request.request_id).unwrap().clone();
    let before = learning_bytes(f.root.path());
    let cancellation = CancellationToken::new();
    for sequence in 1..=2 {
        let recovered = f
            .driver
            .recover_native_retrieval_v1(
                &mut control,
                &request.request_id,
                Instant::now() + Duration::from_secs(10),
                &cancellation,
            )
            .await
            .expect("read-only absent record");
        assert_eq!(recovered.sequence(), sequence);
        let NativeRetrievalReplyV1::History(history) = recovered.reply() else {
            panic!("status only");
        };
        assert_eq!(
            history.learning.evidence,
            wire::RetrievalCommitEvidenceV2::NotObserved
        );
        assert_eq!(recovered.context_digest(), None);
    }
    assert_eq!(f.context.calls.load(Ordering::SeqCst), f.setup_calls);
    assert_eq!(learning_bytes(f.root.path()), before);
    assert_eq!(control.native_record(&request.request_id), Some(&native));
    let journal = std::fs::read(&f.journal).unwrap();
    let expired = f
        .driver
        .recover_native_retrieval_v1(
            &mut control,
            &request.request_id,
            Instant::now(),
            &cancellation,
        )
        .await
        .expect_err("no new time window");
    assert!(matches!(
        expired.cause(),
        NativeRetrievalFailureV1::TimedOut
    ));
    assert!(expired.intent().is_some());
    assert_eq!(std::fs::read(&f.journal).unwrap(), journal);
    f.close().await;
}

#[tokio::test]
async fn cancelled_receiver_keeps_unresolved_rpc_and_only_queries_original_worker_completion() {
    let gate = Pause::new();
    let mut f = SocketFixture::new(Mode::Pause(Arc::clone(&gate))).await;
    let mut control = f.open();
    let cancellation = CancellationToken::new();
    let failed =
        {
            let attempt = f.driver.read_native_retrieval_v1(
                &mut control,
                NativeAdmission {
                    request_id: "native.a".into(),
                    maximum_in_flight: 8,
                },
                "original prompt",
                input(),
                Instant::now() + Duration::from_secs(10),
                &cancellation,
            );
            tokio::pin!(attempt);
            tokio::time::timeout(Duration::from_secs(5), async {
            tokio::select! {
                _ = gate.entered.notified() => {}
                value = &mut attempt => panic!("original Memory gate must be pending: {value:?}"),
            }
        }).await.expect("bounded actual request reaches original provider");
            cancellation.cancel();
            attempt
                .await
                .expect_err("receiver cancellation is not execution failure")
        };
    assert!(matches!(
        failed.cause(),
        NativeRetrievalFailureV1::Cancelled
    ));
    assert!(failed.reply().is_none());
    assert_eq!(failed.sequence(), Some(1));
    gate.release();
    let pending = control
        .native_retrieval_exchange_v1("native.a", 1)
        .unwrap()
        .unwrap()
        .clone();
    assert_eq!(pending.reply_bytes(), None);
    let status_cancel = CancellationToken::new();
    let observed = tokio::time::timeout(Duration::from_secs(5), async {
        for _ in 0..32 {
            let status = f
                .driver
                .recover_native_retrieval_v1(
                    &mut control,
                    "native.a",
                    Instant::now() + Duration::from_secs(4),
                    &status_cancel,
                )
                .await
                .expect("original status");
            let NativeRetrievalReplyV1::History(history) = status.reply() else {
                panic!("history only");
            };
            if matches!(
                history.learning.evidence,
                wire::RetrievalCommitEvidenceV2::Observed {
                    witness_acknowledged: true,
                    ..
                }
            ) && f.context.calls.load(Ordering::SeqCst) == f.setup_calls + 4
            {
                return status;
            }
            assert!(matches!(
                history.learning.evidence,
                wire::RetrievalCommitEvidenceV2::NotObserved
                    | wire::RetrievalCommitEvidenceV2::Observed { .. }
            ));
            tokio::time::sleep(Duration::from_millis(100)).await;
        }
        panic!("original worker did not complete in bounded status reads");
    })
    .await
    .expect("bounded reconciliation");
    assert_eq!(observed.context_digest(), None);
    assert_eq!(
        f.context.calls.load(Ordering::SeqCst),
        f.setup_calls + 4,
        "configuration plus provider checks for one original initial request"
    );
    assert_eq!(
        control.native_retrieval_exchange_v1("native.a", 1).unwrap(),
        Some(&pending)
    );
    assert_eq!(
        control.native_record("native.a").unwrap().state,
        NativeReservationState::Reserved
    );
    let after = learning_bytes(f.root.path());
    f.driver
        .recover_native_retrieval_v1(
            &mut control,
            "native.a",
            Instant::now() + Duration::from_secs(4),
            &status_cancel,
        )
        .await
        .expect("another status only");
    assert_eq!(learning_bytes(f.root.path()), after);
    assert_eq!(f.context.calls.load(Ordering::SeqCst), f.setup_calls + 4);
    f.close().await;
}

#[path = "native_retrieval_custody_tests.rs"]
mod custody;

#[path = "native_retrieval_execution_tests.rs"]
mod execution;
