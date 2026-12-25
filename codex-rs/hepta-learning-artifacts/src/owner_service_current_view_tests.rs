//! Real owner stores and signatures; synthetic qualifications, no external grants.
use super::*;

fn store_bytes(directory: &TempDir) -> std::collections::BTreeMap<PathBuf, Vec<u8>> {
    let mut files = std::collections::BTreeMap::new();
    for category in [
        "transactions",
        "payloads",
        "registries",
        "witnesses",
        "heads",
    ] {
        for entry in fs::read_dir(directory.path().join(category)).fixture("owner files") {
            let path = entry.fixture("owner entry").path();
            files.insert(path.clone(), fs::read(path).fixture("owner bytes"));
        }
    }
    files
}

fn next_request(
    service: &LearningArtifactOwnerService,
    name: &str,
    generation: u64,
) -> LearningArtifactPublishRequestV1 {
    let predecessor = service.registry().snapshot().head_digest;
    let mut candidate = manifest();
    candidate.artifact_id = id(name);
    let admission = admit_manifest_at_withdrawal_head_v3(
        service.withdrawal_registry(),
        service.withdrawal_registry().head_digest(),
        candidate,
        /*now*/ 20,
    )
    .fixture("next admission");
    let operation = id(&format!("operation-{name}"));
    let preview = ArtifactPublicationTransactionV1::begin(
        operation.clone(),
        admission.clone(),
        service.withdrawal_registry(),
        service.registry(),
        predecessor,
        /*now*/ 20,
    )
    .fixture("next preview");
    let mut staged = service.registry().clone();
    service
        .host
        .stage_compatibility_registration(&preview, &mut staged, /*now*/ 20)
        .fixture("next registry preview");
    let mut signed = SignedCurrentArtifactHeadV1 {
        withdrawal_scope_digest: service
            .withdrawal_registry()
            .scope_digest()
            .fixture("scope"),
        binding: service.storage_binding,
        witness: RegistryHeadWitnessV1 {
            registry_id: id("learning-artifacts"),
            generation: Generation::new(generation).fixture("head generation"),
            head_digest: staged.snapshot().head_digest,
            predecessor_head_digest: predecessor,
            authority_epoch: 1,
            signer_id: id("owner-authority"),
            signing_key_digest: Digest32::of_bytes(&key().verifying_key().to_bytes()),
            issued_at: 20,
            expires_at: 1_000,
        },
        signature: [0; 64],
    };
    signed.signature = key().sign(&signed.signing_bytes()).to_bytes();
    LearningArtifactPublishRequestV1 {
        operation_id: operation,
        admission,
        payload: b"payload".to_vec(),
        signed_current_head: signed,
        expected_registry_predecessor_head: predecessor,
        now: 20,
    }
}

#[test]
fn current_view_rechecks_original_head_expiry_and_scheduled_signer_revocation() {
    for scheduled in [false, true] {
        let directory = artifact_test_dir();
        let mut config = configuration(&directory);
        if scheduled {
            config.trust.head_signers[0].revoked_at = Some(40);
        }
        let mut service = LearningArtifactOwnerService::open(config).fixture("actual owner");
        let mut request = publish_request(&service);
        if !scheduled {
            request.signed_current_head.witness.expires_at = 30;
            request.signed_current_head.signature = key()
                .sign(&request.signed_current_head.signing_bytes())
                .to_bytes();
        }
        service.publish(request).fixture("actual publication");
        let view = service
            .current_registry_view(/*now*/ 20)
            .fixture("opaque current view");
        let before = store_bytes(&directory);
        let status = service.status(/*now*/ 20);
        service
            .revalidate_current_registry_view(&view, if scheduled { 39 } else { 30 })
            .fixture("still within original authority");
        let expired =
            service.revalidate_current_registry_view(&view, if scheduled { 40 } else { 31 });
        if scheduled {
            assert!(matches!(
                expired,
                Err(LearningArtifactOwnerServiceError::Host(
                    ArtifactOwnerHostError::SignerRevoked
                ))
            ));
        } else {
            assert!(matches!(
                expired,
                Err(LearningArtifactOwnerServiceError::Host(
                    ArtifactOwnerHostError::CurrentHeadExpired
                ))
            ));
        }
        assert!(matches!(
            service.revalidate_current_registry_view(&view, /*now*/ 19),
            Err(LearningArtifactOwnerServiceError::NonMonotonicTime)
        ));
        assert_eq!(service.status(/*now*/ 20), status);
        assert_eq!(store_bytes(&directory), before);
    }
}

