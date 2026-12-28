use super::*;

use std::fs;

use codex_hepta_types::Generation;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use tempfile::TempDir;

use crate::ArtifactKind;
use crate::DatasetWithdrawalScopeV1;
use crate::LearningArtifactManifestV2;
use crate::ProvenanceModeV1;
use crate::RegistryHeadWitnessV1;
use crate::TrustedArtifactSignerV1;
use crate::admit_manifest_at_withdrawal_head_v3;
use crate::test_support::FixtureValue;
use crate::test_support::artifact_test_dir;

#[path = "cell_parameter_closure_tests.rs"]
mod parameter_closure;

fn id(value: &str) -> StableId {
    StableId::new(value.to_owned()).fixture("stable id")
}
fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}
fn key() -> SigningKey {
    SigningKey::from_bytes(&[9u8; 32])
}
fn scope() -> DatasetWithdrawalScopeV1 {
    DatasetWithdrawalScopeV1 {
        authority_domain_id: id("dataset-authority"),
        registry_id: id("withdrawals"),
        scope_id: id("scope"),
    }
}
fn signer(key: &SigningKey) -> TrustedArtifactSignerV1 {
    TrustedArtifactSignerV1 {
        signer_id: id("owner-authority"),
        verifying_key: key.verifying_key().to_bytes(),
        minimum_authority_epoch: 1,
        maximum_authority_epoch: 10,
        valid_from: 1,
        expires_at: 10_000,
        revoked_at: None,
    }
}
fn trust(key: &SigningKey, scope_digest: Digest32) -> ArtifactOwnerTrustV1 {
    ArtifactOwnerTrustV1 {
        registry_id: id("learning-artifacts"),
        withdrawal_scope_digest: scope_digest,
        minimum_registry_generation: Generation::new(/*value*/ 1).fixture("generation"),
        genesis_predecessor_head_digest: Digest32::ZERO,
        minimum_authority_epoch: 1,
        writer_signers: vec![signer(key)],
        head_signers: vec![signer(key)],
    }
}
fn lease(key: &SigningKey, scope_digest: Digest32) -> SignedArtifactWriterLeaseV1 {
    let mut lease = SignedArtifactWriterLeaseV1 {
        lease_id: id("writer-lease"),
        producer_id: id("trainer"),
        registry_id: id("learning-artifacts"),
        withdrawal_scope_digest: scope_digest,
        signer_id: id("owner-authority"),
        signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
        authority_epoch: 1,
        lease_generation: 1,
        issued_at: 10,
        expires_at: 1_000,
        signature: [0; 64],
    };
    lease.signature = key.sign(&lease.signing_bytes()).to_bytes();
    lease
}
fn manifest() -> LearningArtifactManifestV2 {
    LearningArtifactManifestV2 {
        artifact_id: id("candidate"),
        kind: ArtifactKind::Model,
        generation: Generation::new(/*value*/ 1).fixture("generation"),
        provenance_mode: ProvenanceModeV1::DatasetDerived,
        source_dataset_digests: vec![digest("dataset")],
        lineage_digests: vec![digest("lineage")],
        predecessor_ids: Vec::new(),
        rollback_predecessor: None,
        bytes_digest: digest("payload"),
        encoded_size_bytes: 7,
        training_code_digest: digest("code"),
        runtime_tuple_digest: digest("runtime"),
        device_profile_digest: digest("device"),
        objective_class_digest: digest("objective"),
        compatibility_digest: digest("compatibility"),
        schema_profile_digest: digest("schema"),
        normalization_digest: digest("normalization"),
        producer_id: id("trainer"),
        created_at: 10,
        expires_at: 1_000,
    }
}
pub(super) fn configuration(directory: &TempDir) -> LearningArtifactOwnerServiceConfigV1 {
    let withdrawals = DatasetWithdrawalRegistry::new_scoped(scope());
    let scope_digest = withdrawals.scope_digest().fixture("scope digest");
    LearningArtifactOwnerServiceConfigV1 {
        root: directory.path().to_owned(),
        trust: trust(&key(), scope_digest),
        writer_lease: lease(&key(), scope_digest),
        required_current_head: None,
        withdrawal_registry: withdrawals,
        storage_binding: digest("binding"),
        now: 20,
    }
}
fn publish_request(service: &LearningArtifactOwnerService) -> LearningArtifactPublishRequestV1 {
    let predecessor = service.registry().snapshot().head_digest;
    let admission = admit_manifest_at_withdrawal_head_v3(
        service.withdrawal_registry(),
        service.withdrawal_registry().head_digest(),
        manifest(),
        20,
    )
    .fixture("admission");
    let preview = ArtifactPublicationTransactionV1::begin(
        id("operation"),
        admission.clone(),
        service.withdrawal_registry(),
        service.registry(),
        predecessor,
        20,
    )
    .fixture("preview");
    let mut staged = service.registry().clone();
    service
        .host
        .stage_compatibility_registration(&preview, &mut staged, 20)
        .fixture("preview registration");
    let mut signed = SignedCurrentArtifactHeadV1 {
        withdrawal_scope_digest: service
            .withdrawal_registry()
            .scope_digest()
            .fixture("scope digest"),
        binding: digest("binding"),
        witness: RegistryHeadWitnessV1 {
            registry_id: id("learning-artifacts"),
            generation: Generation::new(/*value*/ 1).fixture("generation"),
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
        operation_id: id("operation"),
        admission,
        payload: b"payload".to_vec(),
        signed_current_head: signed,
        expected_registry_predecessor_head: predecessor,
        now: 20,
    }
}
fn assert_no_publication_files(directory: &TempDir) {
    for name in [
        "transactions",
        "payloads",
        "registries",
        "witnesses",
        "heads",
    ] {
        assert_eq!(
            fs::read_dir(directory.path().join(name))
                .fixture("read owner directory")
                .count(),
            0,
            "{name}"
        );
    }
}

#[test]
fn named_owner_service_publishes_retries_and_reopens_from_current_head() {
    let directory = artifact_test_dir();
    let mut config = configuration(&directory);
    let mut service = LearningArtifactOwnerService::open(config.clone()).fixture("open service");
    let request = publish_request(&service);
    let receipt = service.publish(request.clone()).fixture("publish");
    assert_eq!(
        service.publish(request.clone()).fixture("terminal retry"),
        receipt
    );
    let current_view = service
        .current_registry_view(20)
        .fixture("authenticated current view");
    assert_eq!(
        current_view.receipt().head_digest,
        receipt.registry_head_digest
    );
    assert!(!current_view.witness_digest().is_zero());
    assert!(!current_view.trust_digest().is_zero());
    assert_eq!(service.status(20).terminal_replays, 1);
    config.required_current_head = Some(request.signed_current_head.clone());
    config.now = 21;
    drop(service);
    let mut reopened = LearningArtifactOwnerService::open(config).fixture("reopen service");
    assert_eq!(
        reopened.registry().snapshot().head_digest,
        receipt.registry_head_digest
    );
    assert!(reopened.recovery_required().is_none());
    assert_eq!(
        reopened
            .current_registry_view(21)
            .fixture("reopened current view")
            .receipt()
            .head_digest,
        receipt.registry_head_digest
    );
    // The reopened service starts at 21; retain its monotonic-time contract
    // while exercising the historical payload and durable-file checks.
    let mut request = request;
    request.now = 21;
    let mut changed_retry = request.clone();
    changed_retry.payload = b"different-payload".to_vec();
    assert!(matches!(
        reopened.publish(changed_retry),
        Err(LearningArtifactOwnerServiceError::RequestMismatch)
    ));

    // A durable ACK alone is not sufficient evidence for a successful
    // idempotent retry. Reject it when the committed payload has been
    // removed after the first successful publication.
    let payload = directory.path().join("payloads").join(format!(
        "{}-{}.bin",
        id("candidate"),
        digest("payload")
    ));
    fs::remove_file(payload).fixture("remove committed payload");
    assert!(
        reopened.publish(request).is_err(),
        "terminal retry must revalidate the committed bytes"
    );
    assert!(reopened.recovery_required().is_none());
}

#[test]
fn owner_service_bad_signature_has_no_durable_side_effect() {
    let directory = artifact_test_dir();
    let mut service =
        LearningArtifactOwnerService::open(configuration(&directory)).fixture("service");
    let valid = publish_request(&service);
    let mut invalid = valid.clone();
    invalid.signed_current_head.signature[0] ^= 1;
    assert!(matches!(
        service.publish(invalid),
        Err(LearningArtifactOwnerServiceError::RequestMismatch)
    ));
    assert_no_publication_files(&directory);
    assert!(service.status(20).ready);
    service
        .publish(valid)
        .fixture("valid request after rejection");
}

#[test]
fn owner_service_payload_drift_has_no_durable_side_effect() {
    let directory = artifact_test_dir();
    let mut service =
        LearningArtifactOwnerService::open(configuration(&directory)).fixture("service");
    let mut request = publish_request(&service);
    request.payload[0] ^= 1;
    assert!(matches!(
        service.publish(request),
        Err(LearningArtifactOwnerServiceError::RequestMismatch)
    ));
    assert_no_publication_files(&directory);
}

#[test]
fn owner_service_proposed_head_mismatch_is_rejected_before_prepare() {
    let directory = artifact_test_dir();
    let mut service =
        LearningArtifactOwnerService::open(configuration(&directory)).fixture("service");
    let mut request = publish_request(&service);
    request.signed_current_head.witness.head_digest = digest("wrong-head");
    request.signed_current_head.signature = key()
        .sign(&request.signed_current_head.signing_bytes())
        .to_bytes();
    assert!(matches!(
        service.publish(request),
        Err(LearningArtifactOwnerServiceError::RequestMismatch)
    ));
    assert_no_publication_files(&directory);
}

#[test]
fn owner_service_terminal_retry_rejects_payload_and_head_drift() {
    let directory = artifact_test_dir();
    let mut service =
        LearningArtifactOwnerService::open(configuration(&directory)).fixture("service");
    let request = publish_request(&service);
    let receipt = service.publish(request.clone()).fixture("publish");
    let mut drift = request.clone();
    drift.payload[0] ^= 1;
    assert!(service.acknowledged_publication_receipt(&drift).is_err());
    assert!(service.publish(drift).is_err());
    let mut drift = request.clone();
    drift.signed_current_head.witness.expires_at -= 1;
    drift.signed_current_head.signature = key()
        .sign(&drift.signed_current_head.signing_bytes())
        .to_bytes();
    assert!(service.acknowledged_publication_receipt(&drift).is_err());
    assert!(service.publish(drift).is_err());
    let mut drift = request.clone();
    drift
        .admission
        .validated_manifest
        .manifest
        .training_code_digest = digest("substituted-training-code");
    assert!(service.acknowledged_publication_receipt(&drift).is_err());
    assert!(service.publish(drift).is_err());
    assert_eq!(
        service.publish(request).fixture("unchanged terminal retry"),
        receipt
    );
}

#[cfg(unix)]
#[test]
fn owner_service_durable_drain_survives_reopen_and_exact_retry() {
    let directory = artifact_test_dir();
    let config = configuration(&directory);
    let mut service = LearningArtifactOwnerService::open(config.clone()).fixture("service");
    service.begin_drain_durable().fixture("persist stop");
    service.begin_drain_durable().fixture("exact stop retry");
    assert!(service.durable_drain_requested());
    assert!(service.status(20).draining);
    assert!(!service.status(20).ready);
    drop(service);

    let mut reopened = LearningArtifactOwnerService::open(config).fixture("recover durable stop");
    assert!(reopened.durable_drain_requested());
    assert!(reopened.status(20).draining);
    assert!(!reopened.status(20).ready);
    let request = publish_request(&reopened);
    assert!(matches!(
        reopened.publish(request),
        Err(LearningArtifactOwnerServiceError::ShuttingDown)
    ));
}

#[cfg(unix)]
#[test]
fn owner_service_invalid_durable_drain_does_not_acknowledge_or_reopen() {
    let directory = artifact_test_dir();
    let config = configuration(&directory);
    let mut service = LearningArtifactOwnerService::open(config.clone()).fixture("service");
    let marker = directory.path().join("writer/DRAIN.v1");
    fs::write(&marker, b"incomplete drain record").fixture("write incomplete marker");

    assert!(matches!(
        service.begin_drain_durable(),
        Err(LearningArtifactOwnerServiceError::ControlIo(error))
            if error.kind() == std::io::ErrorKind::InvalidData
    ));
    assert!(!service.durable_drain_requested());
    assert!(!service.is_drained());
    assert!(service.status(20).draining);
    assert!(!service.status(20).ready);
    drop(service);

    assert!(matches!(
        LearningArtifactOwnerService::open(config),
        Err(LearningArtifactOwnerServiceError::ControlIo(error))
            if error.kind() == std::io::ErrorKind::InvalidData
    ));
}

#[test]
fn owner_service_shutdown_closes_admission_without_losing_fence() {
    let directory = artifact_test_dir();
    let config = configuration(&directory);
    let mut service = LearningArtifactOwnerService::open(config.clone()).fixture("service");
    let request = publish_request(&service);
    service.begin_shutdown();
    assert!(!service.status(20).ready);
    assert!(service.status(20).draining);
    assert!(matches!(
        service.publish(request),
        Err(LearningArtifactOwnerServiceError::ShuttingDown)
    ));
    assert!(matches!(
        LearningArtifactOwnerService::open(config.clone()),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::WriterFenceBusy
        ))
    ));
    drop(service);
    let reopened = LearningArtifactOwnerService::open(config).fixture("reopen after drain");
    assert!(reopened.status(21).ready);
}

