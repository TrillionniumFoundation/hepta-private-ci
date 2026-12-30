use super::*;
use pretty_assertions::assert_eq;

#[test]
fn stable_failure_classes_do_not_collapse_retry_semantics() {
    let identity = LearningArtifactOwnerServiceError::RequestMismatch;
    assert_eq!(
        identity.failure_class_v1(),
        ArtifactOwnerFailureClassV1::IdentityConflict
    );
    assert_eq!(
        identity.retry_disposition_v1(),
        ArtifactOwnerRetryDispositionV1::Never
    );
    let persistence = LearningArtifactOwnerServiceError::WithdrawalDurabilityUnknown;
    assert_eq!(
        persistence.retry_disposition_v1(),
        ArtifactOwnerRetryDispositionV1::ReconcileThenRetryExact
    );
}
