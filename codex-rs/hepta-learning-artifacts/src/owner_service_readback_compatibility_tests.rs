//! Original readback/drain regressions composed with the current universal stop.
//! Active recovery and stopped read-only observation are separate cases.
use super::*;
use pretty_assertions::assert_eq;

#[test]
fn owner_drain_closes_admission_but_preserves_original_readback_and_fence() {
    let mut fixture = OriginalPublicationReadbackFixture::fresh();
    let before = fixture.bytes();
    let lease = &fixture.config.writer_lease;
    let status = fixture.service.status(fixture.config.now);
    assert!(status.ready);
    assert_eq!(status.successful_requests, 1);
    assert!(!status.authority.grants_any());
    assert!(!fixture.service.status(lease.expires_at + 1).ready);

    assert!(!fixture.service.is_drained());
    fixture.service.begin_shutdown();
    fixture.service.begin_shutdown();
    assert!(fixture.service.is_drained());
    let status = fixture.service.status(fixture.config.now);
    assert!(status.draining);
    assert!(!status.ready);
    assert!(matches!(
        LearningArtifactOwnerService::open(fixture.config.clone()),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::WriterFenceBusy
        ))
    ));
    let (request, _) = fixture.pending_request();
    let context = OriginalArtifactPublicationContextV1 {
        operation_id: request.operation_id.clone(),
        admission: request.admission.clone(),
        expected_registry_predecessor_head: request.expected_registry_predecessor_head,
    };
    assert!(matches!(
        fixture
            .service
            .prepare_original_registry(context, &request.payload),
        Err(OriginalArtifactPreparationErrorV1::ShuttingDown)
    ));
    assert!(matches!(
        fixture.service.publish(request),
        Err(LearningArtifactOwnerServiceError::ShuttingDown)
    ));
    assert_eq!(
        fixture.service.status(fixture.config.now).rejected_requests,
        status.rejected_requests
    );
    assert!(
        fixture
            .service
            .read_original_publication(&fixture.baseline.operation_id)
            .is_ok()
    );
    assert_eq!(fixture.bytes(), before);
    assert!(fixture.service.is_drained());
}

#[test]
fn original_terminal_retry_checks_signed_head_without_replaying_an_effect() {
    let mut fixture = OriginalPublicationReadbackFixture::fresh();
    let before = fixture.bytes();
    let mut altered = fixture.baseline.clone();
    altered.signed_current_head.signature[0] ^= 1;
    assert!(matches!(
        fixture.service.publish(altered),
        Err(LearningArtifactOwnerServiceError::RequestMismatch)
    ));
    assert!(fixture.service.recovery_required().is_none());
    let (mut new_request, _) = fixture.pending_request();
    new_request.now = fixture.config.now - 1;
    assert!(matches!(
        fixture.service.publish(new_request),
        Err(LearningArtifactOwnerServiceError::NonMonotonicTime)
    ));
    let receipt = fixture
        .service
        .publish(fixture.baseline.clone())
        .fixture("original exact receipt");
    assert_eq!(
        fixture
            .service
            .read_original_publication(&fixture.baseline.operation_id)
            .fixture("read original"),
        receipt
    );
    assert_eq!(
        fixture.service.status(fixture.config.now).terminal_replays,
        1
    );
    assert_eq!(fixture.bytes(), before);
}

