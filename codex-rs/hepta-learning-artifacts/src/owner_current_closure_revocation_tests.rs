//! Actual CURRENT closures remain history while a later Revoke uses the owner.

use super::super::terminal_revocation_tests::prepared_revocation;
use super::*;
use pretty_assertions::assert_eq;

fn closed_ordinary() -> CurrentPending {
    let mut fixture = current_pending(ArtifactPublicationPhaseV1::WitnessDurable, manifest());
    let advanced = advance(
        fixture.service.withdrawal_registry(),
        "unrelated-dataset",
        "ordinary-closing-cut",
    );
    fixture
        .service
        .install_withdrawal_frontier(advanced)
        .fixture("advance original publication cut");
    fixture
        .service
        .close_pending_current_after_withdrawal(&fixture.request, /*now*/ 22)
        .fixture("close actual CURRENT without acknowledging publication");
    let withdrawn = advance(
        fixture.service.withdrawal_registry(),
        "dataset",
        "later-source-withdrawal",
    );
    fixture
        .service
        .install_withdrawal_frontier(withdrawn)
        .fixture("install actual matching withdrawal");
    fixture
}

#[test]
fn both_current_closure_profiles_allow_revocation_without_rewriting_publication_history() {
    for phase in [
        ArtifactPublicationPhaseV1::RegistryDurable,
        ArtifactPublicationPhaseV1::WitnessDurable,
    ] {
        for withdrawn in [false, true] {
            let mut fixture = current_pending(phase, manifest());
            let dataset = if withdrawn {
                "dataset"
            } else {
                "unrelated-dataset"
            };
            let advanced = advance(
                fixture.service.withdrawal_registry(),
                dataset,
                "closing-cut-notice",
            );
            fixture
                .service
                .install_withdrawal_frontier(advanced)
                .fixture("persist actual closing cut");
            if withdrawn {
                fixture
                    .service
                    .close_withdrawn_pending_current(&fixture.request, /*now*/ 22)
                    .fixture("real withdrawn CURRENT closure");
            } else {
                fixture
                    .service
                    .close_pending_current_after_withdrawal(&fixture.request, /*now*/ 22)
                    .fixture("real admissible CURRENT closure");
                let next = advance(
                    fixture.service.withdrawal_registry(),
                    "dataset",
                    "later-source-withdrawal",
                );
                fixture
                    .service
                    .install_withdrawal_frontier(next)
                    .fixture("actual source withdrawal after admissible closure");
            }
            let original = fixture
                .service
                .host
                .recover_publication(&fixture.request.operation_id)
                .fixture("original pending history")
                .fixture("checkpoint exists")
                .checkpoint;
            let (request, head) = prepared_revocation(
                &fixture.service,
                "dataset",
                "revoke-after-current-closure",
                /*now*/ 25,
            );
            let before = stored(fixture.directory.path());
            let receipt = fixture
                .service
                .publish_dataset_revocation(request.clone(), head.clone(), /*now*/ 25)
                .fixture("authenticated revocation after current closure");
            assert_eq!(
                fixture.service.registry().state(&id("candidate")),
                Some(crate::ArtifactState::Revoked)
            );
            assert_eq!(
                fixture
                    .service
                    .host
                    .recover_publication(&fixture.request.operation_id)
                    .fixture("retained original history")
                    .fixture("original checkpoint remains")
                    .checkpoint,
                original
            );
            assert_eq!(original.phase, phase);
            assert_eq!(original.acknowledged_at, None);
            assert_eq!(
                fixture
                    .service
                    .acknowledged_publication_receipt(&fixture.request)
                    .fixture("historical publication receipt lookup"),
                None
            );
            let after = stored(fixture.directory.path());
            for (path, bytes) in &before {
                if path.starts_with("transactions") {
                    assert_eq!(after.get(path), Some(bytes));
                }
            }
            assert_eq!(
                fixture
                    .service
                    .publish_dataset_revocation(request, head.clone(), /*now*/ 25)
                    .fixture("exact revocation retry retains closure"),
                receipt
            );
            assert_eq!(stored(fixture.directory.path()), after);
            let mut config = fixture.config.clone();
            config.now = 26;
            config.withdrawal_registry = fixture.service.withdrawal_registry().clone();
            config.required_current_head = Some(head.clone());
            drop(fixture.service);
            let reopened = LearningArtifactOwnerService::open(config)
                .fixture("reopen terminal publication history plus revocation");
            assert!(reopened.status(/*now*/ 26).ready);
            assert_eq!(
                reopened
                    .current_registry_view(/*now*/ 26)
                    .fixture("reopened current revoked registry")
                    .signed_head(),
                &head
            );
        }
    }
}

#[test]
fn another_real_pending_publication_still_blocks_revocation_after_a_current_closure() {
    let mut fixture = closed_ordinary();
    let (request, head) = prepared_revocation(
        &fixture.service,
        "dataset",
        "revoke-with-another-pending-publication",
        /*now*/ 25,
    );
    let next = successor(&fixture.service, &fixture.request);
    let pending = fixture
        .service
        .host
        .begin_publication(
            next.operation_id.clone(),
            next.admission.clone(),
            fixture.service.withdrawal_registry(),
            fixture.service.registry(),
            next.expected_registry_predecessor_head,
            next.now,
        )
        .fixture("real additional Prepared checkpoint");
    assert_eq!(pending.phase(), ArtifactPublicationPhaseV1::Prepared);
    let before = stored(fixture.directory.path());
    assert!(matches!(
        fixture.service.publish_dataset_revocation(request, head, /*now*/ 25),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::DatasetRevocationRecoveryRequired(operation)
        )) if operation == next.operation_id
    ));
    assert_eq!(stored(fixture.directory.path()), before);
    assert!(
        !fixture
            .directory
            .path()
            .join("dataset-revocations-v1")
            .exists()
    );
    let mut config = fixture.config.clone();
    config.now = 26;
    config.withdrawal_registry = fixture.service.withdrawal_registry().clone();
    config.required_current_head = Some(fixture.request.signed_current_head.clone());
    drop(fixture.service);
    let reopened = LearningArtifactOwnerService::open(config)
        .fixture("reopen retains the real pending operation");
    assert_eq!(reopened.recovery_required(), Some(&next.operation_id));
    assert!(!reopened.status(/*now*/ 26).ready);
}

#[test]
fn corrupt_current_closure_cannot_release_revocation_admission_or_be_rewritten() {
    let mut fixture = closed_ordinary();
    let (request, head) = prepared_revocation(
        &fixture.service,
        "dataset",
        "revoke-with-corrupt-closure",
        /*now*/ 25,
    );
    let path = closure_path(fixture.directory.path(), &fixture.request.operation_id);
    fs::write(&path, b"incomplete canonical closure").fixture("simulate torn canonical storage");
    let before = stored(fixture.directory.path());
    assert!(
        fixture
            .service
            .publish_dataset_revocation(request, head, /*now*/ 25)
            .is_err()
    );
    assert_eq!(stored(fixture.directory.path()), before);
    assert!(
        !fixture
            .directory
            .path()
            .join("dataset-revocations-v1")
            .exists()
    );
    let mut config = fixture.config.clone();
    config.now = 26;
    config.withdrawal_registry = fixture.service.withdrawal_registry().clone();
    config.required_current_head = Some(fixture.request.signed_current_head.clone());
    drop(fixture.service);
    assert!(LearningArtifactOwnerService::open(config).is_err());
    assert_eq!(stored(fixture.directory.path()), before);
}
