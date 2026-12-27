//! Actual owner phases, immutable files and withdrawal cuts. No ACK is forged.

use super::*;
use crate::DatasetWithdrawalNoticeV1;
use crate::test_support::FixtureError;
use pretty_assertions::assert_eq;
use std::collections::BTreeMap;
use std::path::Path;

#[path = "owner_current_closure_recovery_tests.rs"]
mod recovery_tests;

#[path = "owner_withdrawn_current_closure_tests.rs"]
mod withdrawn_tests;

struct CurrentPending {
    directory: TempDir,
    config: LearningArtifactOwnerServiceConfigV1,
    service: LearningArtifactOwnerService,
    request: LearningArtifactPublishRequestV1,
    transaction: ArtifactPublicationTransactionV1,
    staged: ArtifactRegistry,
}

fn registry_pending(candidate: LearningArtifactManifestV2) -> CurrentPending {
    let directory = artifact_test_dir();
    let config = configuration(&directory);
    let service = LearningArtifactOwnerService::open(config.clone()).fixture("actual service");
    let mut request = publish_request(&service);
    request.admission = admit_manifest_at_withdrawal_head_v3(
        service.withdrawal_registry(),
        service.withdrawal_registry().head_digest(),
        candidate,
        request.now,
    )
    .fixture("actual full candidate admission");
    let transaction = service
        .host
        .begin_publication(
            request.operation_id.clone(),
            request.admission.clone(),
            service.withdrawal_registry(),
            service.registry(),
            request.expected_registry_predecessor_head,
            request.now,
        )
        .fixture("actual Prepared");
    let mut staged = service.registry().clone();
    service
        .host
        .stage_compatibility_registration(&transaction, &mut staged, request.now)
        .fixture("original full projection");
    request.signed_current_head.witness.head_digest = staged.snapshot().head_digest;
    request.signed_current_head.signature = key()
        .sign(&request.signed_current_head.signing_bytes())
        .to_bytes();
    let mut transaction = transaction;
    service
        .host
        .ensure_payload_durable(&mut transaction, &staged, &request.payload, request.now)
        .fixture("actual payload");
    service
        .host
        .ensure_registry_durable(
            &mut transaction,
            &staged,
            service.withdrawal_registry(),
            config.storage_binding,
            request.now,
        )
        .fixture("actual RegistryDurable");
    CurrentPending {
        directory,
        config,
        service,
        request,
        transaction,
        staged,
    }
}

fn current_pending(
    phase: ArtifactPublicationPhaseV1,
    candidate: LearningArtifactManifestV2,
) -> CurrentPending {
    let mut fixture = registry_pending(candidate);
    let digest = Digest32::of_bytes(fixture.request.operation_id.as_str().as_bytes());
    let blocked = fixture
        .directory
        .path()
        .join("transactions")
        .join(format!("{digest}-3.checkpoint"));
    if phase == ArtifactPublicationPhaseV1::RegistryDurable {
        fixture
            .service
            .host
            .witness_checkpoint_obstruction
            .store(/*val*/ true, std::sync::atomic::Ordering::Relaxed);
    }
    let result = fixture.service.host.ensure_witness_durable(
        &mut fixture.transaction,
        &fixture.request.signed_current_head,
        fixture.service.withdrawal_registry(),
        fixture.request.now,
    );
    match phase {
        ArtifactPublicationPhaseV1::RegistryDurable => {
            result.fixture_error("real CURRENT may commit before checkpoint failure");
            fs::remove_dir(blocked).fixture("release the test-only obstruction");
        }
        ArtifactPublicationPhaseV1::WitnessDurable => {
            result.fixture("actual WitnessDurable");
        }
        _ => panic!("fixture requires an actual CURRENT and an unacknowledged phase"),
    }
    assert_eq!(
        fixture
            .service
            .host
            .recover_publication(&fixture.request.operation_id)
            .fixture("read real checkpoint")
            .fixture("checkpoint exists")
            .checkpoint
            .phase,
        phase
    );
    assert_eq!(
        fixture
            .service
            .host
            .discover_current_head(fixture.request.now)
            .fixture("discover actual CURRENT")
            .fixture("CURRENT exists")
            .signed,
        fixture.request.signed_current_head
    );
    fixture
}

fn advance(
    previous: &DatasetWithdrawalRegistry,
    dataset: &str,
    notice: &str,
) -> DatasetWithdrawalRegistry {
    let mut next = previous.clone();
    next.append(DatasetWithdrawalNoticeV1 {
        notice_id: id(notice),
        dataset_digest: digest(dataset),
        source_tombstone_digest: digest(notice),
        authority_id: id("dataset-authority"),
        credential_chain_digest: digest("credential"),
        signing_key_digest: digest("withdrawal-key"),
        authority_epoch: 1,
        issued_at: 21,
    })
    .fixture("actual monotonic withdrawal");
    next
}

