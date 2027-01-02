use super::*;
use std::assert_eq;

#[tokio::test]
async fn original_live_custody_and_parent_cancellation_survive_typed_ack() {
    let mut f = SocketFixture::new(Mode::Normal).await;
    let mut owner = f.open();
    let parent = CancellationToken::new();
    let deadline = Instant::now() + Duration::from_secs(20);
    let actual = f
        .driver
        .read_native_retrieval_v1(
            &mut owner,
            NativeAdmission {
                request_id: "native.a".into(),
                maximum_in_flight: 8,
            },
            "original prompt",
            input(),
            deadline,
            &parent,
        )
        .await
        .unwrap();
    assert_eq!(actual.original_deadline(), Some(deadline));
    actual.revalidate_fresh_context_custody_v1(&owner).unwrap();
    let before = std::fs::read(&f.journal).unwrap();
    let learning = learning_bytes(f.root.path());
    let calls = f.context.calls.load(Ordering::SeqCst);
    let observed = match actual.reply() {
        NativeRetrievalReplyV1::Initial(reply) => reply.clone(),
        _ => panic!("real initial ACK"),
    };
    let other_path = f
        .root
        .path()
        .canonicalize()
        .unwrap()
        .join("another-native.journal");
    let mut other =
        codex_hepta_infer_core::durable_control::DurableInferenceControl::open(&other_path, 16)
            .unwrap();
    drop(
        other
            .reserve_native_retrieval_v1(actual.intent().request(), &input(), 8)
            .unwrap(),
    );
    let other_before = std::fs::read(&other_path).unwrap();
    assert!(matches!(
        actual.revalidate_fresh_context_custody_v1(&other),
        Err(NativeRetrievalFailureV1::Control(_))
    ));
    assert_eq!(std::fs::read(&other_path).unwrap(), other_before);
    actual.revalidate_fresh_context_custody_v1(&owner).unwrap();
    parent.cancel();
    assert!(matches!(
        actual.revalidate_fresh_context_custody_v1(&owner),
        Err(NativeRetrievalFailureV1::Cancelled)
    ));
    assert_eq!(actual.original_deadline(), Some(deadline));
    let NativeRetrievalReplyV1::Initial(reply) = actual.reply() else {
        panic!("ACK retained");
    };
    assert_eq!(reply, &observed);
    assert_eq!(std::fs::read(&f.journal).unwrap(), before);
    assert_eq!(learning_bytes(f.root.path()), learning);
    assert_eq!(f.context.calls.load(Ordering::SeqCst), calls);

    let history = f
        .driver
        .recover_native_retrieval_v1(
            &mut owner,
            "native.a",
            Instant::now() + Duration::from_secs(30),
            &CancellationToken::new(),
        )
        .await
        .unwrap();
    assert_eq!(history.original_deadline(), None);
    assert!(matches!(
        history.revalidate_fresh_context_custody_v1(&owner),
        Err(NativeRetrievalFailureV1::Protocol(_))
    ));
    assert_eq!(history.context_digest(), None);
    assert_eq!(learning_bytes(f.root.path()), learning);
    assert_eq!(f.context.calls.load(Ordering::SeqCst), calls);
    f.close().await;
}

#[tokio::test]
async fn cold_original_reply_is_observable_but_cannot_recreate_live_custody() {
    let mut f = SocketFixture::new(Mode::Normal).await;
    let mut owner = f.open();
    let parent = CancellationToken::new();
    let actual = f
        .driver
        .read_native_retrieval_v1(
            &mut owner,
            NativeAdmission {
                request_id: "native.a".into(),
                maximum_in_flight: 8,
            },
            "original prompt",
            input(),
            Instant::now() + Duration::from_secs(20),
            &parent,
        )
        .await
        .unwrap();
    let original = owner
        .native_retrieval_exchange_v1("native.a", 1)
        .unwrap()
        .unwrap()
        .clone();
    let learning = learning_bytes(f.root.path());
    let calls = f.context.calls.load(Ordering::SeqCst);
    let bytes = std::fs::read(&f.journal).unwrap();
    drop(owner);
    let mut cold = f.open();
    assert!(matches!(
        actual.revalidate_fresh_context_custody_v1(&cold),
        Err(NativeRetrievalFailureV1::Control(_))
    ));
    assert_eq!(
        cold.native_retrieval_exchange_v1("native.a", 1).unwrap(),
        Some(&original)
    );
    assert_eq!(std::fs::read(&f.journal).unwrap(), bytes);
    let history = f
        .driver
        .recover_native_retrieval_v1(
            &mut cold,
            "native.a",
            Instant::now() + Duration::from_secs(20),
            &parent,
        )
        .await
        .unwrap();
    assert_eq!(history.original_deadline(), None);
    assert!(matches!(
        history.revalidate_fresh_context_custody_v1(&cold),
        Err(NativeRetrievalFailureV1::Protocol(_))
    ));
    assert_eq!(
        cold.native_retrieval_exchange_v1("native.a", 1).unwrap(),
        Some(&original)
    );
    assert_eq!(learning_bytes(f.root.path()), learning);
    assert_eq!(f.context.calls.load(Ordering::SeqCst), calls);
    f.close().await;
}

#[tokio::test]
async fn expired_original_window_is_not_extended_by_a_new_status_deadline() {
    let mut f = SocketFixture::new(Mode::Normal).await;
    let mut owner = f.open();
    let parent = CancellationToken::new();
    let deadline = Instant::now() + Duration::from_secs(10);
    let actual = f
        .driver
        .read_native_retrieval_v1(
            &mut owner,
            NativeAdmission {
                request_id: "native.a".into(),
                maximum_in_flight: 8,
            },
            "original prompt",
            input(),
            deadline,
            &parent,
        )
        .await
        .unwrap();
    actual.revalidate_fresh_context_custody_v1(&owner).unwrap();
    let learning = learning_bytes(f.root.path());
    let calls = f.context.calls.load(Ordering::SeqCst);
    let bytes = std::fs::read(&f.journal).unwrap();
    tokio::time::sleep_until(deadline).await;
    assert!(matches!(
        actual.revalidate_fresh_context_custody_v1(&owner),
        Err(NativeRetrievalFailureV1::TimedOut)
    ));
    assert_eq!(actual.original_deadline(), Some(deadline));
    assert_eq!(std::fs::read(&f.journal).unwrap(), bytes);
    let history = f
        .driver
        .recover_native_retrieval_v1(
            &mut owner,
            "native.a",
            Instant::now() + Duration::from_secs(20),
            &parent,
        )
        .await
        .unwrap();
    assert_eq!(history.original_deadline(), None);
    assert_eq!(history.context_digest(), None);
    assert!(matches!(
        history.revalidate_fresh_context_custody_v1(&owner),
        Err(NativeRetrievalFailureV1::Protocol(_))
    ));
    assert!(
        matches!(actual.reply(), NativeRetrievalReplyV1::Initial(reply)
        if matches!(reply.learning.evidence,
            wire::RetrievalCommitEvidenceV2::Committed { witness_acknowledged: true, .. }))
    );
    assert_eq!(learning_bytes(f.root.path()), learning);
    assert_eq!(f.context.calls.load(Ordering::SeqCst), calls);
    f.close().await;
}