#[cfg(unix)]
#[test]
fn durable_drain_keeps_the_same_record_and_terminal_receipt_on_reopen() {
    let mut fixture = OriginalPublicationReadbackFixture::fresh();
    let original = fixture
        .service
        .read_original_publication(&fixture.baseline.operation_id)
        .fixture("original acknowledged receipt");
    fixture
        .service
        .begin_drain_durable()
        .fixture("durable stop");
    let after_stop = fixture.bytes();
    assert_eq!(
        after_stop[std::path::Path::new("writer/DRAIN.v1")],
        format!(
            "HEPTA-ARTIFACT-DRAIN-V1\n{}\n{}\n{}\n",
            fixture.config.trust.registry_id,
            fixture.config.trust.withdrawal_scope_digest,
            fixture.config.storage_binding
        )
        .into_bytes()
    );
    fixture
        .service
        .begin_drain_durable()
        .fixture("retry exact stop");
    assert_eq!(fixture.bytes(), after_stop);
    let mut fixture = fixture.reopen();
    assert!(fixture.service.durable_drain_requested());
    assert!(fixture.service.is_drained());
    assert!(!fixture.service.status(fixture.config.now).ready);
    assert_eq!(
        fixture
            .service
            .acknowledged_publication_receipt(&fixture.baseline)
            .fixture("authenticate the original terminal outcome")
            .fixture("the exact original operation was acknowledged"),
        original
    );
    assert!(matches!(
        fixture.service.publish(fixture.baseline.clone()),
        Err(LearningArtifactOwnerServiceError::ShuttingDown)
    ));
    let (new_request, _) = fixture.pending_request();
    assert!(matches!(
        fixture.service.publish(new_request),
        Err(LearningArtifactOwnerServiceError::ShuttingDown)
    ));
    assert_eq!(fixture.bytes(), after_stop);
}

#[cfg(unix)]
#[test]
fn durable_drain_reopens_only_the_original_pending_publication() {
    for stopped in [false, true] {
        let mut fixture = OriginalPublicationReadbackFixture::fresh();
        let (mut pending, _) = fixture.begin_pending();
        if stopped {
            fixture
                .service
                .begin_drain_durable()
                .fixture("durable stop");
            assert!(!fixture.service.is_drained());
        }
        let mut fixture = fixture.reopen();
        assert_eq!(fixture.service.durable_drain_requested(), stopped);
        assert_eq!(
            fixture.service.recovery_required(),
            Some(&pending.operation_id)
        );
        pending.now = fixture.config.now;
        let before = fixture.bytes();
        let mut changed = pending.clone();
        changed.payload.push(0);
        let changed_result = fixture.service.publish(changed);
        if stopped {
            assert!(matches!(
                changed_result,
                Err(LearningArtifactOwnerServiceError::ShuttingDown)
            ));
        } else {
            assert!(matches!(
                changed_result,
                Err(LearningArtifactOwnerServiceError::RequestMismatch)
            ));
        }
        assert_eq!(fixture.bytes(), before);
        let mut wrong_head = pending.clone();
        wrong_head.signed_current_head.signature[0] ^= 1;
        let head_result = fixture.service.publish(wrong_head);
        if stopped {
            assert!(matches!(
                head_result,
                Err(LearningArtifactOwnerServiceError::ShuttingDown)
            ));
        } else {
            assert!(matches!(
                head_result,
                Err(LearningArtifactOwnerServiceError::RequestMismatch)
            ));
        }
        assert_eq!(fixture.bytes(), before);
        if stopped {
            assert!(matches!(
                fixture.service.publish(pending.clone()),
                Err(LearningArtifactOwnerServiceError::ShuttingDown)
            ));
            assert_eq!(
                fixture
                    .service
                    .acknowledged_publication_receipt(&pending)
                    .fixture("pending is not an ACK"),
                None
            );
            assert_eq!(
                fixture.service.recovery_required(),
                Some(&pending.operation_id)
            );
            assert!(!fixture.service.is_drained());
            assert_eq!(fixture.bytes(), before);
            assert!(matches!(
                LearningArtifactOwnerService::open(fixture.config.clone()),
                Err(LearningArtifactOwnerServiceError::Host(
                    ArtifactOwnerHostError::WriterFenceBusy
                ))
            ));
        } else {
            fixture
                .service
                .publish(pending)
                .fixture("active exact recovery");
            fixture.service.begin_shutdown();
            assert!(fixture.service.is_drained());
        }
        assert!(!fixture.service.status(fixture.config.now).ready);
    }
}

