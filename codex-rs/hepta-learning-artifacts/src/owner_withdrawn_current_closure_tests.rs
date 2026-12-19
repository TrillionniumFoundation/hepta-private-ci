//! Real owner phases and source withdrawals, never fabricated publication ACKs.

use super::*;
use crate::ArtifactCurrentClosureWithdrawalV1;
use pretty_assertions::assert_eq;

#[path = "owner_withdrawn_current_closure_recovery_tests.rs"]
mod recovery_tests;

fn withdrawn_path(root: &Path, operation: &StableId) -> PathBuf {
    let digest = Digest32::of_bytes(operation.as_str().as_bytes());
    root.join("transactions")
        .join(format!("{digest}.current-withdrawn"))
}

fn install_withdrawal(fixture: &mut CurrentPending, dataset: &str, notice: &str) {
    let next = advance(fixture.service.withdrawal_registry(), dataset, notice);
    fixture
        .service
        .install_withdrawal_frontier(next)
        .fixture("real owner withdrawal");
}

fn reopening(fixture: &CurrentPending, now: u64) -> LearningArtifactOwnerServiceConfigV1 {
    let mut config = fixture.config.clone();
    config.now = now;
    config.required_current_head = Some(fixture.request.signed_current_head.clone());
    config.withdrawal_registry = fixture.service.withdrawal_registry().clone();
    config
}

