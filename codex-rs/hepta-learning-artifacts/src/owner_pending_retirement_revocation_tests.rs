//! Retired publication history must not prevent a later, authenticated Revoke.

use super::super::terminal_revocation_tests::prepared_revocation;
use super::*;
use pretty_assertions::assert_eq;

#[test]
fn retired_unpublished_history_allows_real_dataset_revocation_and_cold_reopen() {
    for phase in [
        ArtifactPublicationPhaseV1::Prepared,
        ArtifactPublicationPhaseV1::PayloadDurable,
        ArtifactPublicationPhaseV1::RegistryDurable,
    ] {
        let mut fixture = pending(phase);
        let operation = fixture.request.operation_id.clone();
        let advanced = advance(
            fixture.service.withdrawal_registry(),
            "dataset",
            "retirement-notice",
        );
        fixture
            .service
            .install_withdrawal_frontier(advanced)
            .fixture("install retirement frontier");
        let retired = fixture
            .service
            .retire_pending_after_withdrawal(&operation, /*now*/ 20)
            .fixture("retire actual unpublished checkpoint");
        let fresh = fresh_request(&fixture.service, &fixture.request);
        fixture
            .service
            .publish(fresh.clone())
            .fixture("publish independent fresh candidate");
        let revoked = advance(
            fixture.service.withdrawal_registry(),
            "clean-dataset",
            "fresh-dataset-withdrawal",
        );
        fixture
            .service
            .install_withdrawal_frontier(revoked.clone())
            .fixture("durable matching withdrawal for fresh candidate");
        let (request, head) = prepared_revocation(
            &fixture.service,
            "clean-dataset",
            "revoke-after-retirement",
            /*now*/ 22,
        );
        let before = files(fixture.directory.path());
        let receipt = fixture
            .service
            .publish_dataset_revocation(request.clone(), head.clone(), /*now*/ 22)
            .fixture("retired history does not masquerade as live pending publication");
        assert_eq!(
            fixture.service.registry().state(&id("fresh-candidate")),
            Some(crate::ArtifactState::Revoked)
        );
        assert_eq!(
            fixture
                .service
                .host
                .recover_publication(&operation)
                .fixture("retained retirement checkpoint")
                .fixture("original checkpoint exists")
                .checkpoint,
            retired.checkpoint
        );
        assert_eq!(
            fixture
                .service
                .acknowledged_publication_receipt(&fixture.request)
                .fixture("historical publication receipt lookup"),
            None
        );
        let after = files(fixture.directory.path());
        for (path, bytes) in &before {
            if path.starts_with("transactions") {
                assert_eq!(after.get(path), Some(bytes));
            }
        }
        assert_eq!(
            fixture
                .service
                .publish_dataset_revocation(request, head.clone(), /*now*/ 22)
                .fixture("exact revocation retry after retained retirement"),
            receipt
        );
        assert_eq!(files(fixture.directory.path()), after);

        let mut config = fixture.config.clone();
        config.now = 23;
        config.withdrawal_registry = revoked;
        config.required_current_head = Some(head.clone());
        drop(fixture.service);
        let reopened = LearningArtifactOwnerService::open(config)
            .fixture("cold reconcile retirement and acknowledged revocation");
        assert!(reopened.status(/*now*/ 23).ready);
        assert_eq!(
            reopened
                .current_registry_view(/*now*/ 23)
                .fixture("actual revoked current view")
                .signed_head(),
            &head
        );
        assert_eq!(
            reopened.registry().state(&id("fresh-candidate")),
            Some(crate::ArtifactState::Revoked)
        );
    }
}
