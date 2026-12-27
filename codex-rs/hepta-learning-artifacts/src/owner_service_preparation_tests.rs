use super::super::original_test_support as fixture;
use super::*;
use crate::DatasetWithdrawalNoticeV1;
use crate::DatasetWithdrawalRegistry;
use crate::LearningArtifactOwnerServiceConfigV1;
use crate::LearningArtifactOwnerServiceError;
use crate::RegistryHeadWitnessV1;
use crate::admit_manifest_at_withdrawal_head_v3;
use crate::test_support::FixtureValue;
use codex_hepta_types::Generation;
use ed25519_dalek::Signer;
use pretty_assertions::assert_eq;
use std::cell::Cell;
use std::collections::BTreeMap;
use std::fs;
#[cfg(unix)]
use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::path::PathBuf;

fn configuration(directory: &fixture::TestDir) -> LearningArtifactOwnerServiceConfigV1 {
    let withdrawals = DatasetWithdrawalRegistry::new_scoped(fixture::scope());
    let scope = withdrawals.scope_digest().fixture("scope");
    LearningArtifactOwnerServiceConfigV1 {
        root: directory.root.clone(),
        trust: fixture::trust(&fixture::key(), scope),
        writer_lease: fixture::lease(&fixture::key(), scope),
        required_current_head: None,
        withdrawal_registry: withdrawals,
        storage_binding: fixture::digest("binding"),
        now: 20,
    }
}

fn context(service: &LearningArtifactOwnerService) -> OriginalArtifactPublicationContextV1 {
    OriginalArtifactPublicationContextV1 {
        operation_id: fixture::id("original-prepare"),
        admission: admit_manifest_at_withdrawal_head_v3(
            service.withdrawal_registry(),
            service.withdrawal_registry().head_digest(),
            fixture::manifest(),
            20,
        )
        .fixture("admission"),
        expected_registry_predecessor_head: Digest32::ZERO,
    }
}

fn signed(proof: &OriginalArtifactRegistryDurableV1) -> SignedCurrentArtifactHeadV1 {
    let key = fixture::key();
    let mut value = SignedCurrentArtifactHeadV1 {
        withdrawal_scope_digest: proof.checkpoint().withdrawal_scope_digest,
        binding: proof.registry_receipt().binding,
        witness: RegistryHeadWitnessV1 {
            registry_id: fixture::id("learning-artifacts"),
            generation: Generation::new(1).fixture("generation"),
            head_digest: proof.registry_receipt().head_digest,
            predecessor_head_digest: proof.checkpoint().expected_registry_predecessor_head,
            authority_epoch: 1,
            signer_id: fixture::id("owner-authority"),
            signing_key_digest: Digest32::of_bytes(&key.verifying_key().to_bytes()),
            issued_at: 20,
            expires_at: 1_000,
        },
        signature: [0; 64],
    };
    value.signature = key.sign(&value.signing_bytes()).to_bytes();
    value
}

// All immutable publication bytes; the separately held writer/owner.lock is
// intentionally never reopened while its original OS exclusive lock is held.
fn files(root: &Path) -> BTreeMap<PathBuf, Vec<u8>> {
    [
        "transactions",
        "payloads",
        "registries",
        "witnesses",
        "heads",
    ]
    .into_iter()
    .flat_map(|name| fs::read_dir(root.join(name)).fixture("read directory"))
    .map(|entry| {
        let path = entry.fixture("entry").path();
        (
            path.strip_prefix(root)
                .fixture("relative path")
                .to_path_buf(),
            fs::read(path).fixture("read bytes"),
        )
    })
    .collect()
}