#[test]
fn owner_service_refuses_new_id_after_corrupt_checkpoint() {
    let directory = artifact_test_dir();
    let mut service =
        LearningArtifactOwnerService::open(configuration(&directory)).fixture("service");
    let request = publish_request(&service);
    service
        .host
        .begin_publication(
            request.operation_id.clone(),
            request.admission.clone(),
            service.withdrawal_registry(),
            service.registry(),
            request.expected_registry_predecessor_head,
            20,
        )
        .fixture("prepare");
    let path = fs::read_dir(directory.path().join("transactions"))
        .fixture("read checkpoints")
        .next()
        .fixture("one checkpoint")
        .fixture("checkpoint entry")
        .path();
    fs::write(path, b"invalid checkpoint\n").fixture("inject corrupt checkpoint");
    assert!(service.publish(request.clone()).is_err());
    assert!(!service.status(20).ready);
    let mut other = request;
    other.operation_id = id("different-operation");
    assert!(matches!(
        service.publish(other),
        Err(LearningArtifactOwnerServiceError::RecoveryRequired(_))
    ));
}

#[test]
fn owner_service_time_cannot_regress() {
    let directory = artifact_test_dir();
    let mut service =
        LearningArtifactOwnerService::open(configuration(&directory)).fixture("service");
    let mut request = publish_request(&service);
    request.now = 19;
    assert!(matches!(
        service.publish(request),
        Err(LearningArtifactOwnerServiceError::NonMonotonicTime)
    ));
    assert_no_publication_files(&directory);
}

