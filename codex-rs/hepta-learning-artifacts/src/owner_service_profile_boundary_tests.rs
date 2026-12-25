// Included by the original source16d preparation suite so these tests use the
// same real owner, signatures, immutable files and private continuation.

#[test]
fn source16d_historical_ack_never_advances_the_current_admission_clock() {
    let directory = fixture::TestDir::new();
    let mut service = LearningArtifactOwnerService::open_source16d_v1(configuration(&directory))
        .fixture("explicit original profile");
    let expected = context(&service);
    let prepared = service
        .prepare_original_registry_with_clock(expected.clone(), b"payload", &|| Ok(20))
        .fixture("original prepared operation");
    let head = signed(prepared.registry_durable());
    let receipt = service
        .finish_original_registry_with_clock(prepared, head.clone(), &|| Ok(30))
        .fixture("original ACK");
    let mut request = fixture::publish_request(
        &fixture::key(),
        service.withdrawal_registry(),
        expected.expected_registry_predecessor_head,
        receipt.registry_head_digest,
    );
    request.operation_id = expected.operation_id;
    request.signed_current_head = head;
    let before = files(&directory.0);
    for historical_time in [20, 2_000] {
        request.now = historical_time;
        assert_eq!(
            service
                .publish(request.clone())
                .fixture("exact historical ACK"),
            receipt
        );
        assert_eq!(service.last_now, 30);
        assert_eq!(files(&directory.0), before);
    }
    request.operation_id = fixture::id("new-operation-cannot-reuse-history");
    request.now = 20;
    assert!(matches!(
        service.publish(request),
        Err(LearningArtifactOwnerServiceError::NonMonotonicTime)
    ));
    assert_eq!(service.last_now, 30);
    assert_eq!(files(&directory.0), before);
}

#[cfg(unix)]
#[test]
fn source16d_confirmed_drain_keeps_only_the_exact_fresh_continuation() {
    let directory = fixture::TestDir::new();
    let mut service = LearningArtifactOwnerService::open_source16d_v1(configuration(&directory))
        .fixture("explicit original profile");
    let expected = context(&service);
    let prepared = service
        .prepare_original_registry_with_clock(expected.clone(), b"payload", &|| Ok(20))
        .fixture("original prepared operation");
    let head = signed(prepared.registry_durable());
    service
        .begin_drain_durable()
        .fixture("confirmed durable drain");
    assert!(service.durable_drain_requested());
    assert!(!service.is_drained());
    let before = files(&directory.0);
    assert!(matches!(
        service.prepare_original_registry_with_clock(expected, b"payload", &|| Ok(21)),
        Err(OriginalArtifactPreparationErrorV1::ShuttingDown)
    ));
    assert_eq!(files(&directory.0), before);
    let receipt = service
        .finish_original_registry_with_clock(prepared, head, &|| Ok(30))
        .fixture("same-instance admitted continuation");
    assert!(!receipt.authority.grants_any());
    assert!(service.is_drained());
    assert!(!service.status(30).ready);
}

#[cfg(target_os = "linux")]
#[test]
fn current_profile_still_refuses_the_same_continuation_after_drain() {
    let directory = fixture::TestDir::new();
    let mut service =
        LearningArtifactOwnerService::open_with_original_read_view(configuration(&directory))
            .fixture("unchanged current profile");
    let prepared = service
        .prepare_original_registry_with_clock(context(&service), b"payload", &|| Ok(20))
        .fixture("current prepared operation");
    let head = signed(prepared.registry_durable());
    service
        .begin_drain_durable()
        .fixture("current durable drain");
    let before = files(&directory.0);
    assert!(matches!(
        service.finish_original_registry_with_clock(prepared, head, &|| Ok(30)),
        Err(OriginalArtifactPreparationErrorV1::Service(
            LearningArtifactOwnerServiceError::ShuttingDown
        ))
    ));
    assert_eq!(files(&directory.0), before);
    assert!(!service.is_drained());
}
