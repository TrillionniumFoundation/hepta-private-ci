use super::*;
use crate::DatasetWithdrawalNoticeV1;
use crate::LiveArtifactDatasetErrorV1;
use pretty_assertions::assert_eq;

fn published() -> (
    TempDir,
    LearningArtifactOwnerServiceConfigV1,
    LearningArtifactOwnerService,
    LearningArtifactPublishRequestV1,
) {
    let directory = artifact_test_dir();
    let mut config = configuration(&directory);
    let mut service = LearningArtifactOwnerService::open(config.clone()).fixture("publisher");
    let request = publish_request(&service);
    service
        .publish(request.clone())
        .fixture("actual publication");
    config.required_current_head = Some(request.signed_current_head.clone());
    drop(service);
    let service =
        LearningArtifactOwnerService::open(config.clone()).fixture("anchored original store");
    (directory, config, service, request)
}

fn withdrawn(
    service: &LearningArtifactOwnerService,
    dataset: Digest32,
) -> DatasetWithdrawalRegistry {
    let mut next = service.withdrawal_registry().clone();
    next.append(DatasetWithdrawalNoticeV1 {
        notice_id: id(&format!("withdrawal-{dataset}")),
        dataset_digest: dataset,
        source_tombstone_digest: digest("tombstone"),
        authority_id: id("withdrawal-authority"),
        credential_chain_digest: digest("withdrawal-credential"),
        signing_key_digest: digest("withdrawal-key"),
        authority_epoch: 1,
        issued_at: 20,
    })
    .fixture("original frontier append");
    next
}

#[test]
fn real_publication_binds_rich_support_and_dataset_without_rewriting_either() {
    let (_directory, _config, service, request) = published();
    let ack = service
        .acknowledged_publication_receipt(&request)
        .fixture("original ACK");
    let original_registry = service.registry().snapshot();
    let binding = service
        .bind_live_dataset_v1(manifest(), digest("dataset"), || Ok(20))
        .fixture("rich dataset binding");
    assert_eq!(
        binding.manifest(),
        service
            .registry()
            .manifest(&id("candidate"))
            .fixture("manifest")
    );
    assert_eq!(binding.dataset_digest(), digest("dataset"));
    assert_eq!(
        binding.manifest().support_digest,
        request.admission.validated_manifest.manifest_digest
    );
    assert_ne!(binding.manifest().support_digest, binding.dataset_digest());
    for _ in 0..2 {
        let current = service
            .current_registry_view(20)
            .fixture("actual CURRENT read");
        let observed = binding
            .with_current_with_clock(current, || Ok(20), |view| view.registry().snapshot())
            .fixture("bounded read");
        assert_eq!(observed, original_registry);
    }
    assert_eq!(
        service
            .acknowledged_publication_receipt(&request)
            .fixture("unchanged ACK"),
        ack
    );
    assert_eq!(service.registry().snapshot(), original_registry);
}

#[test]
fn rich_binding_rejects_wrong_dataset_or_manifest_before_consumption() {
    let (_directory, _config, service, request) = published();
    let before = service.registry().snapshot();
    assert!(matches!(
        service.bind_live_dataset_v1(manifest(), digest("other-dataset"), || Ok(20)),
        Err(LiveArtifactDatasetErrorV1::DatasetMismatch)
    ));
    let mut wrong = manifest();
    wrong.training_code_digest = digest("different-code");
    assert!(matches!(
        service.bind_live_dataset_v1(wrong, digest("dataset"), || Ok(20)),
        Err(LiveArtifactDatasetErrorV1::OwnerCurrentMismatch)
    ));
    let mut wrong = manifest();
    wrong.source_dataset_digests.push(digest("other-dataset"));
    assert!(matches!(
        service.bind_live_dataset_v1(wrong, digest("dataset"), || Ok(20)),
        Err(LiveArtifactDatasetErrorV1::DatasetMismatch)
    ));
    assert_eq!(service.registry().snapshot(), before);
    assert!(
        service
            .acknowledged_publication_receipt(&request)
            .fixture("original ACK")
            .is_some()
    );
}