#[test]
fn owner_service_rotation_resumes_without_recreating_prepared() {
    let directory = artifact_test_dir();
    let mut config = configuration(&directory);
    let service = LearningArtifactOwnerService::open(config.clone()).fixture("service");
    let mut request = publish_request(&service);
    service
        .host
        .begin_publication(
            request.operation_id.clone(),
            request.admission.clone(),
            service.withdrawal_registry(),
            service.registry(),
            request.expected_registry_predecessor_head,
            20,
        )
        .fixture("prepare under original lease");
    drop(service);
    config.writer_lease.lease_id = id("renewed-writer-lease");
    config.writer_lease.lease_generation = 2;
    config.writer_lease.signature = key().sign(&config.writer_lease.signing_bytes()).to_bytes();
    config.now = 21;
    request.now = 21;
    let mut reopened =
        LearningArtifactOwnerService::open(config).fixture("reopen with renewed lease");
    assert_eq!(reopened.recovery_required(), Some(&request.operation_id));
    assert_eq!(
        reopened
            .acknowledged_publication_receipt(&request)
            .fixture("no ACK yet"),
        None
    );
    assert_eq!(reopened.recovery_required(), Some(&request.operation_id));
    let receipt = reopened
        .publish(request.clone())
        .fixture("resume exact operation");
    assert_eq!(
        reopened.publish(request).fixture("replay after rotation"),
        receipt
    );
    assert!(reopened.status(21).ready);
}