#[test]
fn original_registry_preparation_stops_before_head_and_finishes_same_writer_once() {
    let directory = fixture::TestDir::new();
    let mut service = LearningArtifactOwnerService::open(configuration(&directory)).fixture("open");
    let context = context(&service);
    let prepared = service
        .prepare_original_registry_with_clock(context.clone(), b"payload", &|| Ok(20))
        .fixture("prepare");
    assert_eq!(
        prepared.registry_durable().checkpoint().phase,
        ArtifactPublicationPhaseV1::RegistryDurable
    );
    assert!(prepared.registry_durable().current_head().is_none());
    assert_eq!(service.registry().snapshot().head_digest, Digest32::ZERO);
    let before = files(&directory.root);
    assert!(
        !before
            .keys()
            .any(|path| path.starts_with("heads") || path.starts_with("witnesses"))
    );
    let observed = service
        .read_original_registry_durable_with_clock(&context, &|| Ok(21))
        .fixture("physical read");
    assert!(observed.same_original_read(prepared.registry_durable()));
    assert_eq!(files(&directory.root), before);
    let head = signed(&observed);
    let receipt = service
        .finish_original_registry_with_clock(prepared, head.clone(), &|| Ok(30))
        .fixture("finish");
    let after = files(&directory.root);
    let completed = service
        .read_original_registry_durable_with_clock(&context, &|| Ok(31))
        .fixture("completed read");
    assert_eq!(
        completed.checkpoint().phase,
        ArtifactPublicationPhaseV1::Acknowledged
    );
    assert_eq!(completed.checkpoint().state_digest, receipt.state_digest);
    assert_eq!(completed.current_head(), Some(&head));
    assert_eq!(
        completed.registry_snapshot(),
        &service.registry().snapshot()
    );
    assert!(matches!(
        service.prepare_original_registry_with_clock(context, b"payload", &|| Ok(31)),
        Err(OriginalArtifactPreparationErrorV1::ReadbackRequired)
    ));
    assert_eq!(files(&directory.root), after);
}

#[test]
fn owner_drain_waits_for_the_exact_inflight_continuation() {
    let directory = fixture::TestDir::new();
    let config = configuration(&directory);
    let mut service = LearningArtifactOwnerService::open(config.clone()).fixture("open");
    let context = context(&service);
    let prepared = service
        .prepare_original_registry_with_clock(context.clone(), b"payload", &|| Ok(20))
        .fixture("prepare");
    let original = files(&directory.root);
    service.begin_shutdown();
    assert!(!service.is_drained());
    assert!(matches!(
        service.prepare_original_registry_with_clock(context.clone(), b"payload", &|| Ok(21)),
        Err(OriginalArtifactPreparationErrorV1::ShuttingDown)
    ));
    assert_eq!(files(&directory.root), original);
    let head = signed(prepared.registry_durable());
    assert!(matches!(
        service.finish_original_registry_with_clock(prepared, head, &|| Ok(30)),
        Err(OriginalArtifactPreparationErrorV1::ShuttingDown)
    ));
    // The current stop closes every publication entrance. The exact original
    // operation stays pending and readable; it is not converted to an ACK.
    assert!(!service.is_drained());
    assert_eq!(files(&directory.root), original);
    assert!(service.recovery_required().is_some());
    let pending = service
        .read_original_registry_durable_with_clock(&context, &|| Ok(30))
        .fixture("same original read under stop");
    assert_eq!(
        pending.checkpoint().phase,
        ArtifactPublicationPhaseV1::RegistryDurable
    );
    assert!(!pending.authority().grants_any());
    assert!(!service.status(30).ready);
    assert!(matches!(
        LearningArtifactOwnerService::open(config),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::WriterFenceBusy
        ))
    ));
}