fn stored(root: &Path) -> BTreeMap<PathBuf, Vec<u8>> {
    let mut result = BTreeMap::new();
    let mut directories = vec![root.to_owned()];
    while let Some(directory) = directories.pop() {
        for entry in fs::read_dir(directory).fixture("read owner directory") {
            let entry = entry.fixture("owner entry");
            if entry.file_type().fixture("entry kind").is_dir() {
                directories.push(entry.path());
            } else {
                result.insert(
                    entry
                        .path()
                        .strip_prefix(root)
                        .fixture("relative")
                        .to_owned(),
                    fs::read(entry.path()).fixture("actual bytes"),
                );
            }
        }
    }
    result
}

fn closure_path(root: &Path, operation: &StableId) -> PathBuf {
    let digest = Digest32::of_bytes(operation.as_str().as_bytes());
    root.join("transactions")
        .join(format!("{digest}.current-closed"))
}

fn successor(
    service: &LearningArtifactOwnerService,
    template: &LearningArtifactPublishRequestV1,
) -> LearningArtifactPublishRequestV1 {
    let mut request = template.clone();
    request.operation_id = id("successor-operation");
    request.now = 24;
    let mut candidate = manifest();
    candidate.artifact_id = id("successor-candidate");
    candidate.source_dataset_digests = vec![digest("successor-dataset")];
    request.admission = admit_manifest_at_withdrawal_head_v3(
        service.withdrawal_registry(),
        service.withdrawal_registry().head_digest(),
        candidate,
        request.now,
    )
    .fixture("fresh admission at current actual frontier");
    request.expected_registry_predecessor_head = service.registry().snapshot().head_digest;
    let preview = ArtifactPublicationTransactionV1::begin(
        request.operation_id.clone(),
        request.admission.clone(),
        service.withdrawal_registry(),
        service.registry(),
        request.expected_registry_predecessor_head,
        request.now,
    )
    .fixture("actual successor preview");
    let mut staged = service.registry().clone();
    service
        .host
        .stage_compatibility_registration(&preview, &mut staged, request.now)
        .fixture("successor projection");
    request.signed_current_head.witness.generation = service
        .host
        .discover_current_head(request.now)
        .fixture("actual current")
        .fixture("current exists")
        .signed
        .witness
        .generation
        .next()
        .fixture("next signed generation");
    request.signed_current_head.witness.head_digest = staged.snapshot().head_digest;
    request.signed_current_head.witness.predecessor_head_digest =
        request.expected_registry_predecessor_head;
    request.signed_current_head.witness.issued_at = request.now;
    request.signed_current_head.signature = key()
        .sign(&request.signed_current_head.signing_bytes())
        .to_bytes();
    request
}