#[test]
fn owner_service_reopens_registry_before_resuming_publication() {
    let directory = artifact_test_dir();
    let config = configuration(&directory);
    let service = LearningArtifactOwnerService::open(config.clone()).fixture("service");
    let request = publish_request(&service);
    let withdrawals = service.withdrawal_registry();
    let mut transaction = service
        .host
        .begin_publication(
            request.operation_id.clone(),
            request.admission.clone(),
            withdrawals,
            service.registry(),
            request.expected_registry_predecessor_head,
            request.now,
        )
        .fixture("prepare");
    let mut staged = service.registry().clone();
    service
        .host
        .stage_compatibility_registration(&transaction, &mut staged, request.now)
        .fixture("stage registry");
    service
        .host
        .ensure_payload_durable(&mut transaction, &staged, &request.payload, request.now)
        .fixture("persist payload");
    let receipt = service
        .host
        .ensure_registry_durable(
            &mut transaction,
            &staged,
            withdrawals,
            config.storage_binding,
            request.now,
        )
        .fixture("persist registry");
    drop(service);

    let path = directory.path().join("registries").join(format!(
        "{}-{}.snapshot",
        receipt.head_digest, receipt.file_digest
    ));
    let original = fs::read(&path).fixture("read durable registry");
    let mut changed = original.clone();
    changed[0] ^= 1;
    fs::write(&path, changed).fixture("corrupt registry after checkpoint");

    let mut reopened = LearningArtifactOwnerService::open(config).fixture("reopen");
    let result = reopened.publish(request.clone());
    assert!(
        matches!(
            result,
            Err(LearningArtifactOwnerServiceError::Host(
                ArtifactOwnerHostError::Storage(crate::ArtifactStorageError::Corrupt)
            ))
        ),
        "{result:?}"
    );
    assert_eq!(reopened.recovery_required(), Some(&request.operation_id));
    assert_eq!(
        reopened
            .host
            .recover_publication(&request.operation_id)
            .fixture("read checkpoint")
            .fixture("checkpoint remains")
            .checkpoint
            .phase,
        ArtifactPublicationPhaseV1::RegistryDurable
    );
    assert!(
        reopened
            .host
            .discover_current_head(request.now)
            .fixture("read current head")
            .is_none()
    );
    fs::write(path, original).fixture("restore the exact registry");
    reopened.publish(request).fixture("retry after restoration");
}

