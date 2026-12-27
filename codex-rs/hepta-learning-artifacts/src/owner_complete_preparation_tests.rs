//! The current independent HEAD protocol under the complete provenance owner.
//! Original default-profile regressions remain unchanged in the parent.

use super::*;
use pretty_assertions::assert_eq;

#[test]
fn complete_profile_original_registry_preparation_stops_before_head_and_finishes_same_writer_once()
{
    let directory = fixture::TestDir::new();
    let mut service =
        LearningArtifactOwnerService::open_with_complete_provenance(configuration(&directory))
            .fixture("open");
    let context = context(&service);
    let prepared = service
        .prepare_original_registry_with_clock(context.clone(), b"payload", &|| Ok(20))
        .fixture("prepare");
    assert_eq!(
        prepared.registry_durable().checkpoint().phase,
        ArtifactPublicationPhaseV1::RegistryDurable
    );
    assert!(prepared.registry_durable().current_head().is_none());
    assert_eq!(service.registry().snapshot().head_digest, Digest32::ZERO);
    let before = files(&directory.root);
    assert!(
        !before
            .keys()
            .any(|path| path.starts_with("heads") || path.starts_with("witnesses"))
    );
    let observed = service
        .read_original_registry_durable_with_clock(&context, &|| Ok(21))
        .fixture("physical read");
    assert!(observed.same_original_read(prepared.registry_durable()));
    assert_eq!(files(&directory.root), before);
    let head = signed(&observed);
    let receipt = service
        .finish_original_registry_with_clock(prepared, head.clone(), &|| Ok(30))
        .fixture("finish");
    let after = files(&directory.root);
    let completed = service
        .read_original_registry_durable_with_clock(&context, &|| Ok(31))
        .fixture("completed read");
    assert_eq!(
        completed.checkpoint().phase,
        ArtifactPublicationPhaseV1::Acknowledged
    );
    assert_eq!(completed.checkpoint().state_digest, receipt.state_digest);
    assert_eq!(completed.current_head(), Some(&head));
    assert_eq!(
        completed.registry_snapshot(),
        &service.registry().snapshot()
    );
    assert!(matches!(
        service.prepare_original_registry_with_clock(context, b"payload", &|| Ok(31)),
        Err(OriginalArtifactPreparationErrorV1::ReadbackRequired)
    ));
    assert_eq!(files(&directory.root), after);
}

