use super::super::original_test_support as fixture;
use super::super::revocation_tests::published;
use super::*;
use crate::ArtifactState;
use crate::DatasetWithdrawalNoticeV1;
use crate::OriginalArtifactPublicationContextV1;
use crate::RegistryHeadWitnessV1;
use crate::admit_manifest_at_withdrawal_head_v3;
use crate::test_support::FixtureValue;
use codex_hepta_types::Generation;
use ed25519_dalek::Signer;
use pretty_assertions::assert_eq;
use std::collections::BTreeMap;
use std::fs;
#[cfg(unix)]
use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::path::PathBuf;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

fn files(root: &Path) -> BTreeMap<PathBuf, Vec<u8>> {
    let mut pending = vec![root.to_owned()];
    let mut result = BTreeMap::new();
    while let Some(path) = pending.pop() {
        if path.is_dir() {
            pending.extend(
                fs::read_dir(path)
                    .fixture("owner directory")
                    .map(|entry| entry.fixture("owner entry").path()),
            );
        } else {
            let relative = path.strip_prefix(root).fixture("relative owner path");
            // These actual OS locks remain held by the fixture. Reopening
            // either lock is not part of a publication-byte comparison.
            if relative != Path::new("writer/owner.lock")
                && relative != Path::new("writer/current-observation.lock")
            {
                result.insert(relative.to_owned(), fs::read(&path).fixture("owner bytes"));
            }
        }
    }
    result
}

fn ready() -> (
    fixture::TestDir,
    LearningArtifactOwnerService,
    DatasetRevocationRequest,
    SignedCurrentArtifactHeadV1,
) {
    let (directory, _config, mut service, named) = published();
    let mut withdrawals = service.withdrawal_registry().clone();
    let notice = withdrawals
        .append(DatasetWithdrawalNoticeV1 {
            notice_id: fixture::id("dataset-withdrawal"),
            dataset_digest: fixture::digest("dataset"),
            source_tombstone_digest: fixture::digest("source tombstone"),
            authority_id: fixture::id("source-owner"),
            credential_chain_digest: fixture::digest("source credentials"),
            signing_key_digest: fixture::digest("source key"),
            authority_epoch: 1,
            issued_at: 20,
        })
        .fixture("host-authenticated source notice fixture");
    let request = DatasetRevocationRequest {
        operation_id: fixture::id("dataset-revocation"),
        dataset_digest: fixture::digest("dataset"),
        source_revocation_digest: notice.event_digest,
        evaluator_id: fixture::id("owner-authority"),
    };
    service
        .install_withdrawal_frontier(withdrawals)
        .fixture("settled source frontier");
    let prepared = service
        .prepare_dataset_revocation(&request, /*now*/ 20)
        .fixture("exact retained manifest preview");
    let mut head = named.signed_current_head;
    head.witness.head_digest = prepared.summary().after_head;
    head.signature = fixture::key().sign(&head.signing_bytes()).to_bytes();
    (directory, service, request, head)
}

#[test]
fn dataset_revocation_uses_the_original_observation_fence_and_releases_it_after_ack() {
    let (directory, mut service, request, head) = ready();
    #[cfg(any(target_os = "linux", target_os = "macos"))]
    let reader = crate::ArtifactOwnerCurrentReaderV1::open(
        &directory.root,
        fixture::trust(
            &fixture::key(),
            service
                .withdrawal_registry()
                .scope_digest()
                .fixture("scope"),
        ),
        service
            .host
            .discover_current_head(/*now*/ 20)
            .fixture("current before Revoke")
            .fixture("published current")
            .signed,
    )
    .fixture("independent observed reader");
    let guard = service
        .host
        .acquire_current_observation_exclusive()
        .fixture("hold actual observation lock");
    let before = files(&directory.root);
    assert!(matches!(
        service.prepare_dataset_revocation(&request, /*now*/ 20),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::CurrentObservationBusy
        ))
    ));
    assert!(matches!(
        service.publish_dataset_revocation(request.clone(), head.clone(), /*now*/ 20),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::CurrentObservationBusy
        ))
    ));
    assert_eq!(files(&directory.root), before);
    assert_eq!(service.recovery_required(), None);
    drop(guard);
    let receipt = service
        .publish_dataset_revocation(request, head.clone(), /*now*/ 20)
        .fixture("publish under available observation fence");
    assert!(service.observation_guard.is_none());
    assert_eq!(service.recovery_required(), None);
    let view = service
        .current_registry_view(/*now*/ 20)
        .fixture("settled view");
    assert_eq!(view.signed_head(), &head);
    assert_eq!(view.receipt(), receipt.registry_receipt);
    assert_eq!(
        view.registry().state(&fixture::id("candidate")),
        Some(ArtifactState::Revoked)
    );
    #[cfg(any(target_os = "linux", target_os = "macos"))]
    assert_eq!(
        reader
            .current_registry_view(/*now*/ 20)
            .fixture("dataset ACK is wired into the observed store")
            .receipt(),
        receipt.registry_receipt
    );
}

