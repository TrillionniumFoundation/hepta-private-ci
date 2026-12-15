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

pub(super) struct TestDir(pub(super) PathBuf);

impl TestDir {
    pub(super) fn new() -> Self {
        // Reuse the current platform-private directory fixture. The original
        // split-protocol tests retain their PathBuf-shaped owner and cleanup.
        Self(artifact_test_dir().keep())
    }
}

impl Drop for TestDir {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}

#[cfg(unix)]
#[path = "owner_pending_retirement_tests.rs"]
mod retirement_tests;

#[cfg(unix)]
#[path = "owner_current_closure_tests.rs"]
mod current_closure_tests;

pub(super) fn id(value: &str) -> StableId {
    StableId::new(value.to_owned()).fixture("stable id")
}
pub(super) fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}
pub(super) fn key() -> SigningKey {
    SigningKey::from_bytes(&[9u8; 32])
}
pub(super) fn scope() -> DatasetWithdrawalScopeV1 {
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
pub(super) fn trust(key: &SigningKey, scope_digest: Digest32) -> ArtifactOwnerTrustV1 {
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
pub(super) fn lease(key: &SigningKey, scope_digest: Digest32) -> SignedArtifactWriterLeaseV1 {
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
pub(super) fn manifest() -> LearningArtifactManifestV2 {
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
fn configuration(directory: &TempDir) -> LearningArtifactOwnerServiceConfigV1 {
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
pub(super) fn publish_request(
    service: &LearningArtifactOwnerService,
) -> LearningArtifactPublishRequestV1 {
    let predecessor = service.registry().snapshot().head_digest;
    let admission = admit_manifest_at_withdrawal_head_v3(
        service.withdrawal_registry(),
        service.withdrawal_registry().head_digest(),
        manifest(),
        /*now*/ 20,
    )
    .fixture("admission");
    let preview = ArtifactPublicationTransactionV1::begin(
        id("operation"),
        admission.clone(),
        service.withdrawal_registry(),
        service.registry(),
        predecessor,
        /*now*/ 20,
    )
    .fixture("preview");
    let mut staged = service.registry().clone();
    service
        .host
        .stage_compatibility_registration(&preview, &mut staged, /*now*/ 20)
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
        .current_registry_view(/*now*/ 20)
        .fixture("authenticated current view");
    assert_eq!(
        current_view.receipt().head_digest,
        receipt.registry_head_digest
    );
    assert!(!current_view.witness_digest().is_zero());
    assert!(!current_view.trust_digest().is_zero());
    assert_eq!(service.status(/*now*/ 20).terminal_replays, 1);
    config.required_current_head = Some(request.signed_current_head);
    config.now = 21;
    drop(service);
    let reopened = LearningArtifactOwnerService::open(config).fixture("reopen service");
    assert_eq!(
        reopened.registry().snapshot().head_digest,
        receipt.registry_head_digest
    );
    assert!(reopened.recovery_required().is_none());
    assert_eq!(
        reopened
            .current_registry_view(/*now*/ 21)
            .fixture("reopened current view")
            .receipt()
            .head_digest,
        receipt.registry_head_digest
    );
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
    assert!(service.status(/*now*/ 20).ready);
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
    assert!(service.status(/*now*/ 20).draining);
    assert!(!service.status(/*now*/ 20).ready);
    drop(service);

    let mut reopened = LearningArtifactOwnerService::open(config).fixture("recover durable stop");
    assert!(reopened.status(/*now*/ 20).draining);
    assert!(!reopened.status(/*now*/ 20).ready);
    let request = publish_request(&reopened);
    assert!(matches!(
        reopened.publish(request),
        Err(LearningArtifactOwnerServiceError::ShuttingDown)
    ));
}

#[cfg(unix)]
#[test]
fn owner_service_invalid_durable_drain_does_not_acknowledge_or_reopen() {
    use std::io::Write;
    use std::os::unix::fs::OpenOptionsExt;

    let directory = artifact_test_dir();
    let config = configuration(&directory);
    let mut service = LearningArtifactOwnerService::open(config.clone()).fixture("service");
    let marker = directory.path().join("writer/DRAIN.v1");
    fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(&marker)
        .and_then(|mut file| file.write_all(b"incomplete drain record"))
        .fixture("write incomplete private marker");

    assert!(matches!(
        service.begin_drain_durable(),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::IdentityConflict
        ))
    ));
    assert!(service.status(/*now*/ 20).draining);
    assert!(!service.status(/*now*/ 20).ready);
    drop(service);

    assert!(matches!(
        LearningArtifactOwnerService::open(config),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::IdentityConflict
        ))
    ));
}

#[test]
fn owner_service_shutdown_closes_admission_without_losing_fence() {
    let directory = artifact_test_dir();
    let config = configuration(&directory);
    let mut service = LearningArtifactOwnerService::open(config.clone()).fixture("service");
    let request = publish_request(&service);
    service.begin_shutdown();
    assert!(!service.status(/*now*/ 20).ready);
    assert!(service.status(/*now*/ 20).draining);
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
    assert!(reopened.status(/*now*/ 21).ready);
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
            /*now*/ 20,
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
    assert!(!service.status(/*now*/ 20).ready);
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
            /*now*/ 20,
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
    assert!(reopened.status(/*now*/ 21).ready);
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
    assert!(service.status(/*now*/ 20).ready);
    assert!(!service.status(/*now*/ 19).ready);
    assert!(!service.status(/*now*/ 1_001).ready);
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

fn next_withdrawal(config: &LearningArtifactOwnerServiceConfigV1) -> DatasetWithdrawalRegistry {
    let mut next = config.withdrawal_registry.clone();
    next.append(crate::DatasetWithdrawalNoticeV1 {
        notice_id: id("new-withdrawal"),
        dataset_digest: digest("withdrawn-dataset"),
        source_tombstone_digest: digest("source-tombstone"),
        authority_id: id("authority"),
        credential_chain_digest: digest("credential-chain"),
        signing_key_digest: digest("notice-signing-key"),
        authority_epoch: 1,
        issued_at: 20,
    })
    .fixture("append withdrawal notice");
    next
}

#[test]
fn owner_open_does_not_admit_a_withdrawal_prefix_rollback() {
    let root = artifact_test_dir();
    let mut config = configuration(&root);
    let base = config.clone();
    let next = next_withdrawal(&config);
    let mut owner = LearningArtifactOwnerService::open(config.clone()).fixture("open");
    owner
        .install_withdrawal_frontier(next.clone())
        .fixture("advance");
    drop(owner);
    assert!(LearningArtifactOwnerService::open(base).is_err());
    config.withdrawal_registry = next.clone();
    let reopened = LearningArtifactOwnerService::open(config).fixture("reopen with matching head");
    assert_eq!(
        reopened.withdrawal_registry().head_digest(),
        next.head_digest()
    );
}

#[test]
fn uncertain_withdrawal_persistence_fences_use_until_exact_reconciliation() {
    let root = artifact_test_dir();
    let config = configuration(&root);
    let next = next_withdrawal(&config);
    let mut owner = LearningArtifactOwnerService::open(config).fixture("open");
    let request = publish_request(&owner);
    owner
        .publish(request.clone())
        .fixture("initial publication");
    let view = owner
        .current_registry_view(/*now*/ 20)
        .fixture("initial owner view");

    let floor = root.path().join("writer/withdrawal-floor-v1");
    let original = fs::read(&floor).fixture("original floor");
    fs::write(&floor, b"incomplete floor").fixture("simulate torn storage");
    assert!(owner.install_withdrawal_frontier(next.clone()).is_err());
    assert_eq!(
        owner.withdrawal_registry().head_digest(),
        next.head_digest()
    );
    assert!(!owner.status(/*now*/ 20).ready);
    assert!(matches!(
        owner.current_registry_view(/*now*/ 20),
        Err(LearningArtifactOwnerServiceError::WithdrawalDurabilityUnknown)
    ));
    assert!(matches!(
        owner.revalidate_current_registry_view(&view, /*now*/ 20),
        Err(LearningArtifactOwnerServiceError::WithdrawalDurabilityUnknown)
    ));
    assert!(matches!(
        owner.publish(request),
        Err(LearningArtifactOwnerServiceError::WithdrawalDurabilityUnknown)
    ));

    fs::write(&floor, original).fixture("restore exact previous durable bytes");
    owner
        .install_withdrawal_frontier(next)
        .fixture("exact retry");
    assert!(owner.status(/*now*/ 20).ready);
    owner
        .revalidate_current_registry_view(&view, /*now*/ 20)
        .fixture("revalidate after the durable retry");
}

#[test]
fn revocation_requires_durable_withdrawal_frontier_until_exact_reconciliation() {
    use pretty_assertions::assert_eq;

    let root = artifact_test_dir();
    let config = configuration(&root);
    let mut next = config.withdrawal_registry.clone();
    let notice = next
        .append(crate::DatasetWithdrawalNoticeV1 {
            notice_id: id("revocation-withdrawal"),
            dataset_digest: digest("dataset"),
            source_tombstone_digest: digest("source-tombstone"),
            authority_id: id("authority"),
            credential_chain_digest: digest("credential-chain"),
            signing_key_digest: digest("notice-signing-key"),
            authority_epoch: 1,
            issued_at: 20,
        })
        .fixture("append authenticated host fixture notice");
    let mut owner = LearningArtifactOwnerService::open(config).fixture("open");
    let publication = publish_request(&owner);
    let before = publication.signed_current_head.clone();
    owner.publish(publication).fixture("initial publication");
    let before_registry = owner.registry().snapshot();
    let request = crate::DatasetRevocationRequest {
        operation_id: id("revoke-after-durable-frontier"),
        dataset_digest: digest("dataset"),
        source_revocation_digest: notice.event_digest,
        evaluator_id: id("owner-authority"),
    };
    let prepared = owner
        .prepare_dataset_revocation(&request, /*now*/ 20)
        .fixture("prepare exact committed dataset relation");
    let mut after = before.clone();
    after.witness.generation = before.witness.generation.next().fixture("next generation");
    after.witness.predecessor_head_digest = before.witness.head_digest;
    after.witness.head_digest = prepared.summary().after_head;
    after.signature = key().sign(&after.signing_bytes()).to_bytes();

    let floor = root.path().join("writer/withdrawal-floor-v1");
    let original = fs::read(&floor).fixture("original durable floor");
    fs::write(&floor, b"incomplete floor").fixture("simulate torn floor storage");
    assert!(owner.install_withdrawal_frontier(next.clone()).is_err());
    assert!(matches!(
        owner.prepare_dataset_revocation(&request, /*now*/ 20),
        Err(LearningArtifactOwnerServiceError::WithdrawalDurabilityUnknown)
    ));
    assert!(matches!(
        owner.publish_dataset_revocation(request.clone(), after.clone(), /*now*/ 20),
        Err(LearningArtifactOwnerServiceError::WithdrawalDurabilityUnknown)
    ));
    assert_eq!(owner.registry().snapshot(), before_registry);
    assert!(!root.path().join("dataset-revocations-v1").exists());

    fs::write(&floor, original).fixture("restore exact previous durable bytes");
    owner
        .install_withdrawal_frontier(next)
        .fixture("reconcile exact source frontier");
    let recovered_preparation = owner
        .prepare_dataset_revocation(&request, /*now*/ 20)
        .fixture("preview after durable reconciliation");
    assert_eq!(recovered_preparation.summary(), prepared.summary());
    let receipt = owner
        .publish_dataset_revocation(request, after.clone(), /*now*/ 20)
        .fixture("publish after durable reconciliation");
    let view = owner
        .current_registry_view(/*now*/ 20)
        .fixture("current revoked registry");
    assert_eq!(view.signed_head(), &after);
    assert_eq!(view.receipt(), receipt.registry_receipt);
    assert_eq!(
        view.registry().state(&id("candidate")),
        Some(crate::ArtifactState::Revoked)
    );
}

#[path = "owner_service_clock_positive_tests.rs"]
mod clock_positive_tests;

#[path = "typed_candidate_owner_positive_tests.rs"]
mod typed_candidate_owner_positive_tests;

#[path = "typed_candidate_owner_current_tests.rs"]
mod typed_candidate_owner_current_tests;

#[cfg(unix)]
#[path = "owner_terminal_revocation_tests.rs"]
mod terminal_revocation_tests;

#[cfg(target_os = "linux")]
#[path = "owner_read_view_tests.rs"]
mod original_read_view;