#[test]
fn owner_service_readiness_requires_a_live_writer_lease() {
    let directory = artifact_test_dir();
    let service = LearningArtifactOwnerService::open(configuration(&directory)).fixture("service");
    assert!(service.status(20).ready);
    assert!(!service.status(19).ready);
    assert!(!service.status(1_001).ready);
}

#[test]
fn owner_service_fences_current_view_until_interrupted_publication_is_reconciled() {
    let directory = artifact_test_dir();
    let mut config = configuration(&directory);
    let service = LearningArtifactOwnerService::open(config.clone()).fixture("service");
    let request = publish_request(&service);
    let withdrawals = service.withdrawal_registry();
    let mut transaction = service
        .host
        .begin_publication(
            request.operation_id.clone(),
            request.admission.clone(),
            withdrawals,
            service.registry(),
            request.expected_registry_predecessor_head,
            request.now,
        )
        .fixture("prepare");
    let mut staged = service.registry().clone();
    service
        .host
        .stage_compatibility_registration(&transaction, &mut staged, request.now)
        .fixture("stage registry");
    service
        .host
        .ensure_payload_durable(&mut transaction, &staged, &request.payload, request.now)
        .fixture("persist payload");
    service
        .host
        .ensure_registry_durable(
            &mut transaction,
            &staged,
            withdrawals,
            config.storage_binding,
            request.now,
        )
        .fixture("persist registry");
    let durable_witness = service
        .host
        .ensure_witness_durable(
            &mut transaction,
            &request.signed_current_head,
            withdrawals,
            request.now,
        )
        .fixture("persist signed head");
    drop(service);

    config.required_current_head = Some(request.signed_current_head.clone());
    let mut reopened = LearningArtifactOwnerService::open(config).fixture("reopen");
    assert_eq!(reopened.recovery_required(), Some(&request.operation_id));
    assert_eq!(
        reopened
            .acknowledged_publication_receipt(&request)
            .fixture("no ACK yet"),
        None
    );
    assert_eq!(reopened.recovery_required(), Some(&request.operation_id));
    assert!(matches!(
        reopened.current_registry_view(request.now),
        Err(LearningArtifactOwnerServiceError::RecoveryRequired(operation_id))
            if operation_id == request.operation_id
    ));
    let path = directory.path().join("witnesses").join(format!(
        "{}-{}.witness",
        request.signed_current_head.witness.generation.get(),
        durable_witness.witness_digest
    ));
    let original = fs::read(&path).fixture("read durable witness");
    let mut corrupted = original.clone();
    corrupted[0] ^= 1;
    fs::write(&path, corrupted).fixture("corrupt witness but not signed current record");
    let result = reopened.publish(request.clone());
    assert!(
        matches!(
            result,
            Err(LearningArtifactOwnerServiceError::Host(
                ArtifactOwnerHostError::Storage(crate::ArtifactStorageError::Corrupt)
            ))
        ),
        "{result:?}"
    );
    assert_eq!(reopened.recovery_required(), Some(&request.operation_id));
    assert_eq!(
        reopened
            .host
            .recover_publication(&request.operation_id)
            .fixture("read checkpoint")
            .fixture("pending checkpoint")
            .checkpoint
            .phase,
        ArtifactPublicationPhaseV1::WitnessDurable
    );
    fs::write(path, original).fixture("restore exact witness");
    let receipt = reopened
        .publish(request.clone())
        .fixture("reconcile exact request");
    assert_eq!(
        reopened
            .current_registry_view(request.now)
            .fixture("view after reconciliation")
            .receipt()
            .head_digest,
        receipt.registry_head_digest
    );
    assert_eq!(reopened.publish(request).fixture("terminal retry"), receipt);
}