#[test]
fn dataset_revocation_refuses_a_frontier_whose_actual_installation_is_uncertain() {
    let (directory, mut service, request, head) = ready();
    let mut next = service.withdrawal_registry().clone();
    next.append(DatasetWithdrawalNoticeV1 {
        notice_id: fixture::id("later-withdrawal"),
        dataset_digest: fixture::digest("unrelated dataset"),
        source_tombstone_digest: fixture::digest("later tombstone"),
        authority_id: fixture::id("source-owner"),
        credential_chain_digest: fixture::digest("source credentials"),
        signing_key_digest: fixture::digest("source key"),
        authority_epoch: 1,
        issued_at: 20,
    })
    .fixture("extended frontier");
    let pending = directory.root.join("withdrawal.pending");
    fs::write(&pending, b"interrupted original frontier").fixture("physical pending fault");
    #[cfg(unix)]
    fs::set_permissions(&pending, fs::Permissions::from_mode(/*mode*/ 0o600))
        .fixture("private pending fault");
    assert!(service.install_withdrawal_frontier(next).is_err());
    let before = files(&directory.root);
    assert!(matches!(
        service.prepare_dataset_revocation(&request, /*now*/ 20),
        Err(LearningArtifactOwnerServiceError::WithdrawalDurabilityUnknown)
    ));
    assert!(matches!(
        service.publish_dataset_revocation(request, head, /*now*/ 20),
        Err(LearningArtifactOwnerServiceError::WithdrawalDurabilityUnknown)
    ));
    assert_eq!(files(&directory.root), before);
    assert!(!service.withdrawals_settled());
}

#[cfg(unix)]
#[test]
fn dataset_revocation_reconciles_a_retired_original_operation_without_erasing_its_history() {
    let (directory, mut service, request, head) = ready();
    let mut abandoned = fixture::manifest();
    abandoned.artifact_id = fixture::id("abandoned-candidate");
    abandoned.source_dataset_digests = vec![fixture::digest("unpublished dataset")];
    let admission = admit_manifest_at_withdrawal_head_v3(
        service.withdrawal_registry(),
        service.withdrawal_registry().head_digest(),
        abandoned,
        /*now*/ 20,
    )
    .fixture("unrelated original admission");
    let operation = fixture::id("retired-original");
    let transaction = service
        .host
        .begin_publication(
            operation.clone(),
            admission,
            service.withdrawal_registry(),
            service.registry(),
            service.registry().snapshot().head_digest,
            /*now*/ 20,
        )
        .fixture("actual original Prepared checkpoint");
    let mut next = service.withdrawal_registry().clone();
    next.append(DatasetWithdrawalNoticeV1 {
        notice_id: fixture::id("retirement-cut"),
        dataset_digest: fixture::digest("unpublished dataset"),
        source_tombstone_digest: fixture::digest("retirement tombstone"),
        authority_id: fixture::id("source-owner"),
        credential_chain_digest: fixture::digest("source credentials"),
        signing_key_digest: fixture::digest("source key"),
        authority_epoch: 1,
        issued_at: 20,
    })
    .fixture("actual retirement withdrawal cut");
    service
        .install_withdrawal_frontier(next)
        .fixture("persist retirement cut");
    let retired = service
        .retire_pending_after_withdrawal(&operation, /*now*/ 20)
        .fixture("retire the actual unpublished operation");
    assert_eq!(retired.checkpoint.phase, transaction.phase());
    assert_eq!(
        service
            .host
            .recovery_required_operations()
            .fixture("original non-ACK journal"),
        vec![retired.checkpoint.clone()]
    );
    let receipt = service
        .publish_dataset_revocation(request.clone(), head.clone(), /*now*/ 20)
        .fixture("retirement is a verified disposition, not an unresolved operation");
    assert_eq!(
        service
            .host
            .recovery_required_operations()
            .fixture("retained original history"),
        vec![retired.checkpoint]
    );
    let scope = service
        .withdrawal_registry()
        .scope_digest()
        .fixture("scope");
    let config = LearningArtifactOwnerServiceConfigV1 {
        root: directory.root.clone(),
        trust: fixture::trust(&fixture::key(), scope),
        writer_lease: fixture::lease(&fixture::key(), scope),
        required_current_head: Some(head.clone()),
        withdrawal_registry: service.withdrawal_registry().clone(),
        storage_binding: fixture::digest("binding"),
        now: 20,
    };
    drop(service);
    let mut reopened = LearningArtifactOwnerService::open(config).fixture("anchored restart");
    let before = files(&directory.root);
    assert_eq!(
        reopened
            .publish_dataset_revocation(request, head, /*now*/ 20)
            .fixture("historical dataset ACK after retirement reconciliation"),
        receipt
    );
    assert_eq!(files(&directory.root), before);
    assert_eq!(reopened.recovery_required(), None);
}