#[test]
fn same_live_owner_frontier_extension_rechecks_dataset_without_resetting_current() {
    let (_directory, _config, mut service, _request) = published();
    let binding = service
        .bind_live_dataset_v1(manifest(), digest("dataset"), || Ok(20))
        .fixture("binding");
    let original_registry = service.registry().snapshot();
    let old_withdrawals = service.withdrawal_registry().clone();
    let next = withdrawn(&service, digest("unrelated"));
    service
        .install_withdrawal_frontier(next)
        .fixture("unrelated extension");
    binding
        .with_current_with_clock(
            service.current_registry_view(20).fixture("view"),
            || Ok(20),
            |_| (),
        )
        .fixture("unrelated extension does not revoke dataset");
    let next = withdrawn(&service, digest("dataset"));
    service
        .install_withdrawal_frontier(next)
        .fixture("actual dataset withdrawal");
    let used = std::cell::Cell::new(false);
    assert!(matches!(
        binding.with_current_with_clock(
            service.current_registry_view(20).fixture("same CURRENT"),
            || Ok(20),
            |_| used.set(true)
        ),
        Err(LiveArtifactDatasetErrorV1::Manifest(
            crate::ArtifactClosureError::WithdrawnDataset
        ))
    ));
    assert!(!used.get());
    assert!(matches!(
        service.install_withdrawal_frontier(old_withdrawals),
        Err(LearningArtifactOwnerServiceError::WithdrawalFrontierConflict)
    ));
    assert!(
        binding
            .with_current_with_clock(
                service.current_registry_view(20).fixture("view"),
                || Ok(20),
                |_| ()
            )
            .is_err()
    );
    assert_eq!(service.registry().snapshot(), original_registry);
}

#[test]
fn weak_dataset_binding_dies_on_original_drop_and_is_not_revived_by_reopen() {
    let (_directory, config, service, _request) = published();
    let binding = service
        .bind_live_dataset_v1(manifest(), digest("dataset"), || Ok(20))
        .fixture("binding");
    drop(service);
    let mut reopened = LearningArtifactOwnerService::open(config).fixture("same files new owner");
    assert!(matches!(
        binding.with_current_with_clock(
            reopened.current_registry_view(20).fixture("view"),
            || Ok(20),
            |_| ()
        ),
        Err(LiveArtifactDatasetErrorV1::Unavailable)
    ));
    let fresh = reopened
        .bind_live_dataset_v1(manifest(), digest("dataset"), || Ok(20))
        .fixture("new owner binding");
    fresh
        .with_current_with_clock(
            reopened.current_registry_view(20).fixture("view"),
            || Ok(20),
            |_| (),
        )
        .fixture("fresh read");
    let current = reopened
        .current_registry_view(20)
        .fixture("view before stop");
    reopened.begin_shutdown();
    assert!(matches!(
        fresh.with_current_with_clock(current, || Ok(20), |_| ()),
        Err(LiveArtifactDatasetErrorV1::Unavailable)
    ));
}

#[test]
fn live_binding_rechecks_original_lease_clock_and_exact_owner_binding() {
    let (_directory, _config, service, _request) = published();
    let binding = service
        .bind_live_dataset_v1(manifest(), digest("dataset"), || Ok(20))
        .fixture("binding");
    assert!(matches!(
        binding.with_current_with_clock(
            service.current_registry_view(20).fixture("view"),
            || Ok(19),
            |_| ()
        ),
        Err(LiveArtifactDatasetErrorV1::ClockOrLease)
    ));
    assert!(matches!(
        binding.with_current_with_clock(
            service.current_registry_view(20).fixture("retained view"),
            || Ok(1_001),
            |_| ()
        ),
        Err(LiveArtifactDatasetErrorV1::Authority(
            ArtifactOwnerHostError::WriterLeaseContext
        ))
    ));
    let mut clock_reads = 0;
    assert!(matches!(
        service.bind_live_dataset_v1(manifest(), digest("dataset"), || {
            clock_reads += 1;
            Ok(if clock_reads == 1 { 20 } else { 1_001 })
        }),
        Err(LiveArtifactDatasetErrorV1::Authority(
            ArtifactOwnerHostError::WriterLeaseContext
        ))
    ));
    assert_eq!(clock_reads, 2);
    let other_directory = artifact_test_dir();
    let mut other_config = configuration(&other_directory);
    other_config.storage_binding = digest("different-store-binding");
    let mut other = LearningArtifactOwnerService::open(other_config).fixture("other actual owner");
    let mut request = publish_request(&other);
    request.signed_current_head.binding = digest("different-store-binding");
    request.signed_current_head.signature = key()
        .sign(&request.signed_current_head.signing_bytes())
        .to_bytes();
    other.publish(request).fixture("other signed publication");
    assert!(matches!(
        binding.with_current_with_clock(
            other.current_registry_view(20).fixture("other current"),
            || Ok(20),
            |_| ()
        ),
        Err(LiveArtifactDatasetErrorV1::OwnerCurrentMismatch)
    ));
}

