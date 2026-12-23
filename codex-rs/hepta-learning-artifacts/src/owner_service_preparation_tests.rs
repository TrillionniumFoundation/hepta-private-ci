use super::super::original_protocol_test_support as fixture;
use super::*;
use crate::DatasetWithdrawalNoticeV1;
use crate::DatasetWithdrawalRegistry;
use crate::LearningArtifactOwnerServiceConfigV1;
use crate::RegistryHeadWitnessV1;
use crate::admit_manifest_at_withdrawal_head_v3;
use crate::test_support::FixtureValue;
use codex_hepta_types::Generation;
use ed25519_dalek::Signer;
use pretty_assertions::assert_eq;
use std::cell::Cell;
use std::collections::BTreeMap;
use std::fs;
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
            generation: Generation::new(/*value*/ 1).fixture("generation"),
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
    let mut service =
        LearningArtifactOwnerService::open_with_original_read_view(configuration(&directory))
            .fixture("open");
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
fn original_registry_lost_return_and_cold_readback_cannot_recreate_continuation() {
    let directory = fixture::TestDir::new();
    let config = configuration(&directory);
    let mut service =
        LearningArtifactOwnerService::open_with_original_read_view(config.clone()).fixture("open");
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
    let mut recovered =
        LearningArtifactOwnerService::open_with_original_read_view(config).fixture("cold open");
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
    // The current pure preview rejects the different intent-bound HEAD before
    // the old implementation's create-only checkpoint collision.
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
    let mut service =
        LearningArtifactOwnerService::open_with_original_read_view(configuration(&directory))
            .fixture("open");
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
            LearningArtifactOwnerService::open_with_original_read_view(configuration(&directory))
                .fixture("open");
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
    let mut service =
        LearningArtifactOwnerService::open_with_original_read_view(configuration(&directory))
            .fixture("open");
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
            LearningArtifactOwnerService::open_with_original_read_view(configuration(&directory))
                .fixture("open");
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
    let mut service =
        LearningArtifactOwnerService::open_with_original_read_view(configuration(&directory))
            .fixture("open");
    let context = context(&service);
    let before = files(&directory.root);
    let frontier = fs::read(directory.root.join("withdrawal.CURRENT")).fixture("original frontier");
    let pending = directory.root.join("withdrawal.pending");
    write_private(&pending, b"conflicting original intent");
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
    assert_eq!(files(&directory.root), before);
    assert_eq!(
        fs::read(directory.root.join("withdrawal.CURRENT")).fixture("frontier after refusal"),
        frontier
    );
}