#[test]
fn dataset_revocation_cannot_reuse_a_live_or_physically_fenced_original_preparation() {
    let directory = crate::test_support::artifact_test_dir();
    let now = u64::try_from(
        SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .fixture("current time")
            .as_millis(),
    )
    .fixture("current milliseconds");
    let mut config = super::super::tests::configuration(&directory);
    config.now = now;
    config.writer_lease.expires_at = u64::MAX;
    config.writer_lease.signature = fixture::key()
        .sign(&config.writer_lease.signing_bytes())
        .to_bytes();
    for signers in [
        &mut config.trust.writer_signers,
        &mut config.trust.head_signers,
    ] {
        for signer in signers {
            signer.expires_at = u64::MAX;
        }
    }
    let mut manifest = fixture::manifest();
    manifest.created_at = now;
    manifest.expires_at = u64::MAX;
    let admission = admit_manifest_at_withdrawal_head_v3(
        &config.withdrawal_registry,
        config.withdrawal_registry.head_digest(),
        manifest,
        now,
    )
    .fixture("original current-time admission");
    let context = OriginalArtifactPublicationContextV1 {
        operation_id: fixture::id("same-operation"),
        admission,
        expected_registry_predecessor_head: Digest32::ZERO,
    };
    let mut service = LearningArtifactOwnerService::open(config).fixture("original owner");
    let prepared = service
        .prepare_original_registry(context.clone(), b"payload")
        .fixture("real original RegistryDurable continuation");
    let registry_receipt = prepared.registry_durable().registry_receipt();
    let mut head = SignedCurrentArtifactHeadV1 {
        withdrawal_scope_digest: context.admission.withdrawal_scope_digest,
        binding: registry_receipt.binding,
        witness: RegistryHeadWitnessV1 {
            registry_id: fixture::id("learning-artifacts"),
            generation: Generation::new(/*value*/ 1).fixture("generation"),
            head_digest: registry_receipt.head_digest,
            predecessor_head_digest: Digest32::ZERO,
            authority_epoch: 1,
            signer_id: fixture::id("owner-authority"),
            signing_key_digest: Digest32::of_bytes(&fixture::key().verifying_key().to_bytes()),
            issued_at: now,
            expires_at: u64::MAX,
        },
        signature: [0; 64],
    };
    head.signature = fixture::key().sign(&head.signing_bytes()).to_bytes();
    let request = DatasetRevocationRequest {
        operation_id: context.operation_id.clone(),
        dataset_digest: fixture::digest("dataset"),
        source_revocation_digest: fixture::digest("source notice"),
        evaluator_id: fixture::id("owner-authority"),
    };
    let before = files(directory.path());
    assert!(matches!(
        service.prepare_restore_manifest_provenance_v1(
            &head, &fixture::id("candidate"), b"not consumed while pending", now,
        ),
        Err(LearningArtifactOwnerServiceError::RecoveryRequired(operation))
            if operation == context.operation_id
    ));
    assert!(matches!(
        service.prepare_dataset_revocation(&request, now),
        Err(LearningArtifactOwnerServiceError::RecoveryRequired(operation))
            if operation == context.operation_id
    ));
    assert!(matches!(
        service.publish_dataset_revocation(request.clone(), head.clone(), now),
        Err(LearningArtifactOwnerServiceError::RecoveryRequired(operation))
            if operation == context.operation_id
    ));
    assert_eq!(files(directory.path()), before);
    drop(prepared);
    let registry = directory.path().join("registries").join(format!(
        "{}-{}.snapshot",
        registry_receipt.head_digest, registry_receipt.file_digest
    ));
    fs::rename(&registry, directory.path().join("retained-registry-fault"))
        .fixture("remove the recorded physical registry");
    assert!(service.read_original_registry_durable(&context).is_err());
    assert!(service.original_preparation_fenced.load(Ordering::Acquire));
    let fenced = files(directory.path());
    assert!(matches!(
        service.prepare_restore_manifest_provenance_v1(
            &head,
            &fixture::id("candidate"),
            b"not consumed after physical failure",
            now,
        ),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::Indeterminate
        ))
    ));
    assert!(matches!(
        service.prepare_dataset_revocation(&request, now),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::Indeterminate
        ))
    ));
    assert!(matches!(
        service.publish_dataset_revocation(request, head, now),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::Indeterminate
        ))
    ));
    assert_eq!(files(directory.path()), fenced);
    assert_eq!(service.recovery_required(), Some(&context.operation_id));
    assert!(service.observation_guard.is_some());
}