#[test]
fn original_registry_lost_return_and_cold_readback_cannot_recreate_continuation() {
    let directory = fixture::TestDir::new();
    let config = configuration(&directory);
    let mut service = LearningArtifactOwnerService::open(config.clone()).fixture("open");
    let context = context(&service);
    let prepared = service
        .prepare_original_registry_with_clock(context.clone(), b"payload", &|| Ok(20))
        .fixture("prepare");
    let head = signed(prepared.registry_durable());
    let before = files(&directory.root);
    // A complete snapshot from this protocol must not become a legacy resume
    // capability, even while all original bytes and authority are current.
    assert!(matches!(
        ArtifactPublicationTransactionV1::from_snapshot(prepared.transaction.snapshot()),
        Err(ArtifactPublicationError::SnapshotMismatch)
    ));
    assert!(matches!(
        service
            .host
            .resume_publication(prepared.transaction.snapshot(), 21),
        Err(crate::ArtifactOwnerHostError::Publication(
            ArtifactPublicationError::SnapshotMismatch
        ))
    ));
    assert!(matches!(
        service.prepare_original_registry_with_clock(context.clone(), b"payload", &|| Ok(21)),
        Err(OriginalArtifactPreparationErrorV1::ReadbackRequired)
    ));
    assert!(matches!(
        service.publish(crate::LearningArtifactPublishRequestV1 {
            operation_id: context.operation_id.clone(),
            admission: context.admission.clone(),
            payload: b"payload".to_vec(),
            signed_current_head: head.clone(),
            expected_registry_predecessor_head: context.expected_registry_predecessor_head,
            now: 21,
        }),
        Err(crate::LearningArtifactOwnerServiceError::RecoveryRequired(
            _
        ))
    ));
    assert_eq!(files(&directory.root), before);
    drop(service);
    // Explicit original deployment open, followed only by the pure read path.
    let mut recovered = LearningArtifactOwnerService::open(config).fixture("cold open");
    assert!(
        recovered
            .read_original_registry_durable_with_clock(&context, &|| Ok(21))
            .is_ok()
    );
    // Public legacy transaction methods can reconstruct the compatibility
    // projection, but it is not the original split-protocol checkpoint. The
    // low-level host must reject before creating a witness or CURRENT record.
    let mut legacy = ArtifactPublicationTransactionV1::begin(
        context.operation_id.clone(),
        context.admission.clone(),
        recovered.withdrawal_registry(),
        &ArtifactRegistry::new(),
        context.expected_registry_predecessor_head,
        21,
    )
    .fixture("legacy transaction");
    legacy
        .record_payload_durable(Digest32::of_bytes(b"payload"), 7)
        .fixture("legacy payload projection");
    legacy
        .record_registry_durable(
            &prepared.staged,
            prepared.observed.registry_receipt(),
            recovered.withdrawal_registry(),
            21,
        )
        .fixture("legacy registry projection");
    assert!(matches!(
        recovered.host.ensure_witness_durable(
            &mut legacy,
            &head,
            recovered.withdrawal_registry(),
            21,
        ),
        Err(crate::ArtifactOwnerHostError::CheckpointMismatch)
    ));
    assert_eq!(files(&directory.root), before);
    // A cold service no longer has the in-memory active flag. The original
    // immutable intent must still refuse the old write-and-resume entrance.
    // The current service's pure preview binds the event to its intent digest
    // and rejects the different legacy HEAD before any publication I/O.
    assert!(matches!(
        recovered.publish(crate::LearningArtifactPublishRequestV1 {
            operation_id: context.operation_id.clone(),
            admission: context.admission.clone(),
            payload: b"payload".to_vec(),
            signed_current_head: head.clone(),
            expected_registry_predecessor_head: context.expected_registry_predecessor_head,
            now: 21,
        }),
        Err(crate::LearningArtifactOwnerServiceError::RequestMismatch)
    ));
    assert_eq!(files(&directory.root), before);
    assert!(
        recovered
            .read_original_registry_durable_with_clock(&context, &|| Ok(21))
            .is_ok()
    );
    assert!(matches!(
        recovered.finish_original_registry_with_clock(prepared, head, &|| Ok(21)),
        Err(OriginalArtifactPreparationErrorV1::ReadbackRequired)
    ));
    assert!(matches!(
        recovered.prepare_original_registry_with_clock(context, b"payload", &|| Ok(21)),
        Err(OriginalArtifactPreparationErrorV1::ReadbackRequired)
    ));
    assert_eq!(files(&directory.root), before);
}