#[test]
fn bounded_read_excludes_original_frontier_install_until_consumer_returns() {
    let (_directory, _config, mut service, _request) = published();
    let binding = service
        .bind_live_dataset_v1(manifest(), digest("dataset"), || Ok(20))
        .fixture("binding");
    let current = service.current_registry_view(20).fixture("current");
    let next = withdrawn(&service, digest("dataset"));
    let (entered_tx, entered_rx) = std::sync::mpsc::channel();
    let (release_tx, release_rx) = std::sync::mpsc::channel();
    let (blocked_tx, blocked_rx) = std::sync::mpsc::channel();
    let timeout = std::time::Duration::from_secs(5);
    std::thread::scope(|scope| {
        let reader_binding = &binding;
        let reader = scope.spawn(move || {
            reader_binding.with_current_with_clock(
                current,
                || Ok(20),
                |_| {
                    entered_tx.send(()).fixture("entered consumer");
                    release_rx
                        .recv_timeout(timeout)
                        .fixture("release bounded consumer");
                },
            )
        });
        entered_rx.recv_timeout(timeout).fixture("reader active");
        let writer = scope.spawn(move || {
            assert!(service.live_reads.try_write().is_err());
            blocked_tx
                .send(())
                .fixture("actual read guard excludes writer");
            service
                .install_withdrawal_frontier(next)
                .fixture("install after read");
            service
        });
        blocked_rx
            .recv_timeout(timeout)
            .fixture("writer exclusion observed");
        release_tx.send(()).fixture("finish consumer");
        reader
            .join()
            .fixture("reader thread")
            .fixture("bounded read");
        let service = writer.join().fixture("writer thread");
        assert!(matches!(
            binding.with_current_with_clock(
                service.current_registry_view(20).fixture("view"),
                || Ok(20),
                |_| ()
            ),
            Err(LiveArtifactDatasetErrorV1::Manifest(
                crate::ArtifactClosureError::WithdrawnDataset
            ))
        ));
    });
}

#[test]
fn failed_original_publication_fences_previously_bound_reads() {
    let (directory, _config, mut service, request) = published();
    let binding = service
        .bind_live_dataset_v1(manifest(), digest("dataset"), || Ok(20))
        .fixture("binding");
    let current = service
        .current_registry_view(20)
        .fixture("view before failure");
    let path = fs::read_dir(directory.path().join("transactions"))
        .fixture("transaction files")
        .next()
        .fixture("one original checkpoint")
        .fixture("checkpoint entry")
        .path();
    fs::write(path, b"corrupt original checkpoint\n").fixture("real IO fault");
    assert!(service.publish(request.clone()).is_err());
    assert_eq!(service.recovery_required(), Some(&request.operation_id));
    assert!(matches!(
        binding.with_current_with_clock(current, || Ok(20), |_| ()),
        Err(LiveArtifactDatasetErrorV1::Unavailable)
    ));
}

#[cfg(unix)]
#[test]
fn retained_live_binding_rechecks_original_writer_inode_before_consumption() {
    use std::os::unix::fs::PermissionsExt as _;

    let (directory, _config, service, _request) = published();
    let binding = service
        .bind_live_dataset_v1(manifest(), digest("dataset"), || Ok(20))
        .fixture("original live binding");
    let current = service
        .current_registry_view(20)
        .fixture("view before substitution");
    let path = directory.path().join("writer").join("owner.lock");
    fs::rename(&path, directory.path().join("retained-original-owner.lock"))
        .fixture("retain original locked inode outside the owner path");
    fs::File::create(&path).fixture("replacement owner path");
    fs::set_permissions(&path, fs::Permissions::from_mode(/*mode*/ 0o600))
        .fixture("replacement has the same private mode");
    let used = std::cell::Cell::new(false);
    assert!(matches!(
        binding.with_current_with_clock(current, || Ok(20), |_| used.set(true)),
        Err(LiveArtifactDatasetErrorV1::Authority(
            ArtifactOwnerHostError::PathBoundary
        ))
    ));
    assert!(!used.get());
}