#[test]
fn current_pending_closes_without_ack_and_remains_historical_after_expiry_withdrawal_and_successor()
{
    for phase in [
        ArtifactPublicationPhaseV1::RegistryDurable,
        ArtifactPublicationPhaseV1::WitnessDurable,
    ] {
        let mut candidate = manifest();
        candidate.expires_at = 21;
        candidate
            .source_dataset_digests
            .push(digest("second-source"));
        candidate.lineage_digests.push(digest("second-lineage"));
        // The existing generic profile records these as provenance. This test
        // does not claim that a multi-parent V2 field creates V1 dependency edges.
        candidate.predecessor_ids = vec![id("parent-a"), id("parent-b")];
        candidate.rollback_predecessor = Some(id("parent-a"));
        let mut fixture = current_pending(phase, candidate);
        let original = fixture
            .service
            .host
            .recover_publication(&fixture.request.operation_id)
            .fixture("original checkpoint")
            .fixture("pending")
            .checkpoint;
        let next = advance(
            fixture.service.withdrawal_registry(),
            "unrelated",
            "advance-one",
        );
        fixture
            .service
            .install_withdrawal_frontier(next)
            .fixture("advance real owner frontier");
        let before = stored(fixture.directory.path());
        let closed = fixture
            .service
            .close_pending_current_after_withdrawal(&fixture.request, /*now*/ 21)
            .fixture("close actual CURRENT without ACK");
        assert_eq!(closed.checkpoint, original);
        assert_eq!(closed.admission, fixture.request.admission);
        assert_eq!(closed.authority, AuthorityPosture::DENY_ALL);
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
        assert_eq!(
            fixture
                .service
                .close_pending_current_after_withdrawal(&fixture.request, /*now*/ 22)
                .fixture("exact history retry after manifest expiry"),
            closed
        );
        assert!(matches!(
            fixture.service.host.acknowledge(
                &mut fixture.transaction,
                fixture.service.withdrawal_registry(),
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
        assert!(matches!(
            fixture
                .service
                .retire_pending_after_withdrawal(&fixture.request.operation_id, /*now*/ 22),
            Err(LearningArtifactOwnerServiceError::Host(
                ArtifactOwnerHostError::PublicationClosedWithoutAcknowledgement
            ))
        ));
        assert_eq!(fixture.service.recovery_required(), None);
        let next = advance(
            fixture.service.withdrawal_registry(),
            "dataset",
            "withdraw-after-closing",
        );
        fixture
            .service
            .install_withdrawal_frontier(next)
            .fixture("later real candidate withdrawal");
        let mut config = fixture.config.clone();
        config.now = 23;
        config.required_current_head = Some(fixture.request.signed_current_head.clone());
        config.withdrawal_registry = fixture.service.withdrawal_registry().clone();
        drop(fixture.service);
        let mut reopened = LearningArtifactOwnerService::open(config.clone())
            .fixture("cold history remains closed at its own cut");
        assert_eq!(reopened.recovery_required(), None);
        assert_eq!(
            reopened
                .acknowledged_publication_receipt(&fixture.request)
                .fixture("still no ACK"),
            None
        );
        assert!(
            reopened
                .withdrawal_registry()
                .admit_manifest(
                    fixture
                        .request
                        .admission
                        .validated_manifest
                        .manifest
                        .clone(),
                    /*now*/ 23
                )
                .is_err()
        );
        assert_eq!(
            reopened
                .close_pending_current_after_withdrawal(&fixture.request, /*now*/ 23)
                .fixture("historical result does not reauthorize use"),
            closed
        );
        let fresh = successor(&reopened, &fixture.request);
        reopened
            .publish(fresh.clone())
            .fixture("unrelated real successor can progress");
        config.now = 25;
        config.required_current_head = Some(fresh.signed_current_head.clone());
        drop(reopened);
        let mut reopened =
            LearningArtifactOwnerService::open(config).fixture("reopen after legitimate successor");
        assert_eq!(
            reopened
                .close_pending_current_after_withdrawal(&fixture.request, /*now*/ 25)
                .fixture("old closure stays historical under new CURRENT"),
            closed
        );
        assert_eq!(
            reopened
                .host
                .discover_current_head(/*now*/ 25)
                .fixture("current")
                .fixture("head")
                .signed,
            fresh.signed_current_head
        );
    }
}

#[test]
fn current_closure_refuses_unpublished_withdrawn_acknowledged_and_mismatched_requests() {
    let mut unpublished = registry_pending(manifest());
    let next = advance(
        unpublished.service.withdrawal_registry(),
        "unrelated",
        "advance",
    );
    unpublished
        .service
        .install_withdrawal_frontier(next)
        .fixture("advance");
    let before = stored(unpublished.directory.path());
    assert!(matches!(
        unpublished
            .service
            .close_pending_current_after_withdrawal(&unpublished.request, /*now*/ 21),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::CurrentClosureNotPermitted
        ))
    ));
    assert_eq!(stored(unpublished.directory.path()), before);
    assert_eq!(
        unpublished.service.recovery_required(),
        Some(&unpublished.request.operation_id)
    );

    for dataset in ["unrelated", "dataset"] {
        let mut fixture = current_pending(ArtifactPublicationPhaseV1::WitnessDurable, manifest());
        let before = stored(fixture.directory.path());
        fixture
            .service
            .close_pending_current_after_withdrawal(&fixture.request, /*now*/ 21)
            .fixture_error("unchanged withdrawal frontier cannot close");
        assert_eq!(stored(fixture.directory.path()), before);
        let next = advance(fixture.service.withdrawal_registry(), dataset, "advance");
        fixture
            .service
            .install_withdrawal_frontier(next)
            .fixture("advance");
        let before = stored(fixture.directory.path());
        let mut wrong = fixture.request.clone();
        wrong
            .admission
            .validated_manifest
            .manifest
            .training_code_digest = digest("changed-code");
        fixture
            .service
            .close_pending_current_after_withdrawal(&wrong, /*now*/ 21)
            .fixture_error("full admission, not only public digest fields");
        assert_eq!(stored(fixture.directory.path()), before);
        if dataset == "dataset" {
            fixture
                .service
                .close_pending_current_after_withdrawal(&fixture.request, /*now*/ 21)
                .fixture_error("already withdrawn candidate remains B2b");
            assert_eq!(stored(fixture.directory.path()), before);
            assert_eq!(
                fixture.service.recovery_required(),
                Some(&fixture.request.operation_id)
            );
        } else {
            fixture
                .service
                .close_pending_current_after_withdrawal(&fixture.request, /*now*/ 21)
                .fixture("correct unwithdrawn request still closes");
        }
    }
    let directory = artifact_test_dir();
    let mut service =
        LearningArtifactOwnerService::open(configuration(&directory)).fixture("service");
    let request = publish_request(&service);
    let ack = service.publish(request.clone()).fixture("actual ACK");
    let next = advance(service.withdrawal_registry(), "unrelated", "advance");
    service.install_withdrawal_frontier(next).fixture("advance");
    let before = stored(directory.path());
    service
        .close_pending_current_after_withdrawal(&request, /*now*/ 21)
        .fixture_error("ACK is never recategorized");
    assert_eq!(stored(directory.path()), before);
    assert_eq!(
        service
            .acknowledged_publication_receipt(&request)
            .fixture("original ACK"),
        Some(ack)
    );
    assert_eq!(service.recovery_required(), None);
}