#[test]
fn complete_profile_original_registry_lost_return_and_cold_readback_cannot_recreate_continuation() {
    let directory = fixture::TestDir::new();
    let config = configuration(&directory);
    let mut service =
        LearningArtifactOwnerService::open_with_complete_provenance(config.clone()).fixture("open");
    let context = context(&service);
    let prepared = service
        .prepare_original_registry_with_clock(context.clone(), b"payload", &|| Ok(20))
        .fixture("prepare");
    let head = signed(prepared.registry_durable());
    let before = files(&directory.root);
    // A complete snapshot from this protocol must not become a legacy resume
    // capability, even while all original bytes and authority are current.
    assert!(matches!(
        ArtifactPublicationTransactionV1::from_snapshot(prepared.transaction.snapshot()),
        Err(ArtifactPublicationError::SnapshotMismatch)
    ));
    assert!(matches!(
        service
            .host
            .resume_publication(prepared.transaction.snapshot(), 21),
        Err(crate::ArtifactOwnerHostError::Publication(
            ArtifactPublicationError::SnapshotMismatch
        ))
    ));
    assert!(matches!(
        service.prepare_original_registry_with_clock(context.clone(), b"payload", &|| Ok(21)),
        Err(OriginalArtifactPreparationErrorV1::ReadbackRequired)
    ));
    assert!(matches!(
        service.publish(crate::LearningArtifactPublishRequestV1 {
            operation_id: context.operation_id.clone(),
            admission: context.admission.clone(),
            payload: b"payload".to_vec(),
            signed_current_head: head.clone(),
            expected_registry_predecessor_head: context.expected_registry_predecessor_head,
            now: 21,
        }),
        Err(crate::LearningArtifactOwnerServiceError::RecoveryRequired(
            _
        ))
    ));
    assert_eq!(files(&directory.root), before);
    drop(service);
    // Explicit original deployment open, followed only by the pure read path.
    let mut recovered =
        LearningArtifactOwnerService::open_with_complete_provenance(config).fixture("cold open");
    assert!(
        recovered
            .read_original_registry_durable_with_clock(&context, &|| Ok(21))
            .is_ok()
    );
    // Public legacy transaction methods can reconstruct the compatibility
    // projection, but it is not the original split-protocol checkpoint. The
    // low-level host must reject before creating a witness or CURRENT record.
    let mut legacy = ArtifactPublicationTransactionV1::begin(
        context.operation_id.clone(),
        context.admission.clone(),
        recovered.withdrawal_registry(),
        &ArtifactRegistry::new(),
        context.expected_registry_predecessor_head,
        21,
    )
    .fixture("legacy transaction");
    legacy
        .record_payload_durable(Digest32::of_bytes(b"payload"), 7)
        .fixture("legacy payload projection");
    legacy
        .record_registry_durable(
            &prepared.staged,
            prepared.observed.registry_receipt(),
            recovered.withdrawal_registry(),
            21,
        )
        .fixture("legacy registry projection");
    assert!(matches!(
        recovered.host.ensure_witness_durable(
            &mut legacy,
            &head,
            recovered.withdrawal_registry(),
            21,
        ),
        Err(crate::ArtifactOwnerHostError::CheckpointMismatch)
    ));
    assert_eq!(files(&directory.root), before);
    // A cold service no longer has the in-memory active flag. The original
    // immutable intent must still refuse the old write-and-resume entrance.
    // The current service's pure preview binds the event to its intent digest
    // and rejects the different legacy HEAD before any publication I/O.
    assert!(matches!(
        recovered.publish(crate::LearningArtifactPublishRequestV1 {
            operation_id: context.operation_id.clone(),
            admission: context.admission.clone(),
            payload: b"payload".to_vec(),
            signed_current_head: head.clone(),
            expected_registry_predecessor_head: context.expected_registry_predecessor_head,
            now: 21,
        }),
        Err(crate::LearningArtifactOwnerServiceError::RequestMismatch)
    ));
    assert_eq!(files(&directory.root), before);
    assert!(
        recovered
            .read_original_registry_durable_with_clock(&context, &|| Ok(21))
            .is_ok()
    );
    assert!(matches!(
        recovered.finish_original_registry_with_clock(prepared, head, &|| Ok(21)),
        Err(OriginalArtifactPreparationErrorV1::ReadbackRequired)
    ));
    assert!(matches!(
        recovered.prepare_original_registry_with_clock(context, b"payload", &|| Ok(21)),
        Err(OriginalArtifactPreparationErrorV1::ReadbackRequired)
    ));
    assert_eq!(files(&directory.root), before);
}

#[test]
fn complete_profile_original_registry_partial_prepare_is_pending_and_readback_never_completes_it() {
    let directory = fixture::TestDir::new();
    let mut service =
        LearningArtifactOwnerService::open_with_complete_provenance(configuration(&directory))
            .fixture("open");
    let context = context(&service);
    let manifest = &context.admission.validated_manifest.manifest;
    let path = directory.root.join("payloads").join(format!(
        "{}-{}.bin",
        manifest.artifact_id, manifest.bytes_digest
    ));
    fs::write(&path, b"invalid").fixture("test corruption");
    assert!(
        service
            .prepare_original_registry_with_clock(context.clone(), b"payload", &|| Ok(20))
            .is_err()
    );
    let before = files(&directory.root);
    assert!(matches!(
        service.read_original_registry_durable_with_clock(&context, &|| Ok(20)),
        Err(OriginalArtifactPreparationErrorV1::Pending(
            ArtifactPublicationPhaseV1::Prepared
        ))
    ));
    assert_eq!(files(&directory.root), before);
    fs::write(path, b"payload").fixture("restore original test bytes");
    let restored = files(&directory.root);
    assert!(matches!(
        service.read_original_registry_durable_with_clock(&context, &|| Ok(20)),
        Err(OriginalArtifactPreparationErrorV1::Pending(
            ArtifactPublicationPhaseV1::Prepared
        ))
    ));
    assert!(matches!(
        service.prepare_original_registry_with_clock(context, b"payload", &|| Ok(20)),
        Err(OriginalArtifactPreparationErrorV1::ReadbackRequired)
    ));
    assert_eq!(files(&directory.root), restored);
}