#[test]
fn original_registry_partial_prepare_is_pending_and_readback_never_completes_it() {
    let directory = fixture::TestDir::new();
    let mut service = LearningArtifactOwnerService::open(configuration(&directory)).fixture("open");
    let context = context(&service);
    let manifest = &context.admission.validated_manifest.manifest;
    let path = directory.root.join("payloads").join(format!(
        "{}-{}.bin",
        manifest.artifact_id, manifest.bytes_digest
    ));
    fs::write(&path, b"invalid").fixture("test corruption");
    assert!(
        service
            .prepare_original_registry_with_clock(context.clone(), b"payload", &|| Ok(20))
            .is_err()
    );
    let before = files(&directory.root);
    assert!(matches!(
        service.read_original_registry_durable_with_clock(&context, &|| Ok(20)),
        Err(OriginalArtifactPreparationErrorV1::Pending(
            ArtifactPublicationPhaseV1::Prepared
        ))
    ));
    assert_eq!(files(&directory.root), before);
    fs::write(path, b"payload").fixture("restore original test bytes");
    let restored = files(&directory.root);
    assert!(matches!(
        service.read_original_registry_durable_with_clock(&context, &|| Ok(20)),
        Err(OriginalArtifactPreparationErrorV1::Pending(
            ArtifactPublicationPhaseV1::Prepared
        ))
    ));
    assert!(matches!(
        service.prepare_original_registry_with_clock(context, b"payload", &|| Ok(20)),
        Err(OriginalArtifactPreparationErrorV1::ReadbackRequired)
    ));
    assert_eq!(files(&directory.root), restored);
}

#[test]
fn original_registry_physical_corruption_fences_even_after_original_bytes_return() {
    for changed in ["registries", "payloads", "transactions"] {
        let directory = fixture::TestDir::new();
        let mut service =
            LearningArtifactOwnerService::open(configuration(&directory)).fixture("open");
        let context = context(&service);
        let prepared = service
            .prepare_original_registry_with_clock(context.clone(), b"payload", &|| Ok(20))
            .fixture("prepare");
        let head = signed(prepared.registry_durable());
        let original = files(&directory.root);
        let (path, bytes) = original
            .iter()
            .find(|(path, _)| path.starts_with(changed))
            .fixture("file");
        let mut corrupt = bytes.clone();
        corrupt[0] ^= 1;
        fs::write(directory.root.join(path), corrupt).fixture("test corruption");
        assert!(
            service
                .read_original_registry_durable_with_clock(&context, &|| Ok(20))
                .is_err()
        );
        fs::write(directory.root.join(path), bytes).fixture("restore test bytes");
        assert!(matches!(
            service.read_original_registry_durable_with_clock(&context, &|| Ok(20)),
            Err(OriginalArtifactPreparationErrorV1::Fenced)
        ));
        assert!(
            service
                .finish_original_registry_with_clock(prepared, head, &|| Ok(20))
                .is_err()
        );
        assert_eq!(files(&directory.root), original);
    }
}

#[test]
fn original_registry_wrong_context_is_refused_before_consuming_the_writer() {
    let directory = fixture::TestDir::new();
    let mut service = LearningArtifactOwnerService::open(configuration(&directory)).fixture("open");
    let valid = context(&service);
    let before = files(&directory.root);
    let mut wrong = valid.clone();
    wrong.expected_registry_predecessor_head = fixture::digest("other-head");
    assert!(
        service
            .prepare_original_registry_with_clock(wrong, b"payload", &|| Ok(20))
            .is_err()
    );
    assert!(
        service
            .prepare_original_registry_with_clock(valid.clone(), b"different", &|| Ok(20))
            .is_err()
    );
    let mut other_manifest = fixture::manifest();
    other_manifest.producer_id = fixture::id("other-producer");
    let mut wrong_producer = valid.clone();
    wrong_producer.admission = admit_manifest_at_withdrawal_head_v3(
        service.withdrawal_registry(),
        service.withdrawal_registry().head_digest(),
        other_manifest,
        20,
    )
    .fixture("valid admission for another producer");
    assert!(matches!(
        service.prepare_original_registry_with_clock(wrong_producer, b"payload", &|| Ok(20)),
        Err(OriginalArtifactPreparationErrorV1::Context)
    ));
    assert_eq!(files(&directory.root), before);
    assert!(service.recovery_required().is_none());
    assert!(
        service
            .prepare_original_registry_with_clock(valid, b"payload", &|| Ok(20))
            .is_ok()
    );
}