#[test]
fn withdrawn_current_closes_both_real_phases_after_expiry_without_ack_or_resurrection() {
    for phase in [
        ArtifactPublicationPhaseV1::RegistryDurable,
        ArtifactPublicationPhaseV1::WitnessDurable,
    ] {
        let mut candidate = manifest();
        candidate.expires_at = 21;
        candidate
            .source_dataset_digests
            .push(digest("second-source"));
        let mut fixture = current_pending(phase, candidate);
        let original = fixture
            .service
            .host
            .recover_publication(&fixture.request.operation_id)
            .fixture("original recovery")
            .fixture("pending")
            .checkpoint;
        install_withdrawal(&mut fixture, "unrelated", "first-unrelated");
        install_withdrawal(&mut fixture, "second-source", "first-matching");
        install_withdrawal(&mut fixture, "dataset", "later-matching");
        let before = stored(fixture.directory.path());
        let snapshot = fixture.service.withdrawal_registry().snapshot();
        let first = &snapshot.records()[1];
        // B2a still refuses the expired, withdrawn manifest. B2b requires the
        // specific real notice rather than treating that general error as proof.
        fixture
            .service
            .close_pending_current_after_withdrawal(&fixture.request, /*now*/ 22)
            .fixture_error("original admissible profile stays distinct");
        let closed = fixture
            .service
            .close_withdrawn_pending_current(&fixture.request, /*now*/ 22)
            .fixture("actual withdrawn CURRENT is historical, not ACKed");
        assert_eq!(closed.checkpoint(), &original);
        assert_eq!(closed.admission(), &fixture.request.admission);
        assert_eq!(
            closed.withdrawal(),
            ArtifactCurrentClosureWithdrawalV1 {
                dataset_digest: first.notice.dataset_digest,
                sequence: first.sequence.get(),
                event_digest: first.event_digest,
            }
        );
        assert_eq!(closed.closed_at(), 22);
        assert_eq!(closed.authority(), AuthorityPosture::DENY_ALL);
        assert_eq!(fixture.service.recovery_required(), None);
        assert_eq!(
            fixture.service.registry().snapshot(),
            fixture.staged.snapshot()
        );
        assert_eq!(
            fixture
                .service
                .acknowledged_publication_receipt(&fixture.request)
                .fixture("historical ACK lookup"),
            None
        );
        let after = stored(fixture.directory.path());
        for (path, bytes) in &before {
            assert_eq!(after.get(path), Some(bytes));
        }
        assert_eq!(after.len(), before.len() + 1);
        assert!(matches!(
            fixture.service.host.acknowledge(
                &mut fixture.transaction,
                fixture.service.withdrawal_registry(),
                /*now*/ 22
            ),
            Err(ArtifactOwnerHostError::PublicationClosedWithoutAcknowledgement)
        ));
        assert!(matches!(
            fixture.service.host.ensure_registry_durable(
                &mut fixture.transaction,
                &fixture.staged,
                fixture.service.withdrawal_registry(),
                fixture.config.storage_binding,
                /*now*/ 22
            ),
            Err(ArtifactOwnerHostError::PublicationClosedWithoutAcknowledgement)
        ));
        let mut old_request = fixture.request.clone();
        old_request.now = 22;
        assert!(matches!(
            fixture.service.publish(old_request),
            Err(LearningArtifactOwnerServiceError::Host(
                ArtifactOwnerHostError::PublicationClosedWithoutAcknowledgement
            ))
        ));
        fixture
            .service
            .close_pending_current_after_withdrawal(&fixture.request, /*now*/ 22)
            .fixture_error("cannot change terminal profile");
        fixture
            .service
            .retire_pending_after_withdrawal(&fixture.request.operation_id, /*now*/ 22)
            .fixture_error("already CURRENT cannot become unpublished");
        assert_eq!(fixture.service.recovery_required(), None);
        install_withdrawal(&mut fixture, "later-unrelated", "later-advance");
        let mut config = reopening(&fixture, /*now*/ 23);
        drop(fixture.service);
        let mut reopened = LearningArtifactOwnerService::open(config.clone())
            .fixture("cold exact historical cut with later withdrawal prefix");
        assert_eq!(reopened.recovery_required(), None);
        assert_eq!(
            reopened
                .close_withdrawn_pending_current(&fixture.request, /*now*/ 23)
                .fixture("exact history retry"),
            closed
        );
        assert_eq!(
            reopened
                .withdrawal_registry()
                .check_dataset_eligibility(&fixture.request.admission.validated_manifest),
            Err(crate::ArtifactClosureError::WithdrawnDataset)
        );
        let fresh = successor(&reopened, &fixture.request);
        reopened
            .publish(fresh.clone())
            .fixture("independent eligible successor progresses");
        config.now = 25;
        config.required_current_head = Some(fresh.signed_current_head.clone());
        drop(reopened);
        let mut reopened = LearningArtifactOwnerService::open(config)
            .fixture("reopen after actual successor CURRENT");
        assert_eq!(
            reopened
                .close_withdrawn_pending_current(&fixture.request, /*now*/ 25)
                .fixture("retained history under new CURRENT"),
            closed
        );
        assert_eq!(
            reopened
                .host
                .discover_current_head(/*now*/ 25)
                .fixture("CURRENT")
                .fixture("head")
                .signed,
            fresh.signed_current_head
        );
        assert_eq!(
            reopened
                .acknowledged_publication_receipt(&fixture.request)
                .fixture("old operation still has no ACK"),
            None
        );
    }
}

#[test]
fn withdrawn_current_requires_positive_source_evidence_and_preserves_original_b2a() {
    for expiry in [21, 1_000] {
        let mut candidate = manifest();
        candidate.expires_at = expiry;
        let mut fixture = current_pending(ArtifactPublicationPhaseV1::WitnessDurable, candidate);
        let before = stored(fixture.directory.path());
        fixture
            .service
            .close_withdrawn_pending_current(&fixture.request, /*now*/ 22)
            .fixture_error("no frontier advance");
        assert_eq!(stored(fixture.directory.path()), before);
        install_withdrawal(&mut fixture, "unrelated", "unrelated-only");
        let before = stored(fixture.directory.path());
        assert!(matches!(
            fixture
                .service
                .close_withdrawn_pending_current(&fixture.request, /*now*/ 22),
            Err(LearningArtifactOwnerServiceError::Host(
                ArtifactOwnerHostError::CurrentClosureNotPermitted
            ))
        ));
        assert_eq!(stored(fixture.directory.path()), before);
        assert_eq!(
            fixture.service.recovery_required(),
            Some(&fixture.request.operation_id)
        );
        if expiry == 1_000 {
            fixture
                .service
                .close_pending_current_after_withdrawal(&fixture.request, /*now*/ 22)
                .fixture("unrelated advance still closes through original B2a");
            fixture
                .service
                .close_withdrawn_pending_current(&fixture.request, /*now*/ 22)
                .fixture_error("B2a cannot be recategorized as withdrawn");
            assert_eq!(fixture.service.recovery_required(), None);
        } else {
            fixture
                .service
                .close_pending_current_after_withdrawal(&fixture.request, /*now*/ 22)
                .fixture_error("expiry alone does not grant either new disposition");
            assert_eq!(stored(fixture.directory.path()), before);
        }
    }
}

