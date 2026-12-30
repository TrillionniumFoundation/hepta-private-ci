//! Current owner operations retain their original authority and lifetime rules.

use super::*;
use crate::ArtifactOwnerOperationalMetricsV1;
use crate::ArtifactOwnerStageV1;
use crate::ObservedLearningArtifactOwnerServiceV1;
use pretty_assertions::assert_eq;
use std::sync::Arc;

#[test]
fn observed_service_preserves_rejection_and_exact_terminal_identity() {
    let directory = artifact_test_dir();
    let metrics = Arc::new(ArtifactOwnerOperationalMetricsV1::default());
    let mut observed = ObservedLearningArtifactOwnerServiceV1::open(
        configuration(&directory),
        Arc::clone(&metrics),
    )
    .fixture("open observed current service");
    let request = publish_request(observed.service());
    let mut invalid = request.clone();
    invalid.payload[0] ^= 1;
    assert!(matches!(
        observed.publish(invalid),
        Err(LearningArtifactOwnerServiceError::RequestMismatch)
    ));
    assert_no_publication_files(&directory);
    let receipt = observed
        .publish(request.clone())
        .fixture("valid publication");
    assert_eq!(
        observed.publish(request).fixture("same terminal identity"),
        receipt
    );
    assert_eq!(observed.status(/*now*/ 20).terminal_replays, 1);
    assert_eq!(
        observed.status(/*now*/ 20).authority,
        AuthorityPosture::DENY_ALL
    );
    let snapshot = observed.operational_snapshot(/*now*/ 20);
    let startup = snapshot
        .stage_latencies
        .iter()
        .find(|stage| stage.stage == ArtifactOwnerStageV1::StartupRecoveryScan)
        .fixture("startup stage");
    let publication = snapshot
        .stage_latencies
        .iter()
        .find(|stage| stage.stage == ArtifactOwnerStageV1::PublicationTotal)
        .fixture("publication stage");
    assert_eq!(startup.samples, 1);
    assert_eq!(publication.samples, 3);
    assert_eq!(snapshot.identity_conflicts, 1);
    assert_eq!(snapshot.oldest_pending_attempt_age_seconds, None);
}

#[cfg(unix)]
#[test]
fn observed_pending_drain_returns_the_same_fenced_owner() {
    let directory = artifact_test_dir();
    let service = LearningArtifactOwnerService::open(configuration(&directory))
        .fixture("open original owner");
    let mut request = publish_request(&service);
    service
        .host
        .begin_publication(
            request.operation_id.clone(),
            request.admission.clone(),
            service.withdrawal_registry(),
            service.registry(),
            request.expected_registry_predecessor_head,
            request.now,
        )
        .fixture("durable prepared operation");
    drop(service);
    let metrics = Arc::new(ArtifactOwnerOperationalMetricsV1::default());
    let mut observed = ObservedLearningArtifactOwnerServiceV1::open(
        configuration(&directory),
        Arc::clone(&metrics),
    )
    .fixture("reopen observed pending owner");
    observed
        .begin_drain_durable(/*now*/ 21)
        .fixture("persist stop");
    let mut observed = match observed.try_finish_drained(/*now*/ 22) {
        Err(retained) => retained,
        Ok(_) => panic!("pending recovery was reported drained"),
    };
    request.now = 22;
    assert_eq!(
        observed.service().recovery_required(),
        Some(&request.operation_id)
    );
    assert!(!observed.service().is_drained());
    assert!(matches!(
        observed.publish(request.clone()),
        Err(LearningArtifactOwnerServiceError::ShuttingDown)
    ));
    assert_eq!(
        observed
            .acknowledged_publication_receipt(&request)
            .fixture("no premature acknowledgement"),
        None
    );
    assert!(matches!(
        LearningArtifactOwnerService::open(configuration(&directory)),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::WriterFenceBusy
        ))
    ));
    let snapshot = observed.operational_snapshot(/*now*/ 25);
    assert_eq!(snapshot.oldest_pending_attempt_age_seconds, Some(5));
    assert_eq!(snapshot.drain_duration_seconds, Some(4));
    drop(observed);
    let reopened = LearningArtifactOwnerService::open(configuration(&directory))
        .fixture("reopen retained durable stop");
    assert!(reopened.durable_drain_requested());
    assert!(!reopened.is_drained());
    assert_eq!(reopened.recovery_required(), Some(&request.operation_id));
}

#[cfg(unix)]
#[test]
fn observed_completed_drain_drops_owner_after_readonly_ack() {
    let directory = artifact_test_dir();
    let mut observed = ObservedLearningArtifactOwnerServiceV1::open_with_durable_withdrawals(
        configuration(&directory),
        Arc::new(ArtifactOwnerOperationalMetricsV1::default()),
    )
    .fixture("open observed durable owner");
    assert!(observed.service().withdrawal_frontier_is_durable());
    let mut request = publish_request(observed.service());
    let receipt = observed
        .publish(request.clone())
        .fixture("publish before drain");
    observed
        .begin_drain_durable(/*now*/ 21)
        .fixture("persist completed stop");
    request.now = 22;
    assert_eq!(
        observed
            .acknowledged_publication_receipt(&request)
            .fixture("read-only terminal acknowledgement"),
        Some(receipt)
    );
    assert!(matches!(
        LearningArtifactOwnerService::open(configuration(&directory)),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::WriterFenceBusy
        ))
    ));
    let snapshot = observed
        .try_finish_drained(/*now*/ 23)
        .fixture("drop actual drained owner before telemetry completion");
    assert_eq!(snapshot.drain_duration_seconds, None);
    let reopened = LearningArtifactOwnerService::open(configuration(&directory))
        .fixture("writer fence was released");
    assert!(reopened.durable_drain_requested());
    assert!(reopened.is_drained());
    assert!(!reopened.status(/*now*/ 23).ready);
}