#[test]
fn original_registry_finish_requires_original_signature_withdrawal_and_fresh_time() {
    for failure in ["signature", "withdrawal", "clock"] {
        let directory = fixture::TestDir::new();
        let mut service =
            LearningArtifactOwnerService::open(configuration(&directory)).fixture("open");
        let context = context(&service);
        let prepared = service
            .prepare_original_registry_with_clock(context.clone(), b"payload", &|| Ok(20))
            .fixture("prepare");
        let mut head = signed(prepared.registry_durable());
        let before = files(&directory.root);
        if failure == "signature" {
            head.signature[0] ^= 1;
        }
        if failure == "withdrawal" {
            let mut next = service.withdrawal_registry().clone();
            next.append(DatasetWithdrawalNoticeV1 {
                notice_id: fixture::id("withdraw"),
                dataset_digest: fixture::digest("dataset"),
                source_tombstone_digest: fixture::digest("tombstone"),
                authority_id: fixture::id("withdrawal-owner"),
                credential_chain_digest: fixture::digest("credential"),
                signing_key_digest: fixture::digest("withdrawal-key"),
                authority_epoch: 1,
                issued_at: 21,
            })
            .fixture("withdraw");
            service
                .install_withdrawal_frontier(next)
                .fixture("install original frontier");
        }
        let calls = Cell::new(0);
        let clock = || {
            let count = calls.get();
            calls.set(count + 1);
            Ok(if failure == "clock" && count > 0 {
                19
            } else {
                21
            })
        };
        assert!(
            service
                .finish_original_registry_with_clock(prepared, head, &clock)
                .is_err()
        );
        assert_eq!(files(&directory.root), before);
        assert!(service.recovery_required().is_some());
    }
}

#[test]
fn original_registry_preparation_preserves_failed_withdrawal_install_fence() {
    let directory = fixture::TestDir::new();
    let mut service = LearningArtifactOwnerService::open(configuration(&directory)).fixture("open");
    let context = context(&service);
    let before = files(&directory.root);
    let frontier = fs::read(directory.root.join("withdrawal.CURRENT")).fixture("original frontier");
    let pending = directory.root.join("withdrawal.pending");
    fs::write(&pending, b"conflicting original intent").fixture("make install fail");
    assert!(
        service
            .install_withdrawal_frontier(service.withdrawal_registry().clone())
            .is_err()
    );
    fs::remove_file(pending).fixture("remove only the test's conflicting marker");
    assert!(matches!(
        service.prepare_original_registry_with_clock(context, b"payload", &|| Ok(20)),
        Err(OriginalArtifactPreparationErrorV1::Owner(
            ArtifactOwnerHostError::Indeterminate
        ))
    ));
    assert!(service.recovery_required().is_none());
    service.begin_shutdown();
    assert!(!service.is_drained());
    assert_eq!(files(&directory.root), before);
    assert_eq!(
        fs::read(directory.root.join("withdrawal.CURRENT")).fixture("frontier after refusal"),
        frontier
    );
}

#[test]
fn original_registry_read_and_finish_refuse_pending_physical_withdrawal() {
    let directory = fixture::TestDir::new();
    let mut service = LearningArtifactOwnerService::open(configuration(&directory)).fixture("open");
    let context = context(&service);
    let prepared = service
        .prepare_original_registry_with_clock(context.clone(), b"payload", &|| Ok(20))
        .fixture("prepare before withdrawal becomes uncertain");
    let head = signed(prepared.registry_durable());
    let before = files(&directory.root);
    let pending = directory.root.join("withdrawal.pending");
    fs::write(&pending, b"unresolved original withdrawal").fixture("pending original frontier");
    #[cfg(unix)]
    fs::set_permissions(&pending, fs::Permissions::from_mode(/*mode*/ 0o600))
        .fixture("private pending original frontier");
    assert!(matches!(
        service.read_original_registry_durable_with_clock(&context, &|| Ok(21)),
        Err(OriginalArtifactPreparationErrorV1::Owner(
            ArtifactOwnerHostError::Indeterminate
        ))
    ));
    assert!(matches!(
        service.finish_original_registry_with_clock(prepared, head, &|| Ok(21)),
        Err(OriginalArtifactPreparationErrorV1::Owner(
            ArtifactOwnerHostError::Indeterminate
        ))
    ));
    assert_eq!(service.recovery_required(), Some(&context.operation_id));
    assert_eq!(files(&directory.root), before);
    assert_eq!(
        fs::read(pending).fixture("pending marker is not repaired by read or finish"),
        b"unresolved original withdrawal"
    );
}

