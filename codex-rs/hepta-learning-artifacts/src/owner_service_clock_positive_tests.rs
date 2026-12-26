//! Ordinary publication and exact terminal-receipt replay using the current
//! authenticated owner fixture. This does not run any expiry, refusal or fault case.
use super::configuration;
use super::publish_request;
use crate::LearningArtifactOwnerService;
use crate::test_support::FixtureValue;
use crate::test_support::artifact_test_dir;
use pretty_assertions::assert_eq;

#[test]
fn fresh_clock_publication_keeps_exact_historical_receipt() {
    let directory = artifact_test_dir();
    let config = configuration(&directory);
    let mut service = LearningArtifactOwnerService::open(config).fixture("open current owner");
    let request = publish_request(&service);
    let mut at = request.now;
    let mut samples = Vec::new();
    let receipt = service
        .publish_with_clock(request.clone(), &mut || {
            at = at.checked_add(/*rhs*/ 1).fixture("ordinary clock sample");
            samples.push(at);
            Ok(at)
        })
        .fixture("publish with advancing host observations");
    assert!(samples.len() > 1);
    assert!(receipt.acknowledged_at > request.now);
    assert_eq!(receipt.acknowledged_at, at);
    assert_eq!(receipt.operation_id, request.operation_id);
    assert_eq!(receipt.admission_digest, request.admission.admission_digest);
    assert!(!receipt.authority.grants_any());
    assert!(service.recovery_required().is_none());
    let current = service
        .current_registry_view(at)
        .fixture("current signed view");
    assert_eq!(current.receipt().head_digest, receipt.registry_head_digest);
    let mut retry = request;
    retry.now = at;
    let mut retry_clock_calls = 0;
    let repeated = service
        .publish_with_clock(retry.clone(), &mut || {
            retry_clock_calls += 1;
            Ok(at)
        })
        .fixture("exact historical terminal receipt");
    assert_eq!(repeated, receipt);
    assert_eq!(retry_clock_calls, 0);
    assert_eq!(
        service
            .acknowledged_publication_receipt(&retry)
            .fixture("read original receipt"),
        Some(receipt),
    );
}