#[cfg(unix)]
#[test]
fn durable_drain_never_acknowledges_a_corrupt_or_foreign_record() {
    let mut fixture = OriginalPublicationReadbackFixture::fresh();
    let record = fixture.config.root.join("writer/DRAIN.v1");
    fixture
        .service
        .begin_drain_durable()
        .fixture("durable stop");
    let original = std::fs::read(&record).fixture("original stop record");
    let mut foreign = original.clone();
    foreign[0] ^= 1;
    std::fs::write(&record, &foreign).fixture("controlled corrupt stop record");
    assert!(fixture.service.begin_drain_durable().is_err());
    assert!(!fixture.service.durable_drain_requested());
    assert!(!fixture.service.is_drained());
    let (request, _) = fixture.pending_request();
    assert!(matches!(
        fixture.service.publish(request),
        Err(LearningArtifactOwnerServiceError::ShuttingDown)
    ));
    assert_eq!(
        std::fs::read(&record).fixture("corrupt record remains"),
        foreign
    );
    let config = fixture.config.clone();
    drop(fixture.service);
    for size in [0, original.len() / 2, original.len() - 1] {
        std::fs::write(&record, &original[..size]).fixture("truncated stop record");
        assert!(matches!(
            LearningArtifactOwnerService::open(config.clone()),
            Err(LearningArtifactOwnerServiceError::ControlIo(error))
                if error.kind() == std::io::ErrorKind::InvalidData
        ));
        assert_eq!(
            std::fs::read(&record).fixture("no repair of a truncated stop"),
            original[..size]
        );
    }
    std::fs::write(&record, &original).fixture("restore exact controlled record");
    let mut foreign_config = config;
    foreign_config.storage_binding = digest("different-original-owner-binding");
    assert!(matches!(
        LearningArtifactOwnerService::open(foreign_config),
        Err(LearningArtifactOwnerServiceError::ControlIo(error))
            if error.kind() == std::io::ErrorKind::InvalidData
    ));
    assert_eq!(
        std::fs::read(&record).fixture("foreign open does not repair"),
        original
    );
}

#[cfg(unix)]
#[test]
fn durable_drain_revalidates_a_recovered_payload_before_advancing() {
    for stopped in [false, true] {
        let mut fixture = OriginalPublicationReadbackFixture::fresh();
        let (mut request, _) = fixture.pending_request();
        let store = &fixture.service.host;
        let mut snapshot = fixture.service.registry().clone();
        let mut transaction = store
            .begin_publication(
                request.operation_id.clone(),
                request.admission.clone(),
                fixture.service.withdrawal_registry(),
                &snapshot,
                request.expected_registry_predecessor_head,
                request.now,
            )
            .fixture("write original Prepared phase");
        store
            .stage_compatibility_registration(&transaction, &mut snapshot, request.now)
            .fixture("stage original registry");
        let raw = store
            .ensure_payload_durable(&mut transaction, &snapshot, &request.payload, request.now)
            .fixture("write original PayloadDurable phase");
        std::fs::write(fixture.config.root.join(raw), b"corrupt documented payload")
            .fixture("corrupt synthetic payload");
        if stopped {
            fixture
                .service
                .begin_drain_durable()
                .fixture("durable stop");
        }
        let mut fixture = fixture.reopen();
        request.now = fixture.config.now;
        let operation = request.operation_id.clone();
        let before = fixture.bytes();
        let result = fixture.service.publish(request);
        assert!(result.is_err());
        if stopped {
            assert!(matches!(
                result,
                Err(LearningArtifactOwnerServiceError::ShuttingDown)
            ));
        } else {
            assert!(matches!(
                result,
                Err(LearningArtifactOwnerServiceError::Host(
                    ArtifactOwnerHostError::Storage(crate::ArtifactStorageError::PayloadMismatch)
                ))
            ));
            fixture.service.begin_drain();
        }
        assert_eq!(fixture.bytes(), before);
        assert!(!fixture.service.is_drained());
        assert_eq!(fixture.service.recovery_required(), Some(&operation));
        assert_eq!(
            fixture
                .service
                .host
                .recover_publication(&operation)
                .fixture("read retained recovery")
                .fixture("retained checkpoint")
                .checkpoint
                .phase,
            ArtifactPublicationPhaseV1::PayloadDurable
        );
    }
}