#[test]
fn original_head_source_round_trip_preserves_distinct_signer_and_data_only_claims() {
    let directory = fixture::TestDir::new();
    let mut config = configuration(&directory);
    let head_key = ed25519_dalek::SigningKey::from_bytes(&[17u8; 32]);
    config.trust.head_signers = vec![crate::TrustedArtifactSignerV1 {
        signer_id: fixture::id("independent-head"),
        verifying_key: head_key.verifying_key().to_bytes(),
        minimum_authority_epoch: 1,
        maximum_authority_epoch: 10,
        valid_from: 1,
        expires_at: 10_000,
        revoked_at: None,
    }];
    let mut service = LearningArtifactOwnerService::open(config.clone()).fixture("original writer");
    let context = context(&service);
    let signing = crate::ArtifactHeadSigningConfigV1 {
        publication: context.clone(),
        trust: config.trust,
        writer_lease: config.writer_lease,
        storage_binding: config.storage_binding,
        signer_id: fixture::id("independent-head"),
        authority_epoch: 1,
        signature_expires_at: 900,
    };
    let prepared = service
        .prepare_original_registry_with_clock(context.clone(), b"payload", &|| Ok(20))
        .fixture("physical original RegistryDurable");
    let original = files(&directory.root);
    let encoded = prepared
        .registry_durable()
        .encode_for_original_head_source(&signing)
        .fixture("canonical physical source bytes");
    let claims = crate::UntrustedArtifactRegistryDurableV1::decode(&encoded, &signing)
        .fixture("data-only source decode");
    assert!(!claims.authority().grants_any());
    claims
        .require_unsigned_phase()
        .fixture("original unsigned phase");
    assert_eq!(files(&directory.root), original);
    let subject = claims.subject_binding(&signing).fixture("exact subject");
    signing
        .require_registered_key(&head_key.verifying_key().to_bytes(), /*now*/ 21)
        .fixture("independently enrolled head key");
    assert!(
        signing
            .require_registered_key(&fixture::key().verifying_key().to_bytes(), /*now*/ 21)
            .is_err()
    );
    let mut head = signing
        .unsigned_head(&claims, /*issued_at*/ 21)
        .fixture("exact unsigned HEAD");
    assert_eq!(head.signature, [0; 64]);
    assert_eq!(head.witness.expires_at, 900);
    assert!(
        signing
            .verify_original_head(&claims, &head, /*now*/ 21)
            .is_err()
    );
    head.signature = fixture::key().sign(&head.signing_bytes()).to_bytes();
    assert!(
        signing
            .verify_original_head(&claims, &head, /*now*/ 21)
            .is_err()
    );
    head.signature = head_key.sign(&head.signing_bytes()).to_bytes();
    signing
        .verify_original_head(&claims, &head, /*now*/ 21)
        .fixture("registered signature");
    let wire_head = crate::encode_artifact_head_bytes_v1(&head).fixture("canonical HEAD");
    assert_eq!(
        crate::decode_artifact_head_bytes_v1(&wire_head).fixture("exact HEAD"),
        head
    );
    let mut extra = encoded.clone();
    extra.push(0);
    assert!(crate::UntrustedArtifactRegistryDurableV1::decode(&extra, &signing).is_err());
    let mut changed = encoded;
    changed[0] ^= 1;
    assert!(crate::UntrustedArtifactRegistryDurableV1::decode(&changed, &signing).is_err());
    assert!(crate::UntrustedArtifactRegistryDurableV1::decode(&vec![0; 16_385], &signing).is_err());
    assert_eq!(files(&directory.root), original);
    let receipt = service
        .finish_original_registry_with_clock(prepared, head.clone(), &|| Ok(30))
        .fixture("same original writer completes once");
    assert!(!receipt.authority.grants_any());
    let completed = service
        .read_original_registry_durable_with_clock(&context, &|| Ok(31))
        .fixture("physical completed observation");
    let completed_bytes = completed
        .encode_for_original_head_source(&signing)
        .fixture("canonical completed data");
    let completed_claims =
        crate::UntrustedArtifactRegistryDurableV1::decode(&completed_bytes, &signing)
            .fixture("completed data remains untrusted");
    assert!(!completed_claims.authority().grants_any());
    assert!(completed_claims.require_unsigned_phase().is_err());
    assert_eq!(
        completed_claims
            .subject_binding(&signing)
            .fixture("same immutable subject"),
        subject
    );
    signing
        .verify_original_head(&completed_claims, &head, /*now*/ 31)
        .fixture("saved exact signature verifies");
    assert!(signing.authenticate_current(/*now*/ 901).is_err());
}