#[test]
fn withdrawn_current_refuses_unpublished_acknowledged_wrong_request_and_expired_head() {
    let mut unpublished = registry_pending(manifest());
    install_withdrawal(&mut unpublished, "dataset", "withdraw-before-current");
    let before = stored(unpublished.directory.path());
    unpublished
        .service
        .close_withdrawn_pending_current(&unpublished.request, /*now*/ 21)
        .fixture_error("RegistryDurable alone is not an actual CURRENT");
    assert_eq!(stored(unpublished.directory.path()), before);
    assert_eq!(
        unpublished.service.recovery_required(),
        Some(&unpublished.request.operation_id)
    );

    let mut fixture = current_pending(ArtifactPublicationPhaseV1::WitnessDurable, manifest());
    install_withdrawal(&mut fixture, "dataset", "withdraw-after-current");
    let before = stored(fixture.directory.path());
    let mut wrong = fixture.request.clone();
    wrong
        .admission
        .validated_manifest
        .manifest
        .training_code_digest = digest("wrong-code");
    fixture
        .service
        .close_withdrawn_pending_current(&wrong, /*now*/ 21)
        .fixture_error("full original admission must still validate");
    wrong = fixture.request.clone();
    wrong.signed_current_head.witness.expires_at = 999;
    wrong.signed_current_head.signature = key()
        .sign(&wrong.signed_current_head.signing_bytes())
        .to_bytes();
    fixture
        .service
        .close_withdrawn_pending_current(&wrong, /*now*/ 21)
        .fixture_error("another valid signature is not the exact actual CURRENT");
    assert_eq!(stored(fixture.directory.path()), before);
    // Keep the original writer lease valid while the independently signed
    // CURRENT expires. B2b must not reinterpret this failure as withdrawal.
    let mut renewed = reopening(&fixture, /*now*/ 22);
    renewed.writer_lease.lease_id = id("renewed-writer");
    renewed.writer_lease.lease_generation = 2;
    renewed.writer_lease.expires_at = 2_000;
    renewed.writer_lease.signature = key().sign(&renewed.writer_lease.signing_bytes()).to_bytes();
    drop(fixture.service);
    let mut service = LearningArtifactOwnerService::open(renewed)
        .fixture("new Host with actually signed current writer lease");
    assert!(matches!(
        service.close_withdrawn_pending_current(&fixture.request, /*now*/ 1_001),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::CurrentHeadExpired
        ))
    ));
    assert_eq!(stored(fixture.directory.path()), before);

    let directory = artifact_test_dir();
    let mut service =
        LearningArtifactOwnerService::open(configuration(&directory)).fixture("service");
    let request = publish_request(&service);
    let ack = service
        .publish(request.clone())
        .fixture("original actual ACK");
    let next = advance(
        service.withdrawal_registry(),
        "dataset",
        "withdraw-after-ack",
    );
    service.install_withdrawal_frontier(next).fixture("advance");
    let before = stored(directory.path());
    service
        .close_withdrawn_pending_current(&request, /*now*/ 21)
        .fixture_error("actual ACK is never replaced by new history");
    assert_eq!(stored(directory.path()), before);
    assert_eq!(
        service
            .acknowledged_publication_receipt(&request)
            .fixture("original ACK retained"),
        Some(ack)
    );
    assert_eq!(service.recovery_required(), None);
}