#[test]
fn owner_service_readonly_ack_survives_expiry_and_shutdown_without_mutation() {
    let directory = artifact_test_dir();
    let mut service =
        LearningArtifactOwnerService::open(configuration(&directory)).fixture("service");
    let mut request = publish_request(&service);
    assert_eq!(
        service
            .acknowledged_publication_receipt(&request)
            .fixture("unseen operation"),
        None
    );
    assert_no_publication_files(&directory);
    let receipt = service.publish(request.clone()).fixture("publish");
    service.begin_shutdown();
    request.now = 2_000;
    let status = service.status(request.now);
    let snapshot = || {
        let mut files = std::collections::BTreeMap::new();
        for category in ["transactions", "payloads", "registries", "heads"] {
            for entry in fs::read_dir(directory.path().join(category)).fixture("list durable files")
            {
                let path = entry.fixture("durable entry").path();
                files.insert(path.clone(), fs::read(path).fixture("durable bytes"));
            }
        }
        files
    };
    let before = snapshot();
    assert_eq!(
        service
            .acknowledged_publication_receipt(&request)
            .fixture("historical ACK"),
        Some(receipt)
    );
    assert_eq!(service.status(request.now), status);
    assert_eq!(snapshot(), before);
}

#[path = "owner_service_current_view_tests.rs"]
mod current_view;

#[path = "owner_service_drain_tests.rs"]
mod drain;

#[cfg(target_os = "linux")]
#[path = "owner_read_view_tests.rs"]
mod original_read_view;

#[cfg(unix)]
#[path = "owner_service_crash_tests.rs"]
mod process;

#[path = "owner_observed_service_tests.rs"]
mod observed;

#[path = "owner_service_clock_positive_tests.rs"]
mod clock_positive_tests;

#[path = "owner_service_clock_tests.rs"]
mod clock_recovery_tests;

#[path = "typed_candidate_owner_positive_tests.rs"]
mod typed_candidate_owner_positive_tests;

#[path = "owner_service_complete_withdrawal_original_tests.rs"]
mod complete_withdrawal_original;
#[cfg(unix)]
#[path = "owner_current_closure_tests.rs"]
mod current_closure_tests;
#[cfg(unix)]
#[path = "owner_drain_staging_original_tests.rs"]
mod original_drain_staging;
#[path = "owner_service_original_frontier_tests.rs"]
mod original_frontier;
#[cfg(unix)]
#[path = "owner_pending_retirement_tests.rs"]
mod retirement_tests;