#[cfg(unix)]
#[test]
fn prepared_original_publication_cannot_cross_a_durable_stop_or_reopen_its_continuation() {
    let directory = fixture::TestDir::new();
    let config = configuration(&directory);
    let mut service = LearningArtifactOwnerService::open_with_durable_withdrawals(config.clone())
        .fixture("modern floor and same original writer");
    assert!(service.withdrawal_frontier_is_durable());
    let context = context(&service);
    let prepared = service
        .prepare_original_registry_with_clock(context.clone(), b"payload", &|| Ok(20))
        .fixture("fresh original pending publication");
    let signed = signed(prepared.registry_durable());
    let original = files(&directory.root);
    let withdrawal =
        fs::read(directory.root.join("withdrawal.CURRENT")).fixture("complete frontier");
    let floor_path = directory.root.join("writer/withdrawal-floor-v1");
    let floor = || -> BTreeMap<PathBuf, Vec<u8>> {
        fs::read_dir(&floor_path)
            .fixture("independent floor directory")
            .map(|entry| {
                let path = entry.fixture("floor entry").path();
                (
                    path.file_name().fixture("floor name").into(),
                    fs::read(path).fixture("exact floor"),
                )
            })
            .collect()
    };
    let original_floor = floor();
    assert!(!original_floor.is_empty());
    service
        .begin_drain_durable()
        .fixture("universal durable stop");
    let stop = fs::read(directory.root.join("writer/DRAIN.v1")).fixture("durable stop bytes");
    assert!(service.durable_drain_requested());
    assert!(!service.is_drained());
    assert!(matches!(
        service.finish_original_registry_with_clock(prepared, signed, &|| Ok(30)),
        Err(OriginalArtifactPreparationErrorV1::ShuttingDown)
    ));
    assert_eq!(files(&directory.root), original);
    assert_eq!(floor(), original_floor);
    assert_eq!(
        fs::read(directory.root.join("withdrawal.CURRENT")).fixture("same complete frontier"),
        withdrawal
    );
    assert_eq!(service.recovery_required(), Some(&context.operation_id));
    assert_eq!(
        service
            .read_original_registry_durable_with_clock(&context, &|| Ok(30))
            .fixture("same stopped physical pending operation")
            .checkpoint()
            .phase,
        ArtifactPublicationPhaseV1::RegistryDurable
    );
    assert!(matches!(
        LearningArtifactOwnerService::open(config.clone()),
        Err(LearningArtifactOwnerServiceError::Host(
            ArtifactOwnerHostError::WriterFenceBusy
        ))
    ));
    drop(service);
    let mut reopened = LearningArtifactOwnerService::open(config).fixture("stopped cold owner");
    assert!(reopened.withdrawal_frontier_is_durable());
    assert!(reopened.durable_drain_requested());
    assert!(!reopened.is_drained());
    assert!(matches!(
        reopened.prepare_original_registry_with_clock(context.clone(), b"payload", &|| Ok(31)),
        Err(OriginalArtifactPreparationErrorV1::ShuttingDown)
    ));
    assert_eq!(
        reopened
            .read_original_registry_durable_with_clock(&context, &|| Ok(31))
            .fixture("cold physical observation does not recreate continuation")
            .checkpoint()
            .phase,
        ArtifactPublicationPhaseV1::RegistryDurable
    );
    assert_eq!(files(&directory.root), original);
    assert_eq!(floor(), original_floor);
    assert_eq!(
        fs::read(directory.root.join("withdrawal.CURRENT")).fixture("same cold frontier"),
        withdrawal
    );
    assert_eq!(
        fs::read(directory.root.join("writer/DRAIN.v1")).fixture("same cold stop"),
        stop
    );
}

#[path = "owner_complete_preparation_tests.rs"]
mod complete_profile;