#[test]
fn provenance_restore_refreshes_live_clock_on_success_and_rejection() {
    let (_directory, _config, mut service, request) = published();
    let binding = service
        .bind_live_dataset_v1(manifest(), digest("dataset"), || Ok(20))
        .fixture("original live binding");
    let before = service.registry().snapshot();
    let ack = service
        .acknowledged_publication_receipt(&request)
        .fixture("original ACK");
    assert!(
        service
            .prepare_restore_manifest_provenance_v1(
                &request.signed_current_head,
                &id("candidate"),
                b"wrong",
                /*now*/ 21,
            )
            .is_err()
    );
    assert!(matches!(
        binding.with_current_with_clock(
            service.current_registry_view(21).fixture("same current"),
            || Ok(20),
            |_| ()
        ),
        Err(LiveArtifactDatasetErrorV1::ClockOrLease)
    ));
    let original = crate::closure_v2::canonical_manifest_bytes(&manifest())
        .fixture("original published manifest preimage");
    let plan = service
        .prepare_restore_manifest_provenance_v1(
            &request.signed_current_head,
            &id("candidate"),
            &original,
            /*now*/ 22,
        )
        .fixture("exact original restoration plan");
    service
        .restore_manifest_provenance_v1(&plan, /*now*/ 23)
        .fixture("exact already-persisted sidecar replay");
    assert!(matches!(
        binding.with_current_with_clock(
            service.current_registry_view(23).fixture("same current"),
            || Ok(22),
            |_| ()
        ),
        Err(LiveArtifactDatasetErrorV1::ClockOrLease)
    ));
    binding
        .with_current_with_clock(
            service.current_registry_view(23).fixture("current"),
            || Ok(23),
            |_| (),
        )
        .fixture("current original clock remains usable");
    assert_eq!(service.registry().snapshot(), before);
    assert_eq!(
        service
            .acknowledged_publication_receipt(&request)
            .fixture("retained ACK"),
        ack
    );
}

#[test]
fn actual_dataset_revoke_refreshes_live_registry_and_preserves_exact_retry() {
    let (_directory, _config, mut service, publication) = published();
    let binding = service
        .bind_live_dataset_v1(manifest(), digest("dataset"), || Ok(20))
        .fixture("original live binding");
    let mut withdrawals = service.withdrawal_registry().clone();
    let notice = withdrawals
        .append(DatasetWithdrawalNoticeV1 {
            notice_id: id("current-owner-withdrawal"),
            dataset_digest: digest("dataset"),
            source_tombstone_digest: digest("source-tombstone"),
            authority_id: id("source-owner"),
            credential_chain_digest: digest("source-credential"),
            signing_key_digest: digest("source-key"),
            authority_epoch: 1,
            issued_at: 20,
        })
        .fixture("host-delivered withdrawal frontier fixture");
    service
        .install_withdrawal_frontier(withdrawals)
        .fixture("original frontier install");
    let request = crate::DatasetRevocationRequest {
        operation_id: id("current-owner-revoke"),
        dataset_digest: digest("dataset"),
        source_revocation_digest: notice.event_digest,
        evaluator_id: id("owner-authority"),
    };
    let prepared = service
        .prepare_dataset_revocation(&request, /*now*/ 20)
        .fixture("original owner revocation preview");
    let mut head = publication.signed_current_head;
    head.witness.generation = head
        .witness
        .generation
        .next()
        .fixture("successor generation");
    head.witness.predecessor_head_digest = head.witness.head_digest;
    head.witness.head_digest = prepared.summary().after_head;
    head.signature = key().sign(&head.signing_bytes()).to_bytes();
    let receipt = service
        .publish_dataset_revocation(request.clone(), head.clone(), /*now*/ 20)
        .fixture("original owner durable Revoke");
    assert_eq!(
        service.registry().state(&id("candidate")),
        Some(crate::ArtifactState::Revoked)
    );
    let current = service
        .current_registry_view(20)
        .fixture("actual successor CURRENT");
    assert_eq!(current.receipt(), receipt.registry_receipt);
    let used = std::cell::Cell::new(false);
    assert!(matches!(
        binding.with_current_with_clock(current, || Ok(20), |_| used.set(true)),
        Err(LiveArtifactDatasetErrorV1::Manifest(
            crate::ArtifactClosureError::WithdrawnDataset
        ))
    ));
    assert!(!used.get());
    assert_eq!(
        service
            .publish_dataset_revocation(request, head, /*now*/ 20)
            .fixture("exact original retry"),
        receipt
    );
    assert_eq!(service.recovery_required(), None);
}