#[test]
fn original_registry_read_and_finish_refuse_pending_physical_withdrawal() {
    let directory = fixture::TestDir::new();
    let mut service =
        LearningArtifactOwnerService::open_with_original_read_view(configuration(&directory))
            .fixture("open");
    let context = context(&service);
    let prepared = service
        .prepare_original_registry_with_clock(context.clone(), b"payload", &|| Ok(20))
        .fixture("prepare before withdrawal becomes uncertain");
    let head = signed(prepared.registry_durable());
    let before = files(&directory.root);
    let pending = directory.root.join("withdrawal.pending");
    write_private(&pending, b"unresolved original withdrawal");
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

fn write_private(path: &Path, bytes: &[u8]) {
    use std::os::unix::fs::PermissionsExt;
    fs::write(path, bytes).fixture("write actual private fixture");
    fs::set_permissions(path, fs::Permissions::from_mode(0o600))
        .fixture("current private owner file boundary");
}

#[test]
fn original_registry_requires_explicit_physical_profile_before_writing() {
    let directory = fixture::TestDir::new();
    let mut service =
        LearningArtifactOwnerService::open(configuration(&directory)).fixture("default");
    let context = context(&service);
    let before = files(&directory.root);
    assert!(matches!(
        service.prepare_original_registry_with_clock(context, b"payload", &|| Ok(20)),
        Err(OriginalArtifactPreparationErrorV1::Owner(
            ArtifactOwnerHostError::WithdrawalFloorConflict
        ))
    ));
    assert!(service.recovery_required().is_none());
    assert_eq!(files(&directory.root), before);
}

#[test]
fn original_registry_clock_cannot_regress_while_remaining_above_first_sample() {
    let directory = fixture::TestDir::new();
    let mut service =
        LearningArtifactOwnerService::open_with_original_read_view(configuration(&directory))
            .fixture("explicit original profile");
    let context = context(&service);
    let before = files(&directory.root);
    let calls = Cell::new(0);
    let clock = || {
        let call = calls.get();
        calls.set(call + 1);
        Ok(match call {
            0 => 20,
            1 => 40,
            _ => 30,
        })
    };
    assert!(matches!(
        service.prepare_original_registry_with_clock(context, b"payload", &clock),
        Err(OriginalArtifactPreparationErrorV1::Clock)
    ));
    assert_eq!(calls.get(), 3);
    assert!(service.recovery_required().is_none());
    assert_eq!(files(&directory.root), before);
}

#[test]
fn original_registry_complete_provenance_survives_cold_read_without_legacy_resume() {
    let directory = fixture::TestDir::new();
    let mut config = configuration(&directory);
    let mut service =
        LearningArtifactOwnerService::open_with_complete_provenance_and_original_read_view(
            config.clone(),
        )
        .fixture("complete original profile");
    let context = context(&service);
    let prepared = service
        .prepare_original_registry_with_clock(context.clone(), b"payload", &|| Ok(20))
        .fixture("prepare with complete admission");
    assert!(matches!(
        ArtifactPublicationTransactionV1::from_snapshot(prepared.transaction.snapshot()),
        Err(ArtifactPublicationError::SnapshotMismatch)
    ));
    let head = signed(prepared.registry_durable());
    let receipt = service
        .finish_original_registry_with_clock(prepared, head.clone(), &|| Ok(30))
        .fixture("finish complete original");
    let before = files(&directory.root);
    config.required_current_head = Some(head);
    config.now = 31;
    drop(service);
    let recovered =
        LearningArtifactOwnerService::open_with_complete_provenance_and_original_read_view(config)
            .fixture("cold complete original profile");
    let observed = recovered
        .read_original_registry_durable_with_clock(&context, &|| Ok(31))
        .fixture("complete historical validation accepts exact original domain");
    assert_eq!(
        observed.checkpoint().phase,
        ArtifactPublicationPhaseV1::Acknowledged
    );
    assert_eq!(observed.checkpoint().state_digest, receipt.state_digest);
    assert!(!observed.authority().grants_any());
    assert!(recovered.recovery_required().is_none());
    assert_eq!(files(&directory.root), before);
}

#[test]
fn original_registry_complete_provenance_damage_fences_after_bytes_are_restored() {
    let directory = fixture::TestDir::new();
    let mut service =
        LearningArtifactOwnerService::open_with_complete_provenance_and_original_read_view(
            configuration(&directory),
        )
        .fixture("complete original profile");
    let context = context(&service);
    let prepared = service
        .prepare_original_registry_with_clock(context.clone(), b"payload", &|| Ok(20))
        .fixture("prepare complete");
    let head = signed(prepared.registry_durable());
    let path = directory
        .root
        .join("admissions")
        .join(format!("{}.bin", context.admission.admission_digest));
    let bytes = fs::read(&path).fixture("original complete admission");
    let mut corrupt = bytes.clone();
    corrupt[0] ^= 1;
    fs::write(&path, corrupt).fixture("corrupt actual complete admission");
    let before = files(&directory.root);
    assert!(
        service
            .read_original_registry_durable_with_clock(&context, &|| Ok(21))
            .is_err()
    );
    fs::write(&path, &bytes).fixture("restore test bytes only");
    assert!(matches!(
        service.read_original_registry_durable_with_clock(&context, &|| Ok(21)),
        Err(OriginalArtifactPreparationErrorV1::Fenced)
    ));
    assert!(matches!(
        service.finish_original_registry_with_clock(prepared, head, &|| Ok(21)),
        Err(OriginalArtifactPreparationErrorV1::Fenced)
    ));
    assert_eq!(files(&directory.root), before);
    assert_eq!(fs::read(path).fixture("restored complete admission"), bytes);
}

#[test]
fn original_registry_retirement_does_not_recreate_the_cleared_recovery_fence() {
    let directory = fixture::TestDir::new();
    let mut service =
        LearningArtifactOwnerService::open_with_original_read_view(configuration(&directory))
            .fixture("explicit original profile");
    let context = context(&service);
    let prepared = service
        .prepare_original_registry_with_clock(context.clone(), b"payload", &|| Ok(20))
        .fixture("prepare before retirement");
    let head = signed(prepared.registry_durable());
    let mut next = service.withdrawal_registry().clone();
    next.append(DatasetWithdrawalNoticeV1 {
        notice_id: fixture::id("retirement-withdrawal"),
        dataset_digest: fixture::digest("dataset"),
        source_tombstone_digest: fixture::digest("tombstone"),
        authority_id: fixture::id("withdrawal-owner"),
        credential_chain_digest: fixture::digest("credential"),
        signing_key_digest: fixture::digest("withdrawal-key"),
        authority_epoch: 1,
        issued_at: 21,
    })
    .fixture("advance actual withdrawal cut");
    service
        .install_withdrawal_frontier(next)
        .fixture("durable new frontier");
    service
        .retire_pending_after_withdrawal(&context.operation_id, /*now*/ 21)
        .fixture("actual unpublished retirement");
    assert!(service.recovery_required().is_none());
    let before = files(&directory.root);
    assert!(matches!(
        service.prepare_original_registry_with_clock(context, b"payload", &|| Ok(22)),
        Err(OriginalArtifactPreparationErrorV1::Owner(
            ArtifactOwnerHostError::PublicationRetired
        ))
    ));
    assert!(service.recovery_required().is_none());
    assert!(matches!(
        service.finish_original_registry_with_clock(prepared, head, &|| Ok(22)),
        Err(OriginalArtifactPreparationErrorV1::ReadbackRequired)
    ));
    assert!(service.recovery_required().is_none());
    assert_eq!(files(&directory.root), before);
}

#[test]
fn original_registry_durable_drain_blocks_a_retained_fresh_continuation() {
    let directory = fixture::TestDir::new();
    let mut service =
        LearningArtifactOwnerService::open_with_original_read_view(configuration(&directory))
            .fixture("explicit original profile");
    let context = context(&service);
    let prepared = service
        .prepare_original_registry_with_clock(context.clone(), b"payload", &|| Ok(20))
        .fixture("prepare before drain");
    let head = signed(prepared.registry_durable());
    service
        .begin_drain_durable()
        .fixture("actual durable drain");
    let before = files(&directory.root);
    assert!(matches!(
        service.finish_original_registry_with_clock(prepared, head, &|| Ok(21)),
        Err(OriginalArtifactPreparationErrorV1::Service(
            LearningArtifactOwnerServiceError::ShuttingDown
        ))
    ));
    assert_eq!(service.recovery_required(), Some(&context.operation_id));
    assert_eq!(files(&directory.root), before);
}