#[test]
fn current_view_is_bound_to_live_storage_trust_key_and_epoch() {
    let original_directory = artifact_test_dir();
    let mut original = LearningArtifactOwnerService::open(configuration(&original_directory))
        .fixture("original owner");
    original
        .publish(publish_request(&original))
        .fixture("original publication");
    let original_view = original
        .current_registry_view(/*now*/ 20)
        .fixture("original opaque view");
    for change in 0..4 {
        let directory = artifact_test_dir();
        let mut config = configuration(&directory);
        let mut head_key = key();
        match change {
            0 => config.storage_binding = digest("another-owner-binding"),
            1 => config.trust.head_signers[0].revoked_at = Some(100),
            2 => {
                head_key = SigningKey::from_bytes(&[10; 32]);
                config.trust.head_signers[0].verifying_key = head_key.verifying_key().to_bytes();
            }
            _ => {
                config.trust.minimum_authority_epoch = 2;
                config.writer_lease.authority_epoch = 2;
                config.writer_lease.signature =
                    key().sign(&config.writer_lease.signing_bytes()).to_bytes();
            }
        }
        let mut service =
            LearningArtifactOwnerService::open(config).fixture("different valid owner");
        let mut request = publish_request(&service);
        request.signed_current_head.binding = service.storage_binding;
        request.signed_current_head.witness.signing_key_digest =
            Digest32::of_bytes(&head_key.verifying_key().to_bytes());
        if change == 3 {
            request.signed_current_head.witness.authority_epoch = 2;
        }
        request.signed_current_head.signature = head_key
            .sign(&request.signed_current_head.signing_bytes())
            .to_bytes();
        service
            .publish(request)
            .fixture("real replacement publication");
        let current = service
            .current_registry_view(/*now*/ 20)
            .fixture("replacement current view");
        let before = store_bytes(&directory);
        let status = service.status(/*now*/ 20);
        assert!(
            service
                .revalidate_current_registry_view(&original_view, /*now*/ 20)
                .is_err()
        );
        service
            .revalidate_current_registry_view(&current, /*now*/ 20)
            .fixture("own live view");
        assert_eq!(store_bytes(&directory), before);
        assert_eq!(service.status(/*now*/ 20), status);
    }
}

#[test]
fn current_view_rejects_advanced_head_and_real_reopened_recovery_fence() {
    let directory = artifact_test_dir();
    let mut config = configuration(&directory);
    let mut service = LearningArtifactOwnerService::open(config.clone()).fixture("owner");
    service
        .publish(publish_request(&service))
        .fixture("first publication");
    let old = service
        .current_registry_view(/*now*/ 20)
        .fixture("old view");
    let next = next_request(&service, "candidate-next", /*generation*/ 2);
    service
        .publish(next.clone())
        .fixture("second real publication");
    let before = store_bytes(&directory);
    assert!(matches!(
        service.revalidate_current_registry_view(&old, /*now*/ 20),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::CurrentHeadConflict
        ))
    ));
    let current = service
        .current_registry_view(/*now*/ 20)
        .fixture("new current view");
    service
        .revalidate_current_registry_view(&current, /*now*/ 20)
        .fixture("current head");
    assert_eq!(store_bytes(&directory), before);

    let pending = next_request(&service, "candidate-pending", /*generation*/ 3);
    service
        .host
        .begin_publication(
            pending.operation_id.clone(),
            pending.admission,
            service.withdrawal_registry(),
            service.registry(),
            pending.expected_registry_predecessor_head,
            /*now*/ 20,
        )
        .fixture("actual durable prepared operation");
    config.required_current_head = Some(next.signed_current_head);
    config.now = 21;
    drop(service);
    let reopened = LearningArtifactOwnerService::open(config).fixture("owner recovery");
    assert_eq!(reopened.recovery_required(), Some(&pending.operation_id));
    let before = store_bytes(&directory);
    let status = reopened.status(/*now*/ 21);
    assert!(
        matches!(reopened.revalidate_current_registry_view(&current, /*now*/ 21),
        Err(LearningArtifactOwnerServiceError::RecoveryRequired(operation))
            if operation == pending.operation_id)
    );
    assert_eq!(store_bytes(&directory), before);
    assert_eq!(reopened.status(/*now*/ 21), status);
}
